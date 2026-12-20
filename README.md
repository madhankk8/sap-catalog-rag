# SAP Metadata Mapper

**Generative AI Academy · Week 2 · Retrieval-augmented generation**

An analyst asks for “safety stock.” A developer needs the precise field to use in a report. SAP Metadata Mapper connects the two with **[MARC.EISBE]**, its definition, data type and source record. It also translates a technical identifier back into business language.

[Full submission · DOCX](docs/Week-2-Submission.docx) · [Markdown with evidence appendix](docs/Week-2-Submission.md)

[Project summary · DOCX](docs/Week-2-Summary.docx) · [Markdown](docs/Week-2-Summary.md) · [Five-minute demo](docs/demo-script.md) · [Hosted benchmark](docs/hosted-benchmark.json) · [Screenshot gallery](docs/screenshots/README.md)

![Local Metadata Assistant showing the four example questions and the retrieval settings](docs/screenshots/01-metadata-assistant.png)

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

![Local example of the cited safety stock mapping](docs/screenshots/02-safety-stock.png)

<details>
<summary>View technical lookup, ambiguous field and unknown field examples</summary>

![Material number definition, MARA.MATNR citation and retrieved source](docs/screenshots/04-technical-lookup.png)

![NETWR matches in EKPO, VBAK and VBAP with distinct citations](docs/screenshots/05-ambiguous-netwr.png)

![Insufficient information for MARA.ZMISSING with no retrieved sources](docs/screenshots/06-unknown-field.png)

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

The diagram shows alternative retrieval paths. The selected mode determines which paths run. [The query pipeline](pipeline.py) coordinates search, answering, timing and tracing. The dashboard reads saved reports without making model calls.

### Dataset and record-level chunking

The [CSV](data/metadata.csv) contains **100 synthetic mappings across 10 tables**, ten per table. The teaching definitions and example values are illustrative. The application has no connection to a live SAP installation.

| Module | Tables | Business scope |
| --- | --- | --- |
| MM · Materials Management | MARA, MARC, MARD, EKKO, EKPO | Materials, planning, stock and purchasing |
| SD · Sales and Distribution | VBAK, VBAP, KNA1 | Sales headers, items and customers |
| FI · Financial Accounting | BKPF, BSEG | Accounting documents and line items |

Each row has `table`, `field`, `module`, `entity`, `business_name`, `definition`, `data_type` and `example`. [The loader](retrieval.py) checks the schema, collapses whitespace, normalizes codes and rejects incomplete rows, invalid identifiers and duplicate table-field pairs.

Each row becomes one LangChain document. The ID, meaning, entity and type stay together without overlap. A short identifier can recur across tables, so the qualified ID is also the vector key and citation. Run `python generate.py` only to rebuild the committed CSV from [the synthetic definitions](generate.py). This replaces the CSV.

### Embeddings and retrieval

- **BM25** uses local token frequencies to rank words and identifiers. It discards nonpositive scores and requires no embedding service.
- **Dense** uses [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) at a pinned revision. ONNX Runtime runs the model on CPU. Masked mean pooling and L2 normalization produce 384-dimensional vectors. Search uses cosine similarity in Pinecone or the equivalent dot product on the local normalized matrix.
- **Hybrid** takes up to `max(k, 20)` candidates per strategy and sums `1 / (60 + rank)` across lists. It adds 1 for an explicit qualified ID or 0.1 for a matching bare code. These scores express ranking order, not confidence probabilities.

The [mapping layer](assistant.py) recognizes direct lookups. It can expand beyond the requested top-k to include all matching tables. The independent ranking benchmark calls the underlying search at exactly five results.

### Grounding and failure behavior

With generation enabled, LangChain sends retrieved records and the question to OpenRouter. The prompt requests JSON containing source IDs and optional display keys. Python validates selections and renders the business name, field, table, module, definition, type and citation from the retrieved rows. This keeps model-written text out of factual fields.

Exact technical references and unique business names can recover from a missing or conflicting model selection. A conservative word match can recover a unique definition. Unknown codes and unsupported requests can return the insufficient-information message. Provider failures are reported separately. A valid citation can still be irrelevant, so inspect the source and its table context.

## Hosted evaluation

**User-provided measured results · December 20, 2026.** The project owner extracted the figures from the locally generated `evaluation-live-summary.json` and cross-checked them against the hosted Streamlit dashboard. The hosted run was not independently reproduced in the cloud workspace. The [sanitized aggregate report](docs/hosted-benchmark.json) preserves the supplied figures without credentials, trace IDs or raw responses.

