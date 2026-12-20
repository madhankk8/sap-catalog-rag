# SAP Metadata Mapper

Generative AI Academy · Week 2

Translate technical SAP identifiers into business definitions or search in reverse. For example, **MARA-MATNR** identifies a material, **safety stock** maps to **MARC.EISBE**, and **NETWR** has different meanings at sales header, sales item and purchasing item level.

The [synthetic dictionary](data/metadata.csv) has 100 mappings across ten tables in MM, SD and FI. Each mapping includes a business name, definition, module, entity, illustrative type and fictional example. This teaching dataset is independent of live SAP systems. Check your own SAP release and configuration before using it for production work.

## Update and run on Windows

Stop the existing Streamlit process with Ctrl+C. Open PowerShell in the existing repository root. These commands assume an existing Python environment in `.venv` or Python 3.12 available via the Windows launcher. They leave your existing `.env` intact. Each guard stops execution after a failed step.

```powershell
$branch = "feature/week2-catalog-assistant"
git fetch origin
if ($LASTEXITCODE) { throw "Fetch failed" }
git switch $branch
if ($LASTEXITCODE) { throw "Branch switch failed" }
git pull --ff-only origin $branch
if ($LASTEXITCODE) { throw "Pull failed" }
$python = ".\.venv\Scripts\python.exe"
if (!(Test-Path $python)) { py -3.12 -m venv .venv }
if (!(Test-Path $python)) { throw "Python environment missing" }
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE) { throw "Dependency install failed" }
& $python retrieval.py
if ($LASTEXITCODE) { throw "Metadata ingestion failed" }
& $python -m streamlit run app.py
```

Expect 100 upserts in `sap-metadata-v1-849ffc95369ddfaf`. Select **Pinecone**, **Hybrid** and **Generate with OpenRouter**. Try **Compare NETWR** and expand the sources. A question about live stock levels should receive an insufficient-information response.

The app reads the repository's ignored `.env` without overriding existing process variables. Keep your current Pinecone and OpenRouter credentials. The default OpenRouter model is `openai/gpt-4o-mini`. An override must support JSON object responses. Existing Langfuse settings continue to work via `TRACE_LANGFUSE=true`, both Langfuse keys and the configured base URL. See [.env.example](.env.example) for variable names. Never commit credentials. Pinecone receives vectors and metadata. OpenRouter receives questions and retrieved mappings. Optional Langfuse tracing records the full query flow including generation prompts and responses. Service charges may apply.

## How the mapping works

1. **Prepare** · `generate.py` reproduces the committed CSV. The loader normalizes spacing and codes, rejects duplicate or incomplete mappings and makes one LangChain Document per TABLE.FIELD.
2. **Store** · `retrieval.py` uses the same pinned Hugging Face all-MiniLM-L6-v2 ONNX model, masked mean pooling and normalized 384-dimensional vectors. It requires the existing cosine index `sap-catalog-week2`. It has no index creation or deletion path. Ingestion upserts by qualified field name and verifies all IDs via a namespace-scoped fetch. Repeating the command refreshes the same mappings. The namespace includes a fingerprint of the model revision and mapping text. Dataset changes produce a new namespace and preserve older data.
3. **Retrieve** · BM25 matches words and codes in the metadata CSV. Dense compares meanings via Pinecone or a local matrix. Hybrid combines both lists using reciprocal rank fusion with offset 60, boosting exact field codes and qualified identifiers. Every Pinecone query explicitly uses the new namespace. An incomplete namespace raises an error without searching other namespaces.
4. **Answer** · LangChain asks OpenRouter for qualified IDs and optional display fields. For direct business-name lookups, a unique exact match in the retrieved records takes precedence over an empty, malformed or conflicting model selection. Extra qualifiers must match too. Retrieval scores rank candidates and are never treated as confidence thresholds. The renderer validates IDs and field names, then uses dictionary values for the definitions and citations. Inspect sources to check relevance. Each turn is independent. For a key-free demo choose Local and turn generation off. Local lookup accepts field codes and business names. MiniLM downloads on first use. BM25 works offline without a model.

