import os

import streamlit as st

import ui
from pipeline import run_query
from retrieval import MODES, Catalog
from tracing import enabled

st.set_page_config(
    page_title="SAP Metadata Mapper", page_icon=":material/layers:", layout="wide"
)
ui.theme()


@st.cache_resource
def load_catalog(backend):
    return Catalog(backend)


def display(turn, catalog):
    with st.chat_message("user", avatar=":material/person:"):
        st.text(turn["question"])
    stats = turn["stats"]
    ui.cards(turn["answer"], turn["hits"], catalog.docs)
    tokens = stats.get("total_tokens")
    st.caption(
        f"{turn['label']}　 ·　 {ui.milliseconds(stats.get('latency_ms'))}　 ·　 Tokens {tokens if tokens is not None else 'N/A'}"
    )
    if stats.get("trace_warning"):
        st.warning(
            "Tracing unavailable. Check Langfuse settings and run smoke_trace.py."
        )
    with st.expander(f"Inspect sources and trace ({len(turn['hits'])} retrieved)"):
        st.caption(
            f"Retrieval {ui.milliseconds(stats.get('retrieval_ms'))}  ·  Generation {ui.milliseconds(stats.get('generation_ms'))}  ·  Input tokens {stats.get('input_tokens', 'N/A')}  ·  Output tokens {stats.get('output_tokens', 'N/A')}"
        )
        st.text(f"Trace ID · {stats.get('trace_id', 'N/A')}")
        for rank, (mid, score) in enumerate(turn["hits"], 1):
            doc = catalog.docs[mid]
            st.markdown(f"**{rank}. {mid}**　 ·　 Score {score:.5f}")
            st.text(doc.page_content)


def assistant():
    with st.sidebar:
        st.divider()
        st.html('<div class="kicker">SEARCH SETTINGS</div>')
        mode = st.radio("Retrieval strategy", MODES, index=2, horizontal=True)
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
        st.caption(
            "OpenRouter receives your question and retrieved records."
            if online
            else "Local lookup supports field codes and business terms."
        )
        if enabled():
            st.caption("Langfuse tracing enabled for questions, sources and answers.")
        if st.button(
            "Clear conversation",
            icon=":material/restart_alt:",
            use_container_width=True,
        ):
            st.session_state.turns = []
    catalog = load_catalog(backend)
    turns = st.session_state.setdefault("turns", [])
    ui.heading(
        "Metadata Assistant",
        "Translate a technical field into business language or find the SAP field behind a business term.",
        compact=bool(turns),
    )
    ui.corpus()
    for turn in turns:
        display(turn, catalog)
    with st.container():
        question = st.chat_input(
            "Ask about a field code, business term or definition…", max_chars=500
        )
    if not turns:
        st.html('<div class="sectionlabel">Try an example</div>')
        examples = [
            ("Technical to business", "What does MARA-MATNR mean?", "code"),
            (
                "Business to technical",
                "Which field represents safety stock?",
                "manage_search",
            ),
            ("Ambiguous field", "What does NETWR mean?", "account_tree"),
            ("Unknown field", "What does MARA.ZMISSING mean?", "help_outline"),
        ]
        for i, (label, sample, icon) in enumerate(examples):
            if i % 2 == 0:
                columns = st.columns(2)
            if columns[i % 2].button(
                f"**{label}**  \n{sample}",
                icon=f":material/{icon}:",
                key=f"example{i}",
                use_container_width=True,
            ):
                question = sample
        ui.architecture(mode, backend, online)
    if not question or not question.strip():
        return
    if mode != "BM25" and backend == "Pinecone" and not os.getenv("PINECONE_API_KEY"):
        st.warning("Configure Pinecone and run ingestion, or choose Local.")
        return
    stats = {}
    try:
        with st.spinner("Matching field definitions…"):
            hits, result = run_query(catalog, question, mode, k, online, stats)
    except Exception as error:  # noqa: BLE001 - don't display provider payloads
        st.error(
            f"Could not complete {stats.get('error_stage', 'query')} ({type(error).__name__}). Check model access, service settings and ingestion."
        )
        return
    label = mode + (f" · {backend}" if mode != "BM25" and backend != "Local" else "")
    label += " · OpenRouter" if stats.get("model_called") else " · Local lookup"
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


views = [
    st.Page(
        assistant, title="Metadata Assistant", icon=":material/forum:", default=True
    ),
    st.Page(
        "pages/1_Evaluation.py",
        title="Evaluation Dashboard",
        icon=":material/insert_chart:",
        url_path="Evaluation",
    ),
]
page = st.navigation(views, position="hidden")
with st.sidebar:
    ui.brand()
    for view in views:
        with st.container(
            key="currentview" if page.title == view.title else "otherview"
        ):
            st.page_link(view, use_container_width=True)
page.run()
