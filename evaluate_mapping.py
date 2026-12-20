"""Evaluate final citations and all displayed metadata, separately from rank metrics."""

import argparse
import csv
import json
import re

from assistant import FALLBACK, answer, mapping_search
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
        hits = mapping_search(catalog, question, mode, k)
        docs = {mid: catalog.docs[mid] for mid, _ in hits}
        result = answer(question, list(docs.values()), online)
        passed = check(result, case["expected"].split(), docs)
        rows.append({**case, "passed": passed, "answer": result})
    return {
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
    args = parser.parse_args()
    report = evaluate(backend=args.backend, online=args.online)
    print(json.dumps(report, indent=2))
    raise SystemExit(report["passed"] != report["total"])