The run used Pinecone, Hybrid answering, top-k 5 and `openai/gpt-4o-mini` through OpenRouter. Both suites are small and curated. They measure this application on a synthetic dictionary and cannot establish production-scale accuracy.

### Retrieval quality

[15 ranking questions](data/questions.csv) cover identifiers, descriptions and multi-field requests. BM25 runs locally in every configuration. Dense and Hybrid used Pinecone for the hosted vector search.

| Strategy | Hit Rate@5 | Recall@5 | MRR@5 |
| --- | ---: | ---: | ---: |
| BM25 | 93.33% | 93.33% | 0.8556 |
| Dense | 100% | 96.67% | 0.9222 |
| Hybrid | 100% | 96.67% | **0.9333** |

Hit rate counts questions with at least one correct result. Recall averages the fraction of expected fields retrieved per question. MRR averages the reciprocal rank of the first correct result and scores misses as zero. Hybrid ranked the first correct result slightly higher on average than Dense. Both methods missed some relevant fields on multi-field searches despite finding at least one answer for every question.

### End-to-end answers

The [20 answer cases](data/mapping_questions.csv) scored the final application output, including deterministic recovery. The evaluator checks expected source IDs and displayed metadata for answerable cases and the explicit fallback for unknowns.

| Category | Passed |
| --- | ---: |
| Technical to business | 5/5 |
| Business to technical | 4/4 |
| Description-based search | 4/4 |
| Ambiguous fields | 3/3 |
| Unknown field rejection | 4/4 |
| **Overall** | **20/20 (100%)** |

**Answerable correctness was 16/16 (100%) and exact citation accuracy was 16/16 (100%).** The four rejection cases do not enter the citation denominator. There were zero execution errors. These results describe the combined retrieval, model and validation workflow. The tests do not isolate the language model’s accuracy.

### Latency and usage

| Stage | Mean | Median |
| --- | ---: | ---: |
| Retrieval | 202.1935 ms | 80.08 ms |
| Generation and validation | 900.7095 ms | 944.875 ms |
| End to end | 1,104.2775 ms | 1,072.175 ms |

Mean end-to-end latency was about **1.104 seconds**. The pipeline measures the enclosing query before its final trace flush. Generation accounted for the largest share of mean time. The retrieval mean exceeded its median, so a larger run should also report tail latency.

There were **17 model calls** across 20 questions. Early rejections can skip generation. Usage covered 17/17 calls with 6,375 input tokens and 234 output tokens, totaling **6,609 tokens**.

**Aggregate LLM cost is N/A.** Langfuse displayed individual model costs, but the cost read-back API returned HTTP 410. Coverage was 0/17 calls. No aggregate price was inferred.

<details>
<summary>View the hosted evaluation dashboard, retrieval comparison and usage</summary>

![Hosted answer results, latency, tokens and unavailable aggregate cost](docs/screenshots/07-hosted-dashboard.png)

![BM25, Dense and Hybrid hit rate, recall and MRR at five on 15 questions](docs/screenshots/08-hosted-retrieval.png)

![Average latency by stage and token counts across 17 model calls](docs/screenshots/09-hosted-usage.png)

</details>

### Local checks and evidence

The [local ranking report](evaluation-local.json) and [local answer report](evaluation-mapping.json) use local vectors and local answer selection. They are separate from the hosted run. The final automated suite passed **62 tests**. External-service tests use controlled responses. The local ranking rerun matched the committed report and the local answer suite passed 20/20.

## Install and run

Use **Python 3.12**, Git and PowerShell. The examples use the current Python installation. For a fresh checkout, run the following commands in the parent folder.

```powershell
git clone --branch feature/week2-catalog-assistant https://github.com/madhankk8/sap-catalog-rag.git
Set-Location sap-catalog-rag
python --version
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py
```

