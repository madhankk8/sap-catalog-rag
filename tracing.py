"""Optional Langfuse v3 spans. Keep provider exceptions out of telemetry."""

import os
from contextlib import ExitStack, contextmanager
from functools import lru_cache
from time import perf_counter

from langchain_core.callbacks import BaseCallbackHandler


def enabled():
    return os.getenv("TRACE_LANGFUSE", "").strip().lower() == "true"


@lru_cache(maxsize=1)
def client():
    from langfuse import Langfuse

    if not all(os.getenv(k) for k in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")):
        raise ValueError("Missing Langfuse credentials")
    return Langfuse(
        base_url=os.getenv("LANGFUSE_BASE_URL") or os.getenv("LANGFUSE_HOST") or None
    )


class Usage(BaseCallbackHandler):
    """Read counts reported by LangChain. Missing usage stays missing."""

    def __init__(self, stats):
        self.stats = stats

    def on_llm_start(self, *args, **kwargs):
        self.stats["model_called"] = True

    def on_llm_end(self, response, **kwargs):
        for batch in response.generations:
            for generation in batch:
                usage = getattr(
                    getattr(generation, "message", None), "usage_metadata", None
                )
                if usage:
                    for key in ("input_tokens", "output_tokens", "total_tokens"):
                        if isinstance(usage.get(key), int):
                            self.stats[key] = self.stats.get(key, 0) + usage[key]


def safe(stats, call):
    try:
        return call()
    except Exception as exc:  # noqa: BLE001 - observability must not disable search
        stats["trace_warning"] = type(exc).__name__
        return None


def callbacks(span, stats):
    handlers = [Usage(stats)]
    if span is not None:

        def create():
            from langfuse.langchain import CallbackHandler

            class Handler(CallbackHandler):
                def on_llm_error(self, error, **kwargs):
                    super().on_llm_error(RuntimeError(type(error).__name__), **kwargs)

                def on_chain_error(self, error, **kwargs):
                    super().on_chain_error(RuntimeError(type(error).__name__), **kwargs)

            return Handler(
                public_key=os.environ["LANGFUSE_PUBLIC_KEY"],
                trace_context={"trace_id": span.trace_id, "parent_span_id": span.id},
            )

        handler = safe(stats, create)
        if handler is not None:
            handlers.append(handler)
    return handlers


@contextmanager
def observe(lf, stats, name, kind, question, metadata):
    stack = ExitStack()
    span = None
    if lf is not None:
        span = safe(
            stats,
            lambda: stack.enter_context(
                lf.start_as_current_observation(
                    name=name, as_type=kind, input=question, metadata=metadata
                )
            ),
        )
    start = perf_counter()
    updates = {}
    try:
        yield span, updates
    except Exception as exc:
        updates.update(level="ERROR", status_message=type(exc).__name__)
        stats.setdefault("error_stage", name)
        raise
    finally:
        stats[name + "_ms"] = round((perf_counter() - start) * 1000, 2)
        if span is not None:
            safe(stats, lambda: span.update(**updates))
        # Close without passing raw provider errors or request headers to OTel.
        safe(stats, stack.close)
