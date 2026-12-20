import os

import streamlit as st

from assistant import answer
from retrieval import MODES, Catalog

st.set_page_config(page_title="SAP Catalog Intelligence", page_icon="📦")


@st.cache_resource
def load_catalog(backend):
    return Catalog(backend)


with st.sidebar:
    st.markdown("### Search settings")
    mode = st.radio("Retrieval strategy", MODES, index=2)
    k = st.slider("Records to retrieve", 1, 10, 5)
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
        if os.getenv("TRACE_LANGFUSE", "").lower() == "true":
            st.caption("Langfuse tracing enabled.")
    else:
        st.info(
            "Local lookup · Enter a material ID or a full description and specification. "
            "Add an OpenRouter key for natural language answers."
        )
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.turns = []

catalog = load_catalog(backend)
st.markdown(":green[**MATERIAL MASTER**]　 /　 WEEK 02")
st.title("SAP Catalog Intelligence Assistant")
st.caption("100 synthetic materials　 ·　 3 plants　 ·　 Prices in USD")
turns = st.session_state.setdefault("turns", [])


def display(turn):
    with st.chat_message("user"):
        st.write(turn["question"])
    with st.chat_message("assistant"):
        st.markdown(turn["answer"])
        st.caption(turn["label"])
        with st.expander(f"Inspect sources ({len(turn['hits'])})"):
            for rank, (mid, score) in enumerate(turn["hits"], 1):
                row = catalog.docs[mid].metadata
                st.markdown(
                    f"**{rank}. {mid}**　{row['description']} · {row['specification']}"
                )
                st.caption(f"Retrieval score {score:.5f}")
                st.json(row, expanded=True)


for turn in turns:
    display(turn)
question = st.chat_input("Ask about a material, price or lead time…", max_chars=500)
if not turns:
    st.subheader("Try a lookup")
    for col, (label, sample) in zip(
        st.columns(3),
        [
            ("Unit price", "What is the price of MAT-100003?"),
            ("Stock by plant", "Show stock for MAT-100082"),
            ("Lead time", "Lead time for stainless ball valve DN40"),
        ],
    ):
        if col.button(label, use_container_width=True):
            question = sample

if question and question.strip():
    if mode != "BM25" and backend == "Pinecone" and not os.getenv("PINECONE_API_KEY"):
        st.warning("Configure Pinecone and run ingestion, or choose Local.")
        st.stop()
    stage = "retrieval"
    try:
        with st.spinner("Checking material records…"):
            hits = catalog.search(question, mode, k)
            stage = "generation"
            result = answer(question, [catalog.docs[mid] for mid, _ in hits], online)
    except Exception as error:  # noqa: BLE001 - avoid exposing provider payloads in the UI
        st.error(
            f"Could not complete {stage} ({type(error).__name__}). "
            "Check model access, service settings and ingestion. "
            "For offline lookup use BM25 with generation off."
        )
    else:
        label = mode + (f" · {backend}" if mode != "BM25" else "")
        label += " · OpenRouter" if online else " · Local lookup"
        turns.append(
            {"question": question, "answer": result, "hits": hits, "label": label}
        )
        st.rerun()
