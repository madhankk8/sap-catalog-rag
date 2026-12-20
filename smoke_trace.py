"""Send one synthetic question and verify server-side visibility by trace ID."""

import argparse
import os
import time
from importlib.metadata import version

from pipeline import run_query
from retrieval import Catalog
from tracing import client, enabled


class SmokeFailure(Exception):
    """Only these controlled messages can be displayed verbatim."""


def verify(lf, trace_id, online):
    last_error = None
    for _ in range(15):
        try:
            trace = lf.api.trace.get(
                trace_id, request_options={"max_retries": 0, "timeout_in_seconds": 5}
            )
            names = {o.name for o in trace.observations}
            model = any(o.type == "GENERATION" for o in trace.observations)
            if {"retrieval", "generation"} <= names and (not online or model):
                return True
        except Exception as exc:  # noqa: BLE001 - allow for ingestion delay
            last_error = type(exc).__name__
        time.sleep(2)
    if last_error:
        print("Read-back error class", last_error)
    return False


def main(online):
    print("Langfuse SDK", version("langfuse"))
    if not enabled():
        raise SmokeFailure("Set TRACE_LANGFUSE=true")
    if os.getenv("LANGFUSE_TRACING_ENABLED", "true").lower() == "false":
        raise SmokeFailure("LANGFUSE_TRACING_ENABLED disables SDK tracing.")
    if float(os.getenv("LANGFUSE_SAMPLE_RATE", "1")) < 1:
        print("Sampling below 100% can omit the smoke trace.")
    lf = client()
    if not lf.auth_check():
        raise SmokeFailure("Authentication failed")
    stats = {}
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
    if stats.get("trace_warning") or not stats.get("trace_id"):
        raise SmokeFailure("Trace setup or flush failed")
    if not verify(lf, stats["trace_id"], online):
        raise SmokeFailure(
            "Delivery unconfirmed. Check project, region, sampling and OTLP connectivity."
        )
    print("Trace and expected observations confirmed by Langfuse API.")
    if "[MARC.EISBE]" not in result:
        raise SmokeFailure("Answer verification failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--online", action="store_true", help="Also use Pinecone and OpenRouter"
    )
    try:
        main(parser.parse_args().online)
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(
            str(exc) if isinstance(exc, SmokeFailure) else type(exc).__name__
        ) from None
