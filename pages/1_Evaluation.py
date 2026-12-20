"""Read-only dashboard. Never run a billable evaluation on a Streamlit rerun."""

import json
from pathlib import Path
from statistics import median

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
st.set_page_config(page_title="Mapper evaluations", page_icon="📊", layout="wide")
st.markdown(":green[**SAP METADATA MAPPER**]  /  WEEK 02")
st.title("Evaluation results")
live = ROOT / "evaluation-live.json"
reports = {"Local · Hybrid": ROOT / "evaluation-mapping.json"}
if live.exists():
    reports = {"Hosted · Pinecone + OpenRouter": live, **reports}
else:
    st.info(
        "No hosted report saved yet. Run this command from the repository and refresh."
    )
    st.code("python evaluate_mapping.py --backend Pinecone --online --save")
choice = st.selectbox("Answer evaluation", list(reports))
report = json.loads(reports[choice].read_text(encoding="utf8"))
rows = report["cases"]
metrics = [row.get("stats", {}) for row in rows]
times = [s["latency_ms"] for s in metrics if s.get("latency_ms") is not None]
tokens = [s["total_tokens"] for s in metrics if "total_tokens" in s]
st.caption(
    f"{report.get('measured_at', 'Saved run')} · {report['mode']} · Top {report['k']} · {report.get('model') or 'Local lookup'}"
)
cols = st.columns(4)
cols[0].metric("Answers passed", f"{report['passed']} / {report['total']}")
cols[1].metric(
    "Median query time", f"{median(times):,.0f} ms" if times else "Unavailable"
)
cols[2].metric("Reported tokens", f"{sum(tokens):,}" if tokens else "Unavailable")
cols[3].metric("Execution errors", sum("error" in r for r in rows))
calls = sum(s.get("model_called", False) for s in metrics)
st.caption(
    f"Token counts available for {len(tokens)} of {calls} model calls. Timings include retrieval and answer generation before trace export."
)
st.subheader("Answer quality by question type")
frame = pd.DataFrame(
    [
        {
            "Category": r["direction"],
            "Pass": int(r["passed"]),
            "Fail": int(not r["passed"]),
        }
        for r in rows
    ]
)
st.bar_chart(
    frame.groupby("Category").sum(),
    horizontal=True,
    stack=True,
    color=["#08786A", "#C65030"],
    height=230,
)
st.subheader("Inspect answers")
failed = st.checkbox("Only show failed cases")
subset = [r for r in rows if not failed or not r["passed"]]
if subset:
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
    with st.expander("Retrieval and timing details"):
        st.json({"retrieved": item.get("retrieved", []), **item.get("stats", {})})
else:
    st.success("All cases passed.")
st.divider()
st.subheader("Local retrieval benchmark")
bench = json.loads((ROOT / "evaluation-local.json").read_text(encoding="utf8"))
st.caption(
    "Separate 15-question ranking test using local vectors. These metrics measure retrieval only."
)
st.dataframe(
    [
        {
            "Strategy": mode,
            "Hit @5": f"{data['mean']['hit']:.1%}",
            "Recall @5": f"{data['mean']['recall']:.1%}",
            "MRR @5": round(data["mean"]["rr"], 3),
        }
        for mode, data in bench["results"].items()
    ],
    hide_index=True,
)
