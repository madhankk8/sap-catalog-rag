"""Check Langfuse export and read-back independently. Never dump response bodies."""

import argparse
import logging
import os
import re
import time
from contextlib import contextmanager
from importlib.metadata import version
from unittest.mock import patch
from urllib.parse import urlsplit

import requests

from pipeline import run_query
from retrieval import Catalog
from settings import ENV_STATE, PROCESS_KEYS, base_url
from tracing import client, enabled


class SmokeFailure(Exception):
    """Controlled diagnostic text only."""


def status_of(exc):
    status = getattr(exc, "status_code", None)
    return status if isinstance(status, int) and 100 <= status <= 599 else None


def report_error(stage, exc):
    status = status_of(exc)
    hints = {
        400: "invalid request or API version",
        401: "authentication or region",
        403: "project access or gateway policy",
        404: "route missing or trace not indexed",
        405: "wrong route or HTTP method",
        413: "payload too large",
        429: "rate limit or quota, wait before retrying",
    }
    hint = hints.get(
        status,
        "service or gateway failure"
        if status and status >= 500
        else "check endpoint and connectivity",
    )
    print(stage, type(exc).__name__, "HTTP", status or "unavailable", "-", hint)


def configuration():
    print(
        "SDK",
        version("langfuse"),
        "OTLP HTTP",
        version("opentelemetry-exporter-otlp-proto-http"),
    )
    print("Repository .env", ENV_STATE)
    for key in (
        "TRACE_LANGFUSE",
        "LANGFUSE_BASE_URL",
        "LANGFUSE_HOST",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
    ):
        source = (
            "process"
            if key in PROCESS_KEYS
            else ".env"
            if key in os.environ
            else "unset"
        )
        print(
            key, source, "(empty)" if key in os.environ and not os.getenv(key) else ""
        )
    try:
        origin = base_url()
    except ValueError:
        raise SmokeFailure(
            "Invalid Langfuse base URL. Use the project region origin."
        ) from None
    regions = {
        "cloud.langfuse.com": "EU",
        "us.cloud.langfuse.com": "US",
        "jp.cloud.langfuse.com": "Japan",
        "hipaa.cloud.langfuse.com": "HIPAA",
    }
    hostname = urlsplit(origin).hostname
    print(
        "REST and OTLP region",
        regions.get(hostname, "custom host (redacted)"),
    )
    if (
        os.getenv("LANGFUSE_BASE_URL")
        and os.getenv("LANGFUSE_HOST")
        and os.environ["LANGFUSE_BASE_URL"].rstrip("/")
        != os.environ["LANGFUSE_HOST"].rstrip("/")
    ):
        print("Conflicting hosts. LANGFUSE_BASE_URL takes precedence.")
    custom = os.getenv("LANGFUSE_OTEL_TRACES_EXPORT_PATH")
    print(
        "OTLP HTTP path",
        "custom (redacted)" if custom else "/api/public/otel/v1/traces",
    )
    if custom and (custom.startswith("/") or "://" in custom):
        raise SmokeFailure(
            "LANGFUSE_OTEL_TRACES_EXPORT_PATH must be relative without a leading slash."
        )
    for key in (
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
        "OTEL_TRACES_SAMPLER",
        "OTEL_SDK_DISABLED",
        "HTTPS_PROXY",
        "LANGFUSE_TRACING_ENVIRONMENT",
    ):
        if os.getenv(key):
            print(key, "set (value hidden)")
    if not enabled():
        raise SmokeFailure("TRACE_LANGFUSE is off. Process settings override .env.")
    if (
        os.getenv("LANGFUSE_TRACING_ENABLED", "true").strip().lower() == "false"
        or os.getenv("OTEL_SDK_DISABLED", "").strip().lower() == "true"
    ):
        raise SmokeFailure("Tracing disabled by Langfuse or OpenTelemetry settings.")
    rate = float(os.getenv("LANGFUSE_SAMPLE_RATE", "1"))
    if not 0 < rate <= 1:
        raise SmokeFailure("Set a Langfuse sample rate above zero and at most one.")
    print("Langfuse sample rate", rate)
    if not all(os.getenv(k) for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")):
        raise SmokeFailure("Missing project credentials.")


@contextmanager
def watch_export():
    """Observe only the smoke process's Langfuse POST. Do not change the request."""
    send = requests.Session.send
    path = os.getenv("LANGFUSE_OTEL_TRACES_EXPORT_PATH") or "api/public/otel/v1/traces"
    endpoint = base_url() + "/" + path
    events = []

    def observed(session, request, **kwargs):
        if request.method != "POST" or request.url != endpoint:
            return send(session, request, **kwargs)
        try:
            response = send(session, request, **kwargs)
        except requests.RequestException as exc:
            events.append(type(exc).__name__)
            raise
        events.append(f"HTTP {response.status_code}")
        if response.history:
            events.append("redirect detected")
        return response

    # SDK 3.15 exports on a worker thread. Scope interception to this CLI only.
    with patch.object(requests.Session, "send", observed):
        try:
            yield
        finally:
            print("OTLP POST", ", ".join(events) or "no matching request observed")


def complete(pairs, online):
    pairs = list(pairs)
    names = {name for name, _ in pairs}
    return {"retrieval", "generation"} <= names and (
        not online or any(kind == "GENERATION" for _, kind in pairs)
    )


def verify(lf, trace_id, online):
    options = {"max_retries": 0, "timeout_in_seconds": 5}
    # Allow asynchronous indexing without exhausting a project's read quota.
    for delay in (2, 4, 8, 16):
        time.sleep(delay)
        try:
            trace = lf.api.trace.get(trace_id, request_options=options)
            print("Trace GET HTTP 200, observations", len(trace.observations))
            if complete(((o.name, o.type) for o in trace.observations), online):
                return True
        except Exception as exc:  # noqa: BLE001
            report_error("Trace GET", exc)
            if status_of(exc) in (401, 403, 429):
                return False
            if status_of(exc) not in (404, 408, 500, 502, 503, 504, None):
                break
    # Independent server-side evidence if the legacy trace endpoint is unavailable.
    try:
        page = lf.api.observations_v_2.get_many(
            trace_id=trace_id, fields="core,basic", limit=50, request_options=options
        )
        matches = [
            (o.get("name"), o.get("type"))
            for o in page.data
            if o.get("traceId") == trace_id
        ]
        print("Observations v2 GET HTTP 200, matched", len(matches))
        return complete(matches, online)
    except Exception as exc:  # noqa: BLE001
        report_error("Observations v2 GET", exc)
        return False


def main(online, trace_id=None):
    configuration()
    if trace_id is not None:
        if not re.fullmatch(r"[0-9a-f]{32}", trace_id):
            raise SmokeFailure(
                "Expected a 32-character lowercase hexadecimal trace ID."
            )
        if not verify(client(), trace_id, online):
            raise SmokeFailure("Could not confirm the existing trace.")
        print("Existing trace verified. No new RAG request sent.")
        return
    lf = client()
    try:
        authenticated = lf.auth_check()
    except Exception as exc:  # noqa: BLE001
        report_error("Projects GET", exc)
        raise SmokeFailure("Authentication failed") from None
    if not authenticated:
        raise SmokeFailure("Authentication failed")
    print("Project authentication succeeded")
    stats = {}
    with watch_export():
        _, result = run_query(
            Catalog("Pinecone" if online else "Local"),
            "Which SAP field represents safety stock?",
            "Hybrid" if online else "BM25",
            5,
            online,
            stats,
            name="sap-metadata-smoke",
        )
    print("Trace ID", stats.get("trace_id", "unavailable"))
    print("Recording", stats.get("recording", False))
    if stats.get("trace_warning") or not stats.get("trace_id"):
        raise SmokeFailure("Trace setup, callback or flush failed")
    print("SDK flush returned")
    if not stats.get("recording"):
        raise SmokeFailure("Span was not recording. Check sampling and SDK settings.")
    if not verify(lf, stats["trace_id"], online):
        raise SmokeFailure(
            "Read-back unconfirmed. Check the separate POST and GET results above."
        )
    print("Trace and expected observations confirmed by Langfuse API.")
    if "[MARC.EISBE]" not in result:
        raise SmokeFailure("Answer verification failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--online", action="store_true", help="Also use Pinecone and OpenRouter"
    )
    parser.add_argument(
        "--trace-id", help="Only verify an existing trace without running RAG again"
    )
    # Third-party exporter logs can include raw response bodies.
    logging.disable(logging.CRITICAL)
    try:
        args = parser.parse_args()
        main(args.online, args.trace_id)
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(
            str(exc) if isinstance(exc, SmokeFailure) else type(exc).__name__
        ) from None
