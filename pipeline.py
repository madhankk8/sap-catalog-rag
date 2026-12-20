"""One measured query path for chat, evaluation and the export smoke test."""

from assistant import FALLBACK, answer, mapping_search
from tracing import callbacks, client, enabled, observe, safe


def run_query(catalog, question, mode, k, online, stats, *, name="sap-metadata-mapper"):
    lf = safe(stats, client) if enabled() else None
    settings = {
        "strategy": mode,
        "backend": catalog.backend if mode != "BM25" else "Local",
        "top_k": k,
        "online": online,
        "namespace": catalog.namespace,
    }
    stats["model_called"] = False
    try:
        with observe(lf, stats, name, "chain", question, settings) as (root, trace):
            if root is not None:
                stats["trace_id"] = root.trace_id
                from opentelemetry.trace import get_current_span

                stats["recording"] = get_current_span().is_recording()
            with observe(lf, stats, "retrieval", "retriever", question, settings) as (
                _,
                retrieval,
            ):
                hits = mapping_search(catalog, question, mode, k)
                docs = [catalog.docs[mid] for mid, _ in hits]
                retrieval["output"] = [
                    {"id": mid, "score": float(score)} for mid, score in hits
                ]
            with observe(
                lf,
                stats,
                "generation",
                "chain",
                question,
                {"sources": [doc.id for doc in docs]},
            ) as (span, generation):
                result = answer(
                    question,
                    docs,
                    online,
                    handlers=callbacks(span, stats) if online else [],
                )
                generation["output"] = result
                generation["metadata"] = {
                    key: value
                    for key, value in stats.items()
                    if key.endswith("_tokens") or key == "model_called"
                }
            trace["output"] = result
            trace["metadata"] = {"fallback": result == FALLBACK, "matches": len(hits)}
            return hits, result
    finally:
        stats["latency_ms"] = stats.pop(name + "_ms", None)
        if lf is not None:
            safe(stats, lf.flush)
