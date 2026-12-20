# Architecture and implementation

## The business problem

A field name alone can be misleading. In this dictionary, `VBAK.NETWR` is the net value of a sales order, `VBAP.NETWR` is the value of one sales item and `EKPO.NETWR` is a purchase order line value. Summing a header value across joined items can overstate a total.

The assistant helps analysts and engineers agree on the right table and level of detail before building a report. A reviewer can inspect the exact mapping behind an answer. When the dictionary lacks the field, the assistant can decline the lookup. These are intended benefits. The project did not measure labor savings or business impact.

## Try the assistant

| Ask | What to inspect |
| --- | --- |
| What does MARA-MATNR mean? | Material number, its definition and the source `MARA.MATNR` |
| Which field represents safety stock? | Plant material planning, `MARC.EISBE`, type `QUAN` |
| Which field identifies the planner responsible for material replenishment? | MRP controller, `MARC.DISPO` |
| What does NETWR mean? | Three separate cards with table-specific definitions |
| What does MARA.ZMISSING mean? | An insufficient-information response without a substitute field |

![Local example of the cited safety stock mapping](screenshots/02-safety-stock.png)

<details>
<summary>View technical lookup, ambiguous field and unknown field examples</summary>

![Material number definition, MARA.MATNR citation and retrieved source](screenshots/04-technical-lookup.png)

![NETWR matches in EKPO, VBAK and VBAP with distinct citations](screenshots/05-ambiguous-netwr.png)

![Insufficient information for MARA.ZMISSING with no retrieved sources](screenshots/06-unknown-field.png)

</details>

## Architecture

```mermaid
flowchart TB
    CSV["Synthetic metadata CSV"] --> DOC["Clean and validate one LangChain document per TABLE.FIELD"]
    DOC --> BM["Local BM25 index"]
    DOC --> EMB["MiniLM embeddings via ONNX"]
    EMB --> PC["Pinecone metadata namespace"]
    EMB --> MAT["Local vector matrix"]
    Q["Streamlit question or evaluation case"] --> LOOK["Resolve field references and search settings"]
    LOOK --> BM
    LOOK --> V["Embed query with MiniLM"]
    V --> D["Dense cosine search"]
    PC --> D
    MAT --> D
    BM -->|Keyword only| HITS["Ranked IDs and source rows"]
    D -->|Dense only| HITS
    BM --> F["Hybrid rank fusion and code boosts"]
    D --> F
    F --> HITS
    HITS -->|Online| LLM["LangChain and OpenRouter select IDs as JSON"]
    HITS --> RULES["Direct lookup and evidence checks"]
    LLM --> CHECK["Validate selections against retrieved records"]
    RULES --> CHECK
    LOOK -->|Unknown code| FALL["Insufficient information"]
    CHECK -->|Unsupported| FALL
    CHECK -->|Supported| CARD["Render cited metadata cards from CSV values"]
    HITS -.-> LF["Optional Langfuse trace"]
    LLM -.-> LF
    CHECK -.-> LF
    EVAL["Evaluation scripts"] --> Q
    EVAL --> REPORTS["Saved ranking and answer reports"]
    REPORTS --> SUM["Consolidated summary"]
    LF -.->|Available costs| SUM
    REPORTS --> DASH["Streamlit Evaluation Dashboard"]
    SUM --> DASH
```

The diagram shows alternative retrieval paths. The selected mode determines which paths run. [The query pipeline](../pipeline.py) coordinates search, answering, timing and tracing. The dashboard reads saved reports without making model calls.

### Dataset and record-level chunking

The [CSV](../data/metadata.csv) contains **100 synthetic mappings across 10 tables**, ten per table. The teaching definitions and example values are illustrative. The application has no connection to a live SAP installation.

| Module | Tables | Business scope |
| --- | --- | --- |
| MM · Materials Management | MARA, MARC, MARD, EKKO, EKPO | Materials, planning, stock and purchasing |
| SD · Sales and Distribution | VBAK, VBAP, KNA1 | Sales headers, items and customers |
| FI · Financial Accounting | BKPF, BSEG | Accounting documents and line items |

Each row has `table`, `field`, `module`, `entity`, `business_name`, `definition`, `data_type` and `example`. [The loader](../retrieval.py) checks the schema, collapses whitespace, normalizes codes and rejects incomplete rows, invalid identifiers and duplicate table-field pairs.

Each row becomes one LangChain document. The ID, meaning, entity and type stay together without overlap. A short identifier can recur across tables, so the qualified ID is also the vector key and citation. Run `python generate.py` only to rebuild the committed CSV from [the synthetic definitions](../generate.py). This replaces the CSV.

### Embeddings and retrieval

- **BM25** uses local token frequencies to rank words and identifiers. It discards nonpositive scores and requires no embedding service.
- **Dense** uses [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) at a pinned revision. ONNX Runtime runs the model on CPU. Masked mean pooling and L2 normalization produce 384-dimensional vectors. Search uses cosine similarity in Pinecone or the equivalent dot product on the local normalized matrix.
- **Hybrid** takes up to `max(k, 20)` candidates per strategy and sums `1 / (60 + rank)` across lists. It adds 1 for an explicit qualified ID or 0.1 for a matching bare code. These scores express ranking order, not confidence probabilities.

The [mapping layer](../assistant.py) recognizes direct lookups. It can expand beyond the requested top-k to include all matching tables. The independent ranking benchmark calls the underlying search at exactly five results.

### Grounding and failure behavior

With generation enabled, LangChain sends retrieved records and the question to OpenRouter. The prompt requests JSON containing source IDs and optional display keys. Python validates selections and renders the business name, field, table, module, definition, type and citation from the retrieved rows. This keeps model-written text out of factual fields.

Exact technical references and unique business names can recover from a missing or conflicting model selection. A conservative word match can recover a unique definition. Unknown codes and unsupported requests can return the insufficient-information message. Provider failures are reported separately. A valid citation can still be irrelevant, so inspect the source and its table context.

## Limitations and next steps

- **Dictionary coverage.** Ten tables cannot represent every SAP release or custom field. Validate definitions with domain owners and version the source dictionary before operational use.
- **Evaluation scope.** The curated questions informed development. Add independent holdout questions, paraphrases, misspellings and plausible near-misses. Score retrieval, model selection and deterministic recovery separately.
- **Ambiguity.** A matching code may still refer to the wrong business context. Add explicit module and table filters and ask for clarification when the intended level of detail is unclear.
- **Performance and cost.** Measure p95 latency under concurrency. Restore supported cost read-back and verify coverage before calculating a per-query cost.
- **Data governance.** The prototype has no live SAP connector or role-based data permissions. Any real deployment would require access control, redaction, retention rules and review of external data transfers.
