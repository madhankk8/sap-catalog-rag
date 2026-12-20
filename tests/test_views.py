"""Check rendering using temporary reports, never writing to the user's reports."""

import json

import pytest
from streamlit.testing.v1 import AppTest

import dashboard
import ui


def test_examples(monkeypatch):
    monkeypatch.setenv("PINECONE_API_KEY", "")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    app = AppTest.from_file(str(ui.ROOT / "app.py"), default_timeout=15).run()
    app.radio[0].set_value("BM25").run()
    for i, citations in enumerate([1, 1, 3, 0]):
        app.button(key=f"example{i}").click().run()
        assert not app.exception
        assert app.session_state.turns[-1]["answer"].count("**Source**") == citations
        assert app.expander
        app.sidebar.button[0].click().run()


@pytest.mark.parametrize(
    "amount,coverage,stamp",
    [(0, 2, "now"), (None, 2, "now"), (0.018, 1, "now"), (0.018, 2, "old")],
)
def test_cost_unavailable(amount, coverage, stamp):
    summary = {
        "langfuse_reported_cost_usd": amount,
        "model_calls": 2,
        "cost_coverage": coverage,
        "measured_at": stamp,
        "namespace": "test",
    }
    assert (
        dashboard.aggregate_cost(
            summary, {"measured_at": "now", "namespace": "test"}, 2
        )
        == "N/A"
    )


def test_dashboard_sources(tmp_path):
    rank = json.loads((ui.ROOT / "evaluation-local.json").read_text())
    live = json.loads((ui.ROOT / "evaluation-mapping.json").read_text())
    rank["backend"] = "Pinecone"
    live.update(backend="Pinecone", openrouter=True, model="test")
    live["cases"][0]["stats"].update(model_called=True, total_tokens=23)
    summary = {
        "namespace": live["namespace"],
        "measured_at": live["measured_at"],
        "retrieval_backend": "Pinecone",
        "model_calls": 1,
        "cost_coverage": 1,
        "langfuse_reported_cost_usd": 0.004,
    }
    for name, report in [("pinecone", rank), ("live", live), ("live-summary", summary)]:
        (tmp_path / f"evaluation-{name}.json").write_text(
            json.dumps(report), encoding="utf-8-sig"
        )
    app = AppTest.from_string(
        f"from dashboard import dashboard\nfrom pathlib import Path\ndashboard(Path({str(tmp_path)!r}))",
        default_timeout=15,
    ).run()
    assert not app.exception
    assert app.selectbox[0].value == dashboard.HOSTED
    assert app.metric[2].value == "23"
    assert app.metric[3].value == "$0.004000"
    (tmp_path / "evaluation-live-summary.json").unlink()
    app.run()
    assert app.metric[3].value == "N/A"
