"""Read recorded evaluation artifacts without querying any external services."""

import json
from statistics import mean

import streamlit as st

import ui
from retrieval import MODES, Catalog
from summarize_sap import summarize

LOCAL = "Local · Hybrid"
HOSTED = "Hosted · Pinecone + OpenRouter"
LABELS = {
    "technical": "Technical to business",
    "business": "Business to technical",
    "description": "Natural language",
    "ambiguous": "Shared fields",
    "unknown": "Unknown fields",
}


def load_report(root, filename, namespace, backend):
    path = root / filename
    if not path.exists():
        return None
    try:
        report = json.loads(path.read_text(encoding="utf-8-sig"))
        if (
            report["namespace"] != namespace
            or report.get("backend", report.get("retrieval_backend")) != backend
        ):
            raise ValueError
        if filename != "evaluation-live-summary.json" and report["k"] != 5:
            raise ValueError
        if filename in ("evaluation-local.json", "evaluation-pinecone.json"):
            for mode in MODES:
                data = report["results"][mode]
                if not data["cases"] or not all(
                    0 <= data["mean"][key] <= 1 for key in ("rr", "hit", "recall")
                ):
                    raise ValueError
        elif filename in ("evaluation-live.json", "evaluation-mapping.json"):
            if not report["cases"] or report["openrouter"] != (backend == "Pinecone"):
                raise ValueError
            if not all(
                {"stats", "question", "expected", "answer", "passed", "direction"}
                <= row.keys()
                for row in report["cases"]
            ):
                raise ValueError
        elif "measured_at" not in report:
            raise ValueError
        return report
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        st.warning(f"Skipped {filename}. Check its format and dataset namespace.")
        return None


def aggregate_cost(summary, live, calls):
    if not summary or not live or not calls:
        return "N/A"
    if (
        summary.get("measured_at") != live.get("measured_at")
        or summary.get("namespace") != live.get("namespace")
        or summary.get("cost_coverage") != calls
        or summary.get("model_calls") != calls
    ):
        return "N/A"
    amount = summary.get("langfuse_reported_cost_usd")
    if not isinstance(amount, (int, float)) or amount <= 0:
        return "N/A"
    return f"${amount:,.6f}" if amount >= 0.000001 else "< $0.000001"


def meter(value, label, tone="blue"):
    return f'<div class="meter {tone}"><div><i style="width:{value * 100:.3f}%"></i></div><b>{label}</b></div>'


def rankings(bench, hosted):
    if not bench:
        st.info(
            "No matching retrieval report. Run the retrieval evaluation for this dataset."
        )
        return
    count = len(bench["results"]["BM25"]["cases"])
    k = bench["k"]
    origin = "Hosted · Pinecone" if hosted else "Local · MiniLM"
    chart = ""
    for label, key in [("Hit rate", "hit"), ("Recall", "recall"), ("MRR", "rr")]:
        bars = ""
        for mode, tone in zip(MODES, ["slate", "blue", "teal"], strict=True):
            value = bench["results"][mode]["mean"][key]
            display = f"{value:.3f}" if key == "rr" else f"{value:.1%}"
            bars += f'<div class="series"><span>{mode}</span>{meter(value, display, tone)}</div>'
        chart += f"<div><b>{label} @{k}</b>{bars}</div>"
    st.html(f"""<section class="panel"><div class="cardtop"><div class="sectionlabel">Retrieval comparison</div>
        <span class="badge">{origin} · {count} questions</span></div>
        <div class="charts">{chart}</div>
        <small>Hit rate counts questions with a match. Recall measures expected fields found. MRR rewards earlier matches.</small></section>""")


def percent(value):
    return f"{value:.1%}" if value is not None else "N/A"


def results(live, summary, hosted):
    rows = live["cases"]
    # Reuse the reporting utility's scoring definitions. No cost lookup on reruns.
    metrics = summarize({"backend": live["backend"], "results": {}}, live)
    overall = metrics["all_cases"]
    cite = metrics["exact_citations_on_answerable_cases"]
    timing = metrics["timing"]
    calls = metrics["model_calls"]
    tokens = metrics["tokens"]
    total = tokens["total_tokens"]["reported_sum"]
    latency = (timing["latency_ms"] or {}).get("mean")
    cost = aggregate_cost(summary, live, calls) if hosted else "N/A"
    st.caption(
        f"{'Hosted · Pinecone + OpenRouter' if hosted else 'Local benchmark · generation off'}　 ·　 {len(rows)} answer cases　 ·　 Top {live['k']}　 ·　 {live.get('measured_at', '')[:19].replace('T', ' ')} UTC"
    )
    cols = st.columns(4)
    cols[0].metric("Cases passed", f"{overall['correct']} / {overall['cases']}")
    cols[1].metric("Mean latency", ui.milliseconds(latency))
    cols[2].metric(
        "Reported tokens", f"{total:,}" if total is not None else "Unavailable"
    )
    cols[3].metric(
        "LLM cost · USD",
        cost,
        help="N/A when the summary is absent, out of date or missing cost coverage for any model call.",
    )
    left, right = st.columns(2)
    with left:
        items = ""
        for key, label in LABELS.items():
            group = metrics["by_direction"].get(key)
            if group:
                text = f"{group['correct']} / {group['cases']}"
                items += f'<div class="category"><span>{label}</span>{meter(group["rate"], text, "teal")}</div>'
        st.html(
            f'<section class="panel"><div class="sectionlabel">Category performance</div>{items}</section>'
        )
    with right:
        correct = metrics["answerable_correctness"]
        values = [
            ("Answer correctness", percent(correct["rate"])),
            ("Exact citations", percent(cite["rate"])),
            ("Execution errors", str(metrics["execution_errors"])),
        ]
        detail = "".join(
            f'<div class="detail"><span>{label}</span><b>{value}</b></div>'
            for label, value in values
        )
        st.html(f"""<section class="panel"><div class="sectionlabel">Answer quality</div>{detail}
        <small>Correctness and citations use {cite["cases"]} answerable cases. Overall pass rate includes unknown fields ({percent(overall["rate"])}).</small></section>""")


