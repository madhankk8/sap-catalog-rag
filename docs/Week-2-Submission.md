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

---

## Evidence appendix

### Field lookup and ambiguity

**Figure 1 · Material number**

MARA.MATNR identifies a product across plants and storage locations. The source panel shows the record behind the answer.

![Material number](screenshots/04-technical-lookup.png)

**Figure 2 · Three meanings of NETWR**

The table distinguishes a purchase order item (EKPO), a sales order total (VBAK) and a sales order item (VBAP).

![Three meanings of NETWR](screenshots/05-ambiguous-netwr.png)

### Unknown fields and hosted results

**Figure 3 · Unknown field**

The assistant finds no record for MARA.ZMISSING and declines to supply a definition. The lookup ends without a model call.

![Unknown field](screenshots/06-unknown-field.png)

**Figure 4 · Hosted evaluation**

All 20 curated cases passed. The dashboard reports 100% correctness and exact citation accuracy for the 16 answerable cases. Aggregate cost is unavailable.

![Hosted evaluation](screenshots/07-hosted-dashboard.png)

### Retrieval quality and resource use

**Figure 5 · Retrieval at five**

Dense and hybrid search both returned a relevant record in the top five for all 15 questions. Hybrid search had the highest mean reciprocal rank.

![Retrieval at five](screenshots/08-hosted-retrieval.png)

**Figure 6 · Latency and tokens**

Generation took 900.7 ms on average, accounting for most of the 1.104 s mean response time. All 17 model calls reported token counts.

![Latency and tokens](screenshots/09-hosted-usage.png)

### Langfuse trace

**Figure 7 · Individual model call**

This separate smoke test shows retrieval, prompt preparation, model execution and JSON parsing. The displayed cost applies only to this model call.

![Individual model call](screenshots/10-langfuse-trace.png)
