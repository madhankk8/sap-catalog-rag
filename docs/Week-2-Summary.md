GENERATIVE AI ACADEMY     /     WEEK 2 PROJECT SUMMARY

# SAP Metadata Mapper

I built a two-way SAP field dictionary for analysts and developers. An analyst can ask for “safety stock” and get MARC.EISBE with its definition. A developer can enter NETWR and compare three table-specific meanings before choosing a field for a report.

## Why the table matters

VBAK.NETWR is a sales order total. VBAP.NETWR is a single line value. Summing the header value after joining it to several lines can overstate sales. The assistant shows the table, business meaning and citation together so a reviewer can check the level of detail.

## How the application works

The synthetic corpus contains 100 mappings across 10 tables in materials management, sales and financial accounting. Each LangChain document holds one table and field pair. Hybrid search combines BM25 keyword matches with MiniLM embeddings in Pinecone.

OpenRouter runs GPT-4o mini to select source IDs. Python validates the selections and renders values from the retrieved records. Exact matches can recover a missed selection. Unknown codes trigger an insufficient-information response.

## Hosted evaluation

User-provided measurements from December 20, 2026, cross-checked against the hosted dashboard. The cloud workspace did not independently reproduce this run.

| Curated test | Measured outcome |
| --- | --- |
| 15 retrieval questions | Hybrid hit rate 100%, recall 96.67% and MRR 0.9333 at five. |
| 20 answer cases | 20 passed, including 3 ambiguous and 4 unknown cases. |
| 16 answerable cases | 16 correct answers and 16 exact citation matches. |
| Performance | 1.104 s mean latency, 6,609 tokens over 17 calls, no errors. |

## Monitoring and limits

Langfuse showed retrieval, model execution and individual costs. Aggregate LLM cost is N/A because the cost API returned HTTP 410 with coverage of 0/17 calls. The small curated suite cannot establish production accuracy. My next step is a larger, independently labeled test set with release-specific definitions and harder ambiguities.

[GitHub · madhankk8/sap-catalog-rag · feature/week2-catalog-assistant](https://github.com/madhankk8/sap-catalog-rag/tree/feature/week2-catalog-assistant)
