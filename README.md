# SAP Metadata Mapper

SAP Metadata Mapper helps analysts and developers choose the right SAP field
for a report. Ask “Which field represents safety stock?” and the assistant
returns **`MARC.EISBE`**, its definition, data type and source. Enter a field
code to look up its business meaning.

The table matters. In a sales report, `VBAK.NETWR` is the order total and
`VBAP.NETWR` is one item's value. Summing the order total for every item
can overstate sales. The assistant shows each interpretation alongside its
source so reviewers can check which value belongs in the report.

**Generative AI Academy · Week 2**
[One-page summary](docs/Week-2-Summary.md) ·
[Submission with evidence](docs/Week-2-Submission.md) ·
[Five-minute demo script](docs/demo-script.md)

## Results at a glance

| Check | Result | Scope |
| --- | ---: | --- |
| Live evaluation | **20/20 passed** | Includes 3 ambiguous fields and 4 unknowns |
| Hybrid Hit Rate@5 | **100%** | A relevant result in the top five for all 15 questions |
| Exact citation accuracy | **100%** | All 16 answerable cases matched the expected sources |
| Automated tests | **62 passed** | Separate test suite with controlled service responses |

The project owner measured the hosted results on December 20, 2026 using
Pinecone and OpenRouter. The questions were curated for a synthetic dataset.
[View the saved measurements](docs/hosted-benchmark.json).

## Metadata Assistant

![Metadata Assistant with example questions, retrieval settings and a pipeline overview](docs/screenshots/01-metadata-assistant.png)

| Try a question | What to look for |
| --- | --- |
| What does MARA-MATNR mean? | Material number and its definition |
| Which field represents safety stock? | Plant-level quantity in `MARC.EISBE` |
| What does NETWR mean? | Separate entries for sales orders, sales items and purchase order items |
| What does MARA.ZMISSING mean? | An explicit insufficient-information response |

[Inspect example answers and their sources](docs/screenshots/README.md).

## How it works

```mermaid
flowchart LR
    CSV["Metadata CSV"] --> IDX["Field records"]
    IDX --> R["Hybrid search"]
    Q["Question"] --> R
    R --> S["Select sources"]
    S --> V["Validate IDs"]
    V --> A["Cited answer"]
    V --> F["No match"]
```

Hybrid search combines exact terms with semantic similarity. In the hosted
workflow, the model selects source IDs. Python checks them against retrieved
records and fills each answer card from the dictionary. Unknown codes can
skip the model entirely.

**Stack** · Python, Streamlit, LangChain, BM25, Hugging Face MiniLM,
Pinecone, OpenRouter (GPT-4o mini) and optional Langfuse tracing.

[Explore the full architecture and validation rules](docs/architecture.md).

## Hosted evaluation

On 15 retrieval questions, Hybrid and Dense each found at least one relevant
field every time. Hybrid ranked the first relevant field slightly higher
on average, as measured by mean reciprocal rank (MRR).

| Strategy | Hit Rate@5 | Recall@5 | MRR@5 |
| --- | ---: | ---: | ---: |
| BM25 | 93.33% | 93.33% | 0.8556 |
| Dense | 100% | 96.67% | 0.9222 |
| Hybrid | 100% | 96.67% | **0.9333** |

The separate live evaluation used Hybrid retrieval. Across 20 cases,
mean response time was **1.104 seconds**. The 17 model calls used
**6,609 tokens**. Aggregate cost was unavailable (N/A).

![Hosted evaluation dashboard showing 20 of 20 cases passed, latency, tokens and citation accuracy](docs/screenshots/07-hosted-dashboard.png)

[Review scoring, category results and local benchmarks](docs/evaluation.md) ·
[Inspect Langfuse trace evidence](docs/setup.md#langfuse-observability)

## Quick start

For a local demo with Python 3.12, Git and PowerShell, run these commands
from the parent directory.

```powershell
git clone --branch feature/week2-catalog-assistant https://github.com/madhankk8/sap-catalog-rag.git
Set-Location sap-catalog-rag
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open [localhost:8501](http://localhost:8501) and select **Local** and
**BM25** with **OpenRouter off**. This mode requires no API keys.
The dashboard displays local benchmarks until hosted reports are available.

[Configure Pinecone and OpenRouter](docs/setup.md) ·
[Set up Langfuse](docs/observability.md) ·
[Reproduce the evaluations](docs/evaluation.md#reproduce-the-evaluations)

## Limitations

- The [dictionary](data/metadata.csv) contains 100 synthetic mappings across
  10 tables. The prototype has no live SAP connection or role-based access.
- The small curated suites informed development. Production accuracy requires
  independent testing against validated, release-specific definitions.

## Week 2 submission

| Document | Read on GitHub | Download Word file |
| --- | --- | --- |
| One-page project summary | [Summary](docs/Week-2-Summary.md) | [Summary DOCX](docs/Week-2-Summary.docx) |
| Full submission with seven screenshots | [Submission](docs/Week-2-Submission.md) | [Submission DOCX](docs/Week-2-Submission.docx) |
