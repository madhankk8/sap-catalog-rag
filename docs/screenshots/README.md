# Screenshot gallery

The first three screenshots show local examples. Screenshots 04–06 show assistant responses, 07–09 show the hosted evaluation, and 10 shows a separate Langfuse smoke trace.

| File | View | Capture |
| --- | --- | --- |
| [01-metadata-assistant.png](01-metadata-assistant.png) | Local | Landing page, four example questions, search settings and architecture |
| [02-safety-stock.png](02-safety-stock.png) | Local | Safety stock answer with MARC.EISBE, QUAN and citation |
| [03-local-dashboard.png](03-local-dashboard.png) | Local | Local benchmark label and retrieval comparison |
| [04-technical-lookup.png](04-technical-lookup.png) | Assistant | Material number definition, MARA.MATNR citation and retrieved source |
| [05-ambiguous-netwr.png](05-ambiguous-netwr.png) | Assistant | NETWR matches in EKPO, VBAK and VBAP with distinct citations |
| [06-unknown-field.png](06-unknown-field.png) | Assistant | Insufficient information for MARA.ZMISSING with no retrieved sources |
| [07-hosted-dashboard.png](07-hosted-dashboard.png) | Hosted evaluation | Hosted answer results, latency, tokens and unavailable aggregate cost |
| [08-hosted-retrieval.png](08-hosted-retrieval.png) | Hosted evaluation | BM25, Dense and Hybrid hit rate, recall and MRR at five on 15 questions |
| [09-hosted-usage.png](09-hosted-usage.png) | Hosted evaluation | Average latency by stage and token counts across 17 model calls |
| [10-langfuse-trace.png](10-langfuse-trace.png) | Langfuse | Langfuse smoke trace showing retrieval, generation, prompt execution, model cost and JSON parsing |

For future captures, use only synthetic examples. Remove identifiers, account details, browser URLs, keys, raw headers and private prompts before publishing.
