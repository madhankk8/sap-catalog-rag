"""Shared presentation for the mapper and its saved evaluations."""

import base64
import re
from html import escape
from pathlib import Path

import streamlit as st

from generate import TABLES
from retrieval import documents

ROOT = Path(__file__).parent


def theme():
    st.html(ROOT / "style.css")


def illustration(svg, name):
    data = base64.b64encode(
        svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ').encode()
    ).decode()
    return f'<img class="{name}" alt="" src="data:image/svg+xml;base64,{data}">'


def brand():
    logo = """<svg width="38" height="38" viewBox="0 0 40 40">
    <rect width="40" height="40" rx="11" fill="#145de4"/>
    <path d="M8 14 20 8 32 14 20 20Z" fill="white"/>
    <path d="m8 20 12 6 12-6M8 26l12 6 12-6" stroke="#b6ebff" stroke-width="2.5" fill="none"/>
    </svg>"""
    st.html(
        f'<div class="brand">{illustration(logo, "logo")}<b>SAP Metadata<br>Mapper</b></div>'
    )


def heading(title, subtitle, *, compact=False):
    # A stack of linked data tables, drawn inline so the demo needs no CDN.
    plates = ""
    for i, color in enumerate(("#174ec7", "#197bfa", "#56c7ff")):
        plates += f"""<g transform="translate(0 {48 - 24 * i})">
        <path d="M92 66v10l80 40 80-40V66" fill="#0a388f" stroke="#6dcaff"/>
        <path d="M92 66l80 40 80-40-80-40Z" fill="{color}" stroke="#a5e9ff"/>
        <path d="m112 56 80 40m-60-50 80 40m-60-50 80 40m-120 0 80-40m-60 50 80-40m-60 50 80-40"
        fill="none" stroke="#def9ff" opacity=".68"/></g>"""
    art = f"""<svg aria-hidden="true" class="illustration" viewBox="0 0 340 190">
    <defs><pattern id="mesh" width="64" height="32" patternUnits="userSpaceOnUse">
    <path d="M0 0 64 32M0 32 64 0" stroke="#a9e2ff" opacity=".2"/></pattern></defs>
    <rect width="340" height="190" fill="url(#mesh)"/>
    <path d="m97 77-47-23V28m48 87-48 24v18m196-70 47-24V42m-48 77 52 26"
    stroke="#65dfff" stroke-width="1.7" fill="none"/>
    <g fill="#c9fcff" stroke="#50d9ff" stroke-width="3">
    <circle cx="50" cy="28" r="5"/><circle cx="50" cy="157" r="5"/>
    <circle cx="293" cy="42" r="5"/><circle cx="297" cy="145" r="5"/></g>{plates}</svg>"""
    st.html(f"""<section class="mast {"compact" if compact else ""}">{illustration(art, "illustration")}
    <div class="eyebrow">SAP METADATA MAPPER</div>
    <h1>{escape(title)}</h1><div class="intro">{escape(subtitle)}</div>
    </section>""")


def corpus():
    rows = documents()
    modules = sorted({d.metadata["module"] for d in rows.values()})
    st.caption(
        f"{len(rows)} synthetic mappings  ·  {len(TABLES)} SAP tables  ·  {' / '.join(modules)}  ·  Teaching dataset only. No live SAP data."
    )


def architecture(mode, backend, online):
    steps = [
        ("Question", "Field or concept"),
        (
            "Retrieval",
            {
                "BM25": "Keyword search",
                "Hybrid": f"BM25 + MiniLM · {backend}",
                "Dense": f"MiniLM · {backend}",
            }[mode],
        ),
        ("Selection", "OpenRouter" if online else "Local rules"),
        ("Validation", "Check source IDs"),
        ("Answer", "Cited mappings"),
    ]
    nodes = "".join(
        f"<div><b>{i:02} &nbsp; {label}</b><small>{detail}</small></div>"
        for i, (label, detail) in enumerate(steps, 1)
    )
    st.html(
        f'<div class="panel"><div class="sectionlabel">How the assistant works</div><div class="flow">{nodes}</div></div>'
    )


def cards(answer, hits, docs):
    # Only display fields from retrieved documents with validated citations.
    ids = re.findall(r"\*\*Source\*\* · \[([A-Z0-9_.]+)\]", answer)
    available = dict(hits)
    if not ids or any(mid not in available or mid not in docs for mid in ids):
        st.info(answer)
        return
    rows = [docs[mid].metadata for mid in ids]
    if len(rows) > 1 and len({r["field"] for r in rows}) == 1:
        st.info(
            f"{rows[0]['field']} appears in {len(rows)} tables. Choose the table that matches your business context."
        )
    for mid, row in zip(ids, rows, strict=True):
        r = {key: escape(value) for key, value in row.items()}
        details = "".join(
            f"<div><small>{label}</small><b>{r[key]}</b></div>"
            for label, key in [
                ("Technical field", "field"),
                ("Table", "table"),
                ("Module", "module"),
                ("Data type", "data_type"),
            ]
        )
        sample = (
            f"<p>Synthetic example · {r['example']}</p>"
            if f"Synthetic example** · `{row['example']}`" in answer
            else ""
        )
        st.html(f"""<article class="panel mapping"><div class="cardtop"><strong>{r["business_name"]}</strong>
        <span class="badge">Source [{mid}]</span></div>
        <p>{r["definition"]}</p><div class="properties">{details}</div>
        <small>{r["entity"]} &nbsp; · &nbsp; Retrieval score {available[mid]:.5f}</small>{sample}</article>""")


def milliseconds(value):
    if value is None:
        return "N/A"
    return f"{value / 1000:.3f} s" if value >= 1000 else f"{value:,.1f} ms"