def performance(live):
    stats = [row["stats"] for row in live["cases"]]
    calls = sum(bool(s.get("model_called")) for s in stats)

    def line(title, value):
        return f'<div class="detail"><span>{title}</span><b>{value}</b></div>'

    times = usage = ""
    for key, label in [
        ("retrieval_ms", "Retrieval"),
        ("generation_ms", "Generation"),
        ("latency_ms", "End to end"),
    ]:
        values = [s[key] for s in stats if s.get(key) is not None]
        times += line(label, ui.milliseconds(mean(values)) if values else "N/A")
    for key, label in [
        ("input_tokens", "Input"),
        ("output_tokens", "Output"),
        ("total_tokens", "Total"),
    ]:
        values = [s[key] for s in stats if s.get(key) is not None]
        usage += line(label, f"{sum(values):,}" if values else "N/A")
    st.html(f"""<div class="charts two"><div class="panel"><div class="sectionlabel">Average latency</div>{times}
    <small>Measured before the final trace flush.</small></div>
    <div class="panel"><div class="sectionlabel">Token usage</div>{usage}
    <small>Totals reported for {len(values)} of {calls} model calls.</small></div></div>""")


def inspect_cases(live):
    st.markdown("### Inspect answers")
    failed = st.checkbox("Only show failed cases")
    subset = [r for r in live["cases"] if not failed or not r["passed"]]
    if not subset:
        st.success("All cases passed.")
        return
    item = st.selectbox(
        "Question",
        subset,
        format_func=lambda r: ("✓ " if r["passed"] else "✗ ") + r["question"],
    )
    st.caption("Expected · " + (item["expected"] or "Insufficient information"))
    if item.get("error"):
        st.error(item["error"])
    else:
        st.markdown(item["answer"])
    with st.expander("Retrieved fields and trace details"):
        st.json({"retrieved": item.get("retrieved", []), **item.get("stats", {})})


def dashboard(root=ui.ROOT):
    ui.heading(
        "Evaluation Dashboard",
        "Compare retrieval strategies and inspect the evidence behind each answer.",
        compact=True,
    )
    ui.corpus()
    namespace = Catalog().namespace
    live = load_report(root, "evaluation-live.json", namespace, "Pinecone")
    rank = load_report(root, "evaluation-pinecone.json", namespace, "Pinecone")
    summary = load_report(root, "evaluation-live-summary.json", namespace, "Pinecone")
    choices = ([HOSTED] if live or rank else []) + [LOCAL]
    hosted = st.selectbox("Evaluation source", choices) == HOSTED
    if not hosted:
        live = load_report(root, "evaluation-mapping.json", namespace, "Local")
        rank = load_report(root, "evaluation-local.json", namespace, "Local")
        summary = None
    elif live and summary and summary["measured_at"] != live.get("measured_at"):
        st.warning(
            "The summary is from a different run. Refresh it with python summarize_sap.py."
        )
        summary = None
    with st.sidebar:
        st.divider()
        st.html('<div class="kicker">EVALUATION RUN</div>')
        st.markdown("**Hosted · Pinecone**" if hosted else "**Local benchmark**")
        if live:
            st.caption(f"{live['mode']} · {live.get('model') or 'Local lookup'}")
        if not hosted and len(choices) == 1:
            st.caption(
                "Hosted results appear here when you save the evaluation files in the project folder."
            )
        st.button(
            "Refresh reports", icon=":material/refresh:", use_container_width=True
        )
        for title, data in [
            ("Answers", live),
            ("Retrieval", rank),
            ("Summary", summary if live else None),
        ]:
            if data:
                source = "hosted" if hosted else "local"
                st.download_button(
                    f"{title} JSON",
                    json.dumps(data, indent=2),
                    file_name=f"{source}-{title.lower()}.json",
                    mime="application/json",
                    icon=":material/download:",
                    use_container_width=True,
                )
    if live:
        results(live, summary, hosted)
    else:
        st.info("No matching answer report for this source.")
    rankings(rank, hosted)
    if live:
        performance(live)
        inspect_cases(live)
    with st.expander("Report files and benchmark scope"):
        st.write(
            "These small synthetic tests measure field lookup and exact matches on the final rendered answers. They do not establish accuracy on production SAP data."
        )
        st.write(
            "Hosted results use evaluation-pinecone.json, evaluation-live.json and evaluation-live-summary.json. Local benchmarks use evaluation-local.json and evaluation-mapping.json."
        )
        st.caption(
            "The dashboard only reads files. Reload after running the evaluation commands in the README."
        )
