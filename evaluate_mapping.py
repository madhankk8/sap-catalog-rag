"""Evaluate final citations and all displayed metadata, separately from rank metrics."""

import argparse
import csv
import json
import os
import re
from datetime import UTC, datetime

from assistant import FALLBACK
from pipeline import run_query
from retrieval import PATH, Catalog


def cases():
    with PATH.with_name("mapping_questions.csv").open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def check(result, expected, docs):
    if not expected:
        return result == FALLBACK
    parts = result.split("\n\n---\n\n")
    found = []
    for part in parts:
        source = re.search(r"\*\*Source\*\* · \[([A-Z0-9_.]+)\]", part)
        if not source:
            if "multiple tables" in part:
                continue
            return False
        mid = source[1]
        if mid not in docs:
            return False
        found.append(mid)
        row = docs[mid].metadata
        for label, key in [
            ("Technical field", "field"),
            ("Business name", "business_name"),
            ("Table", "table"),
            ("Module", "module"),
            ("Definition", "definition"),
            ("Data type", "data_type"),
        ]:
            if f"**{label}** · {row[key]}" not in part.replace("`", ""):
                return False
    return sorted(found) == sorted(expected)


def evaluate(backend="Local", mode="Hybrid", k=5, online=False):
    catalog = Catalog(backend)
    rows = []
    for case in cases():
        question = case["question"]
        stats = {}
        try:
            hits, result = run_query(catalog, question, mode, k, online, stats)
            docs = {mid: catalog.docs[mid] for mid, _ in hits}
            passed = check(result, case["expected"].split(), docs)
            rows.append(
                {
                    **case,
                    "passed": passed,
                    "answer": result,
                    "stats": stats,
                    "retrieved": list(docs),
                }
            )
        except Exception as exc:  # noqa: BLE001 - only record error classes
            rows.append(
                {
                    **case,
                    "passed": False,
                    "answer": "",
                    "stats": stats,
                    "error": type(exc).__name__,
                }
            )
    return {
        "measured_at": datetime.now(UTC).isoformat(),
        "namespace": catalog.namespace,
        "model": os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
        if online
        else None,
        "backend": backend,
        "mode": mode,
        "k": k,
        "openrouter": online,
        "passed": sum(row["passed"] for row in rows),
        "total": len(rows),
        "cases": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["Local", "Pinecone"], default="Local")
    parser.add_argument(
        "--online", action="store_true", help="Call OpenRouter for generation"
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="Save this hosted run for the Streamlit evaluation page",
    )
    args = parser.parse_args()
    if args.save and not (args.online and args.backend == "Pinecone"):
        parser.error("--save requires --backend Pinecone --online")
    if args.online and not os.getenv("OPENROUTER_API_KEY"):
        parser.error("Missing OpenRouter configuration")
    if args.backend == "Pinecone" and not os.getenv("PINECONE_API_KEY"):
        parser.error("Missing Pinecone configuration")
    report = evaluate(backend=args.backend, online=args.online)
    if args.save:
        output = PATH.parents[1] / "evaluation-live.json"
        temp = output.with_suffix(".json.tmp")
        temp.write_text(json.dumps(report, indent=2), encoding="utf8")
        temp.replace(output)
        print(
            f"Saved {report['passed']}/{report['total']} passing cases to {output.name}"
        )
    else:
        print(json.dumps(report, indent=2))
    raise SystemExit(report["passed"] != report["total"])
