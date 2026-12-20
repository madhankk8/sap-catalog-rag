"""Exercise SDK 3.15 against controlled responses, including API errors."""

import os
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
import requests
from langfuse import Langfuse
from langfuse.api.core.api_error import ApiError

import settings
import smoke_trace
import tracing


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_windows_dotenv(monkeypatch, tmp_path, encoding):
    monkeypatch.delenv("PYTHON_DOTENV_DISABLED", raising=False)
    monkeypatch.delenv("TRACE_LANGFUSE")
    path = tmp_path / "test.env"
    path.write_text("TRACE_LANGFUSE=true\n", encoding=encoding)
    settings.load_settings(path)
    assert tracing.enabled()
    monkeypatch.setenv("TRACE_LANGFUSE", "false")
    settings.load_settings(path)
    assert not tracing.enabled()


def test_regional_origin(monkeypatch):
    monkeypatch.setenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://us.cloud.langfuse.com/api/public/")
    assert settings.base_url() == "https://us.cloud.langfuse.com"
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://user:private@example.org")
    with pytest.raises(ValueError):
        settings.base_url()


@pytest.mark.parametrize("status", [401, 403, 429])
def test_no_poll_storm(monkeypatch, capsys, status):
    monkeypatch.setattr(smoke_trace.time, "sleep", lambda _: None)
    lf = Mock()
    lf.api.trace.get.side_effect = ApiError(
        status_code=status, body={"error": "private details"}
    )
    assert not smoke_trace.verify(lf, "test", True)
    assert lf.api.trace.get.call_count == 1
    lf.api.observations_v_2.get_many.assert_not_called()
    output = capsys.readouterr().out
    assert f"HTTP {status}" in output and "private" not in output


def test_sdk_smoke_end_to_end(monkeypatch, capsys):
    # Use real exporter, auth, read-back, and alternative SDK parser with no network.
    monkeypatch.setattr(smoke_trace.time, "sleep", lambda _: None)
    monkeypatch.setenv("TRACE_LANGFUSE", "true")
    for key in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        monkeypatch.setenv(key, str(uuid4()))
    monkeypatch.setenv("LANGFUSE_BASE_URL", "http://127.0.0.1:9999/")
    monkeypatch.setenv("LANGFUSE_TRACING_ENABLED", "true")
    monkeypatch.setenv("LANGFUSE_SAMPLE_RATE", "1")
    monkeypatch.delenv("LANGFUSE_OTEL_TRACES_EXPORT_PATH", raising=False)
    monkeypatch.delenv("OTEL_SDK_DISABLED", raising=False)
    ids = []

    def post(self, request, **kwargs):
        assert request.url == "http://127.0.0.1:9999/api/public/otel/v1/traces"
        response = requests.Response()
        response.status_code = 200
        response._content = b""
        return response

    def get(request):
        path = request.url.path
        if path.endswith("/projects"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "1",
                            "name": "test",
                            "organization": {"id": "1", "name": "test"},
                            "metadata": {},
                        }
                    ]
                },
            )
        if "/traces/" in path:
            ids.append(path.split("/")[-1])
            return httpx.Response(
                404 if len(ids) == 1 else 410, json={"error": "private details"}
            )
        assert path.endswith("/v2/observations")
        assert request.url.params["traceId"] == ids[0]
        return httpx.Response(
            200,
            json={
                "data": [
                    {"traceId": ids[0], "name": name, "type": "CHAIN"}
                    for name in ["retrieval", "generation"]
                ],
                "meta": {},
            },
        )

    monkeypatch.setattr(requests.Session, "send", post)
    with httpx.Client(transport=httpx.MockTransport(get)) as http:
        lf = Langfuse(base_url=settings.base_url(), httpx_client=http)
        monkeypatch.setattr(smoke_trace, "client", lambda: lf)
        monkeypatch.setattr("pipeline.client", lambda: lf)
        smoke_trace.main(False)
    output = capsys.readouterr().out
    for marker in (
        "OTLP POST HTTP 200",
        "Recording True",
        "HTTP 404",
        "ApiError HTTP 410",
        "observations confirmed",
    ):
        assert marker in output
    assert "private details" not in output
    for key in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        assert os.environ[key] not in output
