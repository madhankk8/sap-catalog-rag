"""Exercise the installed SDK and inspect real OTLP exports with no remote calls."""

import gzip
import json
import os
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
import requests
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)

import assistant
import pipeline
import tracing
from retrieval import Catalog
from smoke_trace import verify


def test_sdk_export(monkeypatch):
    monkeypatch.setenv("TRACE_LANGFUSE", "true")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", str(uuid4()))
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", str(uuid4()))
    monkeypatch.setenv("LANGFUSE_BASE_URL", "http://127.0.0.1:9999")
    monkeypatch.setenv("LANGFUSE_SAMPLE_RATE", "1")
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", str(uuid4()))
    tracing.client.cache_clear()
    spans = []

    def receive(self, request, **kwargs):
        url, data = request.url, request.body
        assert url.startswith("http://127.0.0.1:9999/")
        if data.startswith(b"\x1f\x8b"):
            data = gzip.decompress(data)
        batch = ExportTraceServiceRequest.FromString(data)
        for resource in batch.resource_spans:
            for scope in resource.scope_spans:
                spans.extend(scope.spans)
        response = requests.Response()
        response.status_code = 200
        response._content = b""
        return response

    monkeypatch.setattr(requests.Session, "send", receive)

    def respond(request):
        return httpx.Response(
            200,
            request=request,
            json={
                "id": "test",
                "object": "chat.completion",
                "model": "test",
                "created": 1,
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 7,
                    "total_tokens": 19,
                },
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"answers": [{"id": "MARC.EISBE"}]}),
                        },
                    }
                ],
            },
        )

    chat = assistant.ChatOpenAI
    stats = {}
    try:
        with httpx.Client(transport=httpx.MockTransport(respond)) as http:
            monkeypatch.setattr(
                assistant, "ChatOpenAI", lambda **kw: chat(http_client=http, **kw)
            )
            _, result = pipeline.run_query(
                Catalog(), "Safety stock", "BM25", 5, True, stats
            )
        assert "[MARC.EISBE]" in result
        assert "trace_warning" not in stats
        assert stats["total_tokens"] == 19 and stats["model_called"]
        assert {s.trace_id.hex() for s in spans} == {stats["trace_id"]}
        by_name = {s.name: s for s in spans}
        assert (
            by_name["retrieval"].parent_span_id
            == by_name["sap-metadata-mapper"].span_id
        )
        assert (
            by_name["metadata-answer"].parent_span_id == by_name["generation"].span_id
        )
        assert all(s.end_time_unix_nano >= s.start_time_unix_nano for s in spans)
        assert any("usage_details" in a.key for s in spans for a in s.attributes)
        for key in ("OPENROUTER_API_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_PUBLIC_KEY"):
            assert os.environ[key] not in str(spans)
        spans.clear()
        catalog = Catalog()
        catalog.search = Mock(side_effect=ValueError("private details"))
        with pytest.raises(ValueError):
            pipeline.run_query(catalog, "Test", "BM25", 5, False, {})
        assert "private details" not in str(spans)
        assert "ERROR" in str(spans) and "ValueError" in str(spans)
    finally:
        tracing.client.cache_clear()


def test_trace_outage_does_not_break_answers(monkeypatch):
    monkeypatch.setenv("TRACE_LANGFUSE", "true")
    monkeypatch.setattr(
        pipeline, "client", Mock(side_effect=ValueError("private details"))
    )
    stats = {}
    _, result = pipeline.run_query(Catalog(), "MARC.EISBE", "BM25", 5, False, stats)
    assert "[MARC.EISBE]" in result and stats["trace_warning"] == "ValueError"
    assert "private details" not in str(stats)


def test_smoke_waits_for_generation(monkeypatch):
    monkeypatch.setattr("smoke_trace.time.sleep", lambda _: None)
    lf = Mock()
    observations = [Mock(type="CHAIN"), Mock(type="RETRIEVER")]
    observations[0].name = "generation"
    observations[1].name = "retrieval"
    lf.api.trace.get.return_value.observations = observations
    assert not verify(lf, "test", True)
    observations.append(Mock(type="GENERATION"))
    assert verify(lf, "test", True)


def test_dashboard():
    from streamlit.testing.v1 import AppTest

    from retrieval import PATH

    app = AppTest.from_file(
        str(PATH.parents[1] / "pages/1_Evaluation.py"), default_timeout=15
    ).run()
    assert not app.exception
    app.selectbox[0].select("Local · Hybrid").run()
    assert not app.exception
    assert app.metric[0].value == "20 / 20"
    assert app.metric[2].value == "Unavailable"


def test_evaluation_failure_is_measured(monkeypatch):
    import evaluate_mapping

    monkeypatch.setattr(
        evaluate_mapping, "cases", lambda: [{"question": "test", "expected": ""}]
    )
    monkeypatch.setattr(
        evaluate_mapping, "run_query", Mock(side_effect=ValueError("private details"))
    )
    report = evaluate_mapping.evaluate()
    assert report["passed"] == 0
    assert report["cases"][0]["error"] == "ValueError"
    assert "private details" not in str(report)