Open [localhost:8501](http://localhost:8501). If you already have the branch, run `git pull --ff-only origin feature/week2-catalog-assistant` from that branch instead of cloning. Stop Streamlit with Ctrl+C before changing configuration.

**Local demo.** Choose Local and turn off OpenRouter. BM25 works without downloading the embedding model. Dense and Hybrid download the public model on first use. Try the four example buttons, using Clear conversation between examples. The sidebar switches between Metadata Assistant and Evaluation Dashboard.

**Hosted demo.** Prepare or reuse a Pinecone index named `sap-catalog-week2` with 384 dimensions and cosine similarity. From the repository root, create a configuration file only if missing.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Edit the ignored file privately using [.env.example](.env.example) as the key list. Process variables take precedence. Do not paste credentials into chat, source files or recorded terminals.

| Configuration | Purpose |
| --- | --- |
| `PINECONE_API_KEY`, `PINECONE_INDEX` | Access the existing index |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | Use a model with JSON object support. The measured run used `openai/gpt-4o-mini`. |
| `TRACE_LANGFUSE`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | Optional tracing. Set the flag to `true` and use the project’s regional origin. |

```powershell
python -c "from retrieval import Catalog; c=Catalog(); print(len(c.docs), c.namespace)"
# Run once for a new or changed dataset. Skip if this namespace is populated.
python retrieval.py
python -m streamlit run app.py
```

The current namespace is `sap-metadata-v1-849ffc95369ddfaf`. The embedding revision and document text determine its suffix. Ingestion upserts the 100 qualified IDs and verifies them by fetching within that namespace. Existing namespaces remain intact. Select **Hybrid**, **Pinecone**, **5 records** and **Generate with OpenRouter**. Service calls may incur charges.

## Reproduce the evaluations

For local checks use `python evaluate.py --backend Local --k 5` and `python evaluate_mapping.py`. To reproduce the hosted procedure, run these commands from the configured repository root. Enable the tracing line only when Langfuse is configured. The answer script returns a nonzero status on failed cases even when it has saved a useful report.

```powershell
$env:TRACE_LANGFUSE = "true"
$ranking = python evaluate.py --backend Pinecone --k 5
if ($LASTEXITCODE -ne 0) { throw "Retrieval evaluation failed" }
$ranking | Set-Content -Encoding UTF8 -Path evaluation-pinecone.json

$previous = (Get-Item evaluation-live.json -ErrorAction SilentlyContinue).LastWriteTimeUtc
python evaluate_mapping.py --backend Pinecone --online --save
if (!(Test-Path evaluation-live.json) -or (Get-Item evaluation-live.json).LastWriteTimeUtc -eq $previous) {
    throw "No new live report was saved"
}

python summarize_sap.py
if ($LASTEXITCODE -ne 0) { throw "Summary failed" }
```

| Script | Local output | What it measures |
| --- | --- | --- |
| [evaluate.py](evaluate.py) | `evaluation-pinecone.json` | Ranked IDs and strategy metrics |
| [evaluate_mapping.py](evaluate_mapping.py) | `evaluation-live.json` | Per-case answers, citations, errors, timings and reported tokens |
| [summarize_sap.py](summarize_sap.py) | `evaluation-live-summary.json` | Aggregate scores, coverage and available costs |

All three runtime files stay Git-ignored. **Evaluation Dashboard** reads saved reports without resubmitting questions. Choose the hosted source and click **Refresh reports** after a run. With only the committed files, the dashboard displays the [local benchmark](docs/screenshots/03-local-dashboard.png). The sanitized JSON documents the historical hosted results separately. It cannot replace raw inputs for scoring or the dashboard.

## Langfuse observability

The project owner verified hosted trace ingestion, retrieval, generation, prompt execution, JSON parsing and individual model costs. [Tracing](tracing.py) creates a root observation and attaches the LangChain model callback under generation. The pipeline records source IDs, scores, elapsed time, usage when available and exception classes. It closes observations before flushing the SDK. The optional integration is designed to preserve lookup if tracing fails.

```powershell
python smoke_trace.py
python smoke_trace.py --online
```

The first check uses BM25 and Langfuse. The second includes Pinecone and OpenRouter. In Langfuse, look for `sap-metadata-smoke` and `sap-metadata-mapper`. Monitor errors, latency, fallback frequency and token coverage. A generated trace ID alone does not prove delivery. [The diagnostics guide](docs/observability.md) explains export and read-back checks.

Only use synthetic, non-sensitive questions. Pinecone receives vectors and metadata. OpenRouter receives questions and retrieved context. Tracing can capture prompts, responses and operational identifiers. Keep exports and credentials private.

<details>
<summary>View a Langfuse smoke trace</summary>

![Langfuse smoke trace showing retrieval, generation, prompt execution, model cost and JSON parsing](docs/screenshots/10-langfuse-trace.png)

</details>

## Limitations and next steps

- **Dictionary coverage.** Ten tables cannot represent every SAP release or custom field. Validate definitions with domain owners and version the source dictionary before operational use.
- **Evaluation scope.** The curated questions informed development. Add independent holdout questions, paraphrases, misspellings and plausible near-misses. Score retrieval, model selection and deterministic recovery separately.
- **Ambiguity.** A matching code may still refer to the wrong business context. Add explicit module and table filters and ask for clarification when the intended level of detail is unclear.
- **Performance and cost.** Measure p95 latency under concurrency. Restore supported cost read-back and verify coverage before calculating a per-query cost.
- **Data governance.** The prototype has no live SAP connector or role-based data permissions. Any real deployment would require access control, redaction, retention rules and review of external data transfers.
