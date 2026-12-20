"""Keep routine tests isolated from any local Langfuse project."""

import pytest


@pytest.fixture(autouse=True)
def disable_remote_tracing(monkeypatch):
    monkeypatch.setenv("TRACE_LANGFUSE", "false")