## Retrieval comparison

From a second PowerShell window in the repository root, run the tests and hosted evaluation after ingestion. The hosted command uses Pinecone for Dense and Hybrid and local BM25. It does not call OpenRouter.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe evaluate.py --backend Pinecone --k 5 | Out-File -Encoding utf8 evaluation-pinecone.json
```

For local comparison run `python evaluate.py --backend Local --k 5`. The [measured report](evaluation-local.json) contains ranked IDs for all [15 questions](data/questions.csv).

| Local strategy | Questions with a hit @5 | Mean recall @5 | MRR @5 |
| --- | ---: | ---: | ---: |
| BM25 | 14/15 | 93.3% | 0.856 |
| Dense | 15/15 | 96.7% | 0.922 |
| Hybrid | 15/15 | 96.7% | 0.933 |

A hit requires at least one expected field. Recall measures the fraction of expected fields retrieved per question. MRR averages the reciprocal rank of the first correct match with zero for misses. Hybrid put the first correct result slightly higher on average. On the purchasing header and item question both Dense and Hybrid found only one of the two expected fields. This small local benchmark measures retrieval, not generated answer accuracy or hosted performance. Service tests use mocks.

## Bidirectional answer checks

Ask **What does MARA-MATNR mean?** to translate a technical identifier. Try **Which SAP field represents safety stock?** or **Which field identifies the planner responsible for material replenishment?** to search by business name or description. Every mapping includes its technical field, business name, table, module, definition, data type and a source such as [MARC.DISPO].

A bare code such as NETWR returns separate definitions for each matching table. Direct lookups can expand beyond the top-k setting to avoid hiding another table. Use VBAK.NETWR to narrow the lookup. Unknown codes and unsupported combinations such as MARA.EISBE return the insufficient-information message.

The [20 answer cases](data/mapping_questions.csv) check the final citations and displayed values for technical queries, business names, descriptions, ambiguous codes and unknowns. Run the local check with `python evaluate_mapping.py`. The [saved results](evaluation-mapping.json) use local Hybrid search with generation off. The local description matcher requires a unique match on informative words. OpenRouter handles broader paraphrases. To evaluate hosted generation run `python evaluate_mapping.py --backend Pinecone --online` after configuring the services. This makes billable requests. A nonzero exit status indicates a failed case or execution error.

## Verify Langfuse delivery

The mapper uses Langfuse Python SDK 3.15.x and the v3 LangChain callback API. Stop Streamlit with Ctrl+C and run these commands in the repository root after pulling changes. Leave your existing ignored `.env` in place.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe smoke_trace.py
.\.venv\Scripts\python.exe smoke_trace.py --online
```

The first check requires only Langfuse and uses local BM25 with a synthetic question. The second sends the same question through Pinecone, MiniLM and OpenRouter and may incur charges. Both authenticate, finish the root trace, flush the SDK queue and poll Langfuse for the trace ID. The online check also requires a model generation observation. A visible ID in Streamlit alone does not confirm receipt.

In the project associated with your API keys, open Traces and look for `sap-metadata-smoke` or `sap-metadata-mapper`. Clear time and environment filters if necessary. If authentication works but read-back fails, verify the region-specific base URL, project read access and outbound HTTPS access to `/api/public/otel/v1/traces`. Check whether `LANGFUSE_TRACING_ENABLED=false` disables the SDK or a sample rate below 1 omits some requests. Existing process variables take precedence over the file. Restart Streamlit after environment changes.

With `TRACE_LANGFUSE=true`, each question creates a root trace with retrieval and generation observations. LangChain attaches model calls beneath generation and records provider-reported usage. Early fallbacks can legitimately have no model call. Timings cover processing before the final flush. Trace data includes synthetic questions, source IDs, scores, retrieved prompt content, model responses and final answers. Use only non-sensitive inputs. Exceptions are reported by class. Telemetry setup or export failures should leave the mapper usable.

