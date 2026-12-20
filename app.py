import os

import streamlit as st

from pipeline import run_query
from retrieval import MODES, Catalog
from tracing import enabled

st.set_page_config(page_title="SAP Metadata", page_icon="📖")


@st.cache_resource
def load_catalog(backend):
    return Catalog(backend)


with st.sidebar:
    st.markdown("### Search settings")
    mode = st.radio("Retrieval strategy", MODES, index=2)
    k = st.slider(
        "Records to retrieve",
        1,
        10,
        5,
        help="Direct code lookups include all matching tables.",
    )
    backend = st.selectbox(
        "Vector storage",
        ["Local", "Pinecone"],
        index=int(bool(os.getenv("PINECONE_API_KEY"))),
        disabled=mode == "BM25",
    )
    online = st.toggle(
        "Generate with OpenRouter",
        value=bool(os.getenv("OPENROUTER_API_KEY")),
        disabled=not os.getenv("OPENROUTER_API_KEY"),
    )
    if online:
        st.caption("OpenRouter receives your question and retrieved records.")

    else:
        st.info(
            "Local lookup · Enter a field such as MARA-MATNR or a business name such as Safety stock. "
            "Add an OpenRouter key for natural language answers."
        )
    if enabled():
        st.caption(
            "Langfuse tracing requested · includes questions, retrieved IDs and answers."
        )
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.turns = []

catalog = load_catalog(backend)
st.markdown(":green[**DATA DICTIONARY**]　 /　 WEEK 02")
st.title("SAP Metadata Mapper")
st.write(
    "Translate SAP field codes into business definitions or find the field behind a business term."
)
st.caption("100 field mappings　 ·　 10 SAP tables　 ·　 MM / SD / FI")
if backend == "Pinecone" and mode != "BM25":
    st.sidebar.caption(f"Metadata namespace · {catalog.namespace}")
turns = st.session_state.setdefault("turns", [])


def display(turn):
    with st.chat_message("user"):
        st.write(turn["question"])
    with st.chat_message("assistant"):
        st.markdown(turn["answer"])
        st.caption(turn["label"])
        stats = turn.get("stats", {})
        if stats.get("trace_warning"):
            st.warning(
                "Tracing unavailable. Check Langfuse settings and run smoke_trace.py."
            )
        if stats.get("trace_id"):
            st.caption(f"Trace ID · {stats['trace_id']}")
        with st.expander(f"Inspect sources ({len(turn['hits'])})"):
            for rank, (mid, score) in enumerate(turn["hits"], 1):
                row = catalog.docs[mid].metadata
                st.markdown(
                    f"**{rank}. {mid}**　{row['business_name']} · {row['entity']}"
                )
                st.caption(f"Retrieval score {score:.5f}")
                st.json(row, expanded=True)


for turn in turns:
    display(turn)
question = st.chat_input(
    "Enter a field code or describe a business concept…", max_chars=500
)
if not turns:
    st.subheader("Try a lookup")
    for col, (label, sample) in zip(
        st.columns(3),
        [
            ("Explain MATNR", "What does MARA-MATNR mean?"),
            ("Find safety stock", "Which field represents safety stock?"),
            ("Compare NETWR", "What does NETWR mean?"),
        ],
    ):
        if col.button(label, use_container_width=True):
            question = sample

if question and question.strip():
    if mode != "BM25" and backend == "Pinecone" and not os.getenv("PINECONE_API_KEY"):
        st.warning("Configure Pinecone and run ingestion, or choose Local.")
        st.stop()
    stats = {}
    try:
        with st.spinner("Matching field definitions…"):
            hits, result = run_query(catalog, question, mode, k, online, stats)
    except Exception as error:  # noqa: BLE001 - avoid exposing provider payloads in the UI
        st.error(
            f"Could not complete {stats.get('error_stage', 'query')} ({type(error).__name__}). "
            "Check model access, service settings and ingestion. "
            "For offline lookup use BM25 with generation off."
        )
    else:
        label = mode + (f" · {backend}" if mode != "BM25" else "")
        label += " · OpenRouter" if online else " · Local lookup"
        label += f" · {stats['latency_ms']:.0f} ms"
        if "total_tokens" in stats:
            label += f" · {stats['total_tokens']} tokens"
        turns.append(
            {
                "question": question,
                "answer": result,
                "hits": hits,
                "label": label,
                "stats": stats,
            }
        )
        st.rerun()
