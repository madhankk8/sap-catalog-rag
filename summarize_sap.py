"""Run from the SAP Metadata Mapper repository after both evaluations."""

import csv
import json
import re
import time
from statistics import mean, median

from retrieval import MODES, PATH, REV, Catalog
from tracing import client

ROOT = PATH.parents[1]


def ratio(values):
    values = list(values)
    return {
        "correct": sum(values),
        "cases": len(values),
        "rate": mean(values) if values else None,
    }


def summarize(rank, live, cost_lookup=None):
    cases = live["cases"]
    known = [r for r in cases if r["expected"].strip()]
    citations = []
    for row in known:
        ids = re.findall(r"\[([A-Z0-9_]+\.[A-Z0-9_]+)\]", row["answer"])
        citations.append(
            sorted(ids) == sorted(row["expected"].split())
            and set(ids) <= set(row.get("retrieved", []))
        )
    stats = [r["stats"] for r in cases]
    calls = [s for s in stats if s.get("model_called")]
    costs = []
    if cost_lookup:
        for tid in dict.fromkeys(s.get("trace_id") for s in calls):
            if not tid:
                continue
            try:
                value = cost_lookup(tid)
            except Exception as exc:  # noqa: BLE001 - optional cost lookup must not discard results
                code = getattr(exc, "status_code", None)
                print(
                    "Langfuse cost unavailable",
                    type(exc).__name__,
                    code if isinstance(code, int) else "",
                )
                if code in (401, 403, 429):
                    break
                continue
            if value is not None:
                costs.append({"trace_id": tid, "cost_usd": value})
    totals = {}
    for key in ("input_tokens", "output_tokens", "total_tokens"):
        values = [s[key] for s in calls if s.get(key) is not None]
        totals[key] = {
            "reported_sum": sum(values) if values else None,
            "coverage": len(values),
        }
    latency = {}
    for key in ("retrieval_ms", "generation_ms", "latency_ms"):
        values = [s[key] for s in stats if s.get(key) is not None]
        latency[key] = (
            {"mean": mean(values), "median": median(values), "count": len(values)}
            if values
            else None
        )
    return {
        "namespace": live["namespace"],
        "mappings": 100,
        "measured_at": live["measured_at"],
        "retrieval_backend": rank["backend"],
        "retrieval_at_5": {
            strategy: {
                "hit_rate": results["mean"]["hit"],
                "recall": results["mean"]["recall"],
                "mrr": results["mean"]["rr"],
            }
            for strategy, results in rank["results"].items()
        },
        "answer_mode": live["mode"],
        "model": live["model"],
        "all_cases": ratio(r["passed"] for r in cases),
        "answerable_correctness": ratio(r["passed"] for r in known),
        "exact_citations_on_answerable_cases": ratio(citations),
        "by_direction": {
            d: ratio(r["passed"] for r in cases if r["direction"] == d)
            for d in sorted({r["direction"] for r in cases})
        },
        "execution_errors": sum("error" in r for r in cases),
        "timing": latency,
        "model_calls": len(calls),
        "tokens": totals,
        "langfuse_reported_cost_usd": sum(c["cost_usd"] for c in costs)
        if costs
        else None,
        "cost_coverage": len(costs),
        "cost_by_trace": costs,
    }


def read_report(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise SystemExit(
            f"Missing or invalid {path.name}. Run the corresponding evaluation first."
        ) from None


def labels(path, rows):
    with path.open(encoding="utf-8-sig", newline="") as f:
        expected = list(csv.DictReader(f))
    return expected == [{key: row[key] for key in expected[0]} for row in rows]


def validate(rank, live):
    catalog = Catalog()
    if not (
        len(catalog.docs) == 100
        and rank["namespace"] == live["namespace"] == catalog.namespace
        and rank["model_revision"] == REV
        and rank["backend"] == live["backend"] == "Pinecone"
        and live["openrouter"]
        and rank["k"] == live["k"] == 5
        and live["mode"] == "Hybrid"
        and set(rank["results"]) == set(MODES)
        and all(
            labels(PATH.with_name("questions.csv"), rank["results"][mode]["cases"])
            for mode in MODES
        )
        and labels(PATH.with_name("mapping_questions.csv"), live["cases"])
    ):
        raise SystemExit(
            "Reports must match the current SAP dataset, question sets and hosted top-5 settings."
        )


def lookup(tid):
    time.sleep(1)
    return (
        client()
        .api.trace.get(tid, request_options={"max_retries": 0, "timeout_in_seconds": 8})
        .total_cost
    )


def main():
    rank = read_report(ROOT / "evaluation-pinecone.json")
    live = read_report(ROOT / "evaluation-live.json")
    try:
        validate(rank, live)
        report = summarize(rank, live, lookup)
    except (KeyError, TypeError, AttributeError):
        raise SystemExit(
            "Incomplete evaluation data. Regenerate both reports."
        ) from None
    output = ROOT / "evaluation-live-summary.json"
    temp = output.with_suffix(".json.tmp")
    temp.write_text(json.dumps(report, indent=2), encoding="utf-8")
    temp.replace(output)
    print(
        json.dumps({k: v for k, v in report.items() if k != "cost_by_trace"}, indent=2)
    )


if __name__ == "__main__":
    main()