## Run the live answer evaluation and dashboard

```powershell
.\.venv\Scripts\python.exe evaluate_mapping.py --backend Pinecone --online --save
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open **Evaluation Dashboard** in the sidebar. The first command runs the same pipeline as the chat for 20 questions and saves the latest hosted result in the ignored file `evaluation-live.json`. It can make billable calls. A failed case or service error produces a nonzero exit status and remains visible in the report. The page reads saved reports without making provider calls. Rerun the command and refresh to update it.

The dashboard separates local and hosted runs. It shows exact citation and metadata checks on the final rendered answers, execution errors, mean latency and reported token counts. The retrieval charts use the selected source. Hosted mode reads the Pinecone report, and local mode reads the separate MiniLM benchmark. Token usage is unavailable when no counts are returned. The final-answer checks include deterministic recovery, so they measure the application as a whole.

### Diagnose a missing trace safely

Run `python smoke_trace.py` to isolate Langfuse from Pinecone and OpenRouter. Use `python smoke_trace.py --online` to include all providers. To check an earlier online trace without generating another one, run the following in PowerShell.

```powershell
$traceId = Read-Host "Existing 32-character trace ID"
.\.venv\Scripts\python.exe smoke_trace.py --online --trace-id $traceId
```

The smoke command prints setting sources, recognized region, SDK versions, recording state, OTLP status and separate read-back statuses. It omits credentials, headers, response bodies and custom URLs. Keep raw SDK debug logs and your .env private.

- **Settings** · The repository .env accepts UTF-8 with or without BOM and BOM-marked UTF-16. Process variables take precedence, including empty ones. LANGFUSE_BASE_URL takes priority over LANGFUSE_HOST. Use the project region origin, such as https://cloud.langfuse.com for EU or https://us.cloud.langfuse.com for US. The SDK appends the REST and OTLP paths. Custom OTLP export paths must be relative.
- **Authentication** · The SDK checks the projects endpoint. The ingestion and trace read endpoints can return different statuses.
- **Recording** · A trace ID can exist for an unsampled span. Check the recorded flag, SDK tracing switch, sample rate and OpenTelemetry sampler.
- **Export** · The smoke process observes the SDK's HTTP POST during the query and flush. A 2xx indicates HTTP acceptance. A returned flush alone cannot prove receipt. No observed POST warrants checking the recording flag, exporter transport and endpoint.
- **Read-back** · The check allows time for indexing and tries the v2 observations endpoint when necessary. A 404 may be transient. For 401 or 403 verify project access, region and gateway policy. For 429 wait for quota to recover and use the existing ID. Authentication, permission and rate-limit failures stop polling. The v2 check requires matching trace IDs and the expected observations.

## Consolidated hosted evaluation

Run from the repository root in PowerShell with your installed Python. The live evaluation may incur service charges. The commands save the retrieval output only after successful execution and check for a fresh live report, since the answer evaluator also returns a nonzero exit code when individual cases fail.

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

The summary reads the three strategies from `evaluation-pinecone.json` and the 20 final answers from `evaluation-live.json`. It verifies the namespace, model revision, settings and question sets. `evaluation-live-summary.json` includes pass rates by direction, exact citation matches on answerable cases, timing, token counts and Langfuse-reported costs. Cost and token sums cover only available measurements. Compare coverage counts with model calls before quoting totals. Rerun `python summarize_sap.py` to refresh costs after trace indexing without generating new answers.

These three files stay local. The Evaluation Dashboard defaults to hosted results when available. It reads UTF-8 files with or without a PowerShell byte order mark. Missing or incomplete cost coverage, zero amounts and stale summaries display as N/A. Select Local to view the separate benchmark. Use Refresh reports after replacing a file.
