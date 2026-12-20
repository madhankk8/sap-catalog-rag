# SAP Metadata Mapper five minute demo

**Generative AI Academy · Week 2**

Before recording, open Metadata Assistant with Hybrid, Pinecone, five records and OpenRouter enabled. Warm up the model and clear the conversation. Keep the README architecture diagram, the hosted dashboard and a sanitized Langfuse capture ready. Use the [screenshot checklist](screenshots/README.md) for backup shots. Never show a terminal containing secrets, a trace ID or the account menu.

The benchmark narration uses [user-provided measured results](hosted-benchmark.json) from December 20, 2026. The hosted run was not independently reproduced in the cloud workspace. If the original reports are unavailable, show the dated aggregate file and describe it as a saved run. Keep the dashboard’s local figures separate.

## 00:00–00:30 · The problem

**Show** the assistant and its four example questions.

**Say** “Suppose a business analyst asks for the net value of a sales order. A developer finds a field called NETWR. But is it the total for the entire order or the value of one line? That distinction can change a dashboard total. I built SAP Metadata Mapper to help both people agree on a definition and check its source.”

## 00:30–01:05 · From a technical code to a business meaning

**Show** Technical to business. Select the MARA-MATNR example. Point to the definition and source. Expand the retrieved documents without showing trace identifiers.

**Say** “Here I know the technical identifier. MARA is the general material table, and MATNR is the material number. It identifies a product across plants and storage locations. The card gives me the module and data type alongside the definition. I can compare the source citation with the underlying dictionary record. The score tells me how that record ranked within this search.”

## 01:05–01:40 · From a concept to a field

**Show** Clear conversation, then Business to technical. Highlight MARC.EISBE.

**Say** “Now I’ll start with the term a planner would use. Which field represents safety stock? The mapper finds EISBE in MARC, the plant material planning table. The definition describes a buffer against supply or demand fluctuations. QUAN tells us that it represents a quantity. This is a field definition. To know how many units a particular plant holds, I would need a separate authorized data source.”

## 01:40–02:15 · Ambiguity and unknown fields

**Show** the NETWR example. Scroll through all three cards. Clear the chat and choose Unknown field.

**Say** “Here’s the original NETWR question. VBAK gives me the sales order total. VBAP gives me the sales item value. EKPO takes me into purchasing. The assistant preserves all three contexts so I can choose the right one. Now I’ll ask for MARA.ZMISSING. The dictionary has no matching field, so the application reports insufficient information instead of citing a nearby record.”

## 02:15–02:55 · How the pipeline works

**Show** the README Mermaid diagram. Follow the arrows from the CSV through retrieval to validation.

**Say** “I created 100 synthetic mappings across ten tables. Each table and field pair becomes one LangChain document. BM25 matches keywords and codes. MiniLM turns text into 384-dimensional vectors for cosine search in Pinecone. Hybrid search combines both rankings and gives exact identifiers extra weight. OpenRouter selects record IDs. Python validates the selections, can recover direct matches, and displays the actual dictionary values. That last step is important because a missing model selection used to hide a correctly retrieved mapping.”

## 02:55–03:35 · Retrieval comparison

**Show** Evaluation Dashboard, select Hosted, then point to the three retrieval charts.

**Say** “These are my measured results from the December twentieth hosted run. I tested fifteen curated retrieval questions. BM25 found a relevant field in the first five results for fourteen questions. Dense and Hybrid found one for every question. Both reached 96.67 percent recall, which means they still missed some expected fields. Hybrid’s mean reciprocal rank was 0.9333, slightly ahead of Dense at 0.9222. That small difference is specific to this evaluation set.”

## 03:35–04:15 · Answer quality

**Show** the category bars, correctness and exact citations. Open an ambiguous case in Inspect answers.

**Say** “I separately evaluated twenty end-to-end cases. Five started with technical fields, four with business names and four with descriptions. Three tested ambiguous fields, and four tested rejection of unknown requests. All twenty passed with zero execution errors. The sixteen answerable cases had correct metadata and exact citations. I excluded the four rejection cases from citation accuracy because the expected response has no citation. This measures the whole workflow, including deterministic validation.”

## 04:15–04:45 · Timing and observability

**Show** stage timings, tokens and the sanitized trace tree.

**Say** “The application averaged about 1.104 seconds per question. Generation took most of that time. All seventeen model calls reported usage, totaling 6,609 tokens. In Langfuse I verified retrieval, generation, prompt execution and JSON parsing. I could see individual model costs. The aggregate cost API returned HTTP 410, so the total is marked unavailable.”

## 04:45–05:00 · Close

**Show** the synthetic corpus label and repository title.

**Say** “The result is a working two-way dictionary with traceable answers. These small curated tests cannot establish production accuracy. Next I would validate release-specific definitions with SAP owners and test unseen questions from analysts.”
