# Evaluation methods and results

## Hosted evaluation

**User-provided measured results · December 20, 2026.** The project owner extracted the figures from the locally generated `evaluation-live-summary.json` and cross-checked them against the hosted Streamlit dashboard. The hosted run was not independently reproduced in the cloud workspace. The [sanitized aggregate report](hosted-benchmark.json) preserves the supplied figures without credentials, trace IDs or raw responses.

The run used Pinecone, Hybrid answering, top-k 5 and `openai/gpt-4o-mini` through OpenRouter. Both suites are small and curated. They measure this application on a synthetic dictionary and cannot establish production-scale accuracy.

### Retrieval quality

[15 ranking questions](../data/questions.csv) cover identifiers, descriptions and multi-field requests. BM25 runs locally in every configuration. Dense and Hybrid used Pinecone for the hosted vector search.

| Strategy | Hit Rate@5 | Recall@5 | MRR@5 |
| --- | ---: | ---: | ---: |
| BM25 | 93.33% | 93.33% | 0.8556 |
| Dense | 100% | 96.67% | 0.9222 |
| Hybrid | 100% | 96.67% | **0.9333** |

Hit rate counts questions with at least one correct result. Recall averages the fraction of expected fields retrieved per question. MRR averages the reciprocal rank of the first correct result and scores misses as zero. Hybrid ranked the first correct result slightly higher on average than Dense. Both methods missed some relevant fields on multi-field searches despite finding at least one answer for every question.

### End-to-end answers

The [20 answer cases](../data/mapping_questions.csv) scored the final application output, including deterministic recovery. The evaluator checks expected source IDs and displayed metadata for answerable cases and the explicit fallback for unknowns.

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

![Hosted answer results, latency, tokens and unavailable aggregate cost](screenshots/07-hosted-dashboard.png)

![BM25, Dense and Hybrid hit rate, recall and MRR at five on 15 questions](screenshots/08-hosted-retrieval.png)

![Average latency by stage and token counts across 17 model calls](screenshots/09-hosted-usage.png)

</details>

### Local checks and evidence

The [local ranking report](../evaluation-local.json) and [local answer report](../evaluation-mapping.json) use local vectors and local answer selection. They are separate from the hosted run. The final automated suite passed **62 tests**. External-service tests use controlled responses. The local ranking rerun matched the committed report and the local answer suite passed 20/20.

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
| [evaluate.py](../evaluate.py) | `evaluation-pinecone.json` | Ranked IDs and strategy metrics |
| [evaluate_mapping.py](../evaluate_mapping.py) | `evaluation-live.json` | Per-case answers, citations, errors, timings and reported tokens |
| [summarize_sap.py](../summarize_sap.py) | `evaluation-live-summary.json` | Aggregate scores, coverage and available costs |

All three runtime files stay Git-ignored. **Evaluation Dashboard** reads saved reports without resubmitting questions. Choose the hosted source and click **Refresh reports** after a run. With only the committed files, the dashboard displays the [local benchmark](screenshots/03-local-dashboard.png). The sanitized JSON documents the historical hosted results separately. It cannot replace raw inputs for scoring or the dashboard.
