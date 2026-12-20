"""Evaluate ranked metadata IDs without calling a generator."""

import argparse
import csv
import json
from statistics import mean

from retrieval import MODES, PATH, REV, Catalog


def metrics(ids, expected):
    ranks = [i for i, mid in enumerate(ids, 1) if mid in expected]
    return {
        "hit": int(bool(ranks)),
        "recall": len(ranks) / len(expected),
        "rr": 1 / ranks[0] if ranks else 0,
    }


def evaluate(backend, k):
    catalog = Catalog(backend)
    with PATH.with_name("questions.csv").open() as f:
        cases = list(csv.DictReader(f))
    report = {
        "backend": backend,
        "k": k,
        "namespace": catalog.namespace,
        "model_revision": REV,
        "results": {},
    }
    for mode in MODES:
        rows = []
        for case in cases:
            expected = set(case["expected"].split())
            if not expected or not expected <= catalog.docs.keys():
                raise ValueError(case)
            ids = [mid for mid, _ in catalog.search(case["question"], mode, k)]
            rows.append({**case, "retrieved": ids, **metrics(ids, expected)})
        summary = {
            key: mean(row[key] for row in rows) for key in ("hit", "recall", "rr")
        }
        report["results"][mode] = {"mean": summary, "cases": rows}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=["Local", "Pinecone"], default="Local")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.backend, args.k), indent=2))
