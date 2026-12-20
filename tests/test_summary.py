"""Reporting tests use the saved examples as schema fixtures, with no live requests."""

import json
from unittest.mock import Mock

import pytest

import summarize_sap as report


@pytest.fixture
def reports():
    rank = report.read_report(report.ROOT / "evaluation-local.json")
    live = report.read_report(report.ROOT / "evaluation-mapping.json")
    rank["backend"] = live["backend"] = "Pinecone"
    live.update(openrouter=True, model="test")
    return rank, live


def test_summary_cli(tmp_path, monkeypatch, reports):
    rank, live = reports
    live["cases"][0]["stats"].update(
        model_called=True, trace_id="test", total_tokens=21
    )
    live["cases"][1]["stats"].update(model_called=True, trace_id="missing")
    monkeypatch.setattr(report, "ROOT", tmp_path)
    monkeypatch.setattr(report, "lookup", Mock(side_effect=[0.005, None]))
    (tmp_path / "evaluation-pinecone.json").write_text(
        json.dumps(rank), encoding="utf-8-sig"
    )
    (tmp_path / "evaluation-live.json").write_text(json.dumps(live), encoding="utf8")
    report.main()
    result = report.read_report(tmp_path / "evaluation-live-summary.json")
    assert (
        result["retrieval_at_5"]["Dense"]["mrr"]
        == rank["results"]["Dense"]["mean"]["rr"]
    )
    assert result["all_cases"]["cases"] == 20
    assert result["exact_citations_on_answerable_cases"]["correct"] == 16
    assert result["by_direction"]["ambiguous"]["cases"] == 3
    assert result["by_direction"]["unknown"]["cases"] == 4
    assert result["model_calls"] == 2
    assert result["tokens"]["total_tokens"] == {"coverage": 1, "reported_sum": 21}
    assert result["langfuse_reported_cost_usd"] == 0.005
    assert result["cost_coverage"] == 1


def test_partial_run_and_unavailable_cost(reports, capsys):
    rank, live = reports
    row = live["cases"][0]
    row.update(
        error="TimeoutError",
        passed=False,
        answer="",
        stats={"model_called": True, "trace_id": "test"},
    )
    del row["retrieved"]
    result = report.summarize(rank, live, Mock(side_effect=ValueError("private error")))
    assert "private error" not in capsys.readouterr().out
    assert result["execution_errors"] == 1
    assert result["exact_citations_on_answerable_cases"]["correct"] == 15
    assert result["langfuse_reported_cost_usd"] is None
    assert result["tokens"]["input_tokens"]["reported_sum"] is None


def test_reject_mismatched_reports(reports):
    rank, live = reports
    live["namespace"] = "wrong"
    with pytest.raises(SystemExit):
        report.validate(rank, live)
    live["namespace"] = rank["namespace"]
    live["cases"].pop()
    with pytest.raises(SystemExit):
        report.validate(rank, live)
