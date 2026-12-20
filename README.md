# SAP Catalog Intelligence Assistant

Generative AI Academy · Week 2

Search 100 fictional SAP-style material records, inspect matches and get cited answers about specifications, price, plant, stock and lead time. The catalog is a static teaching dataset. No SAP connection or company records are involved.

## Run a local demo

Use Python 3.12. From the repository root on macOS or Linux, run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`. Open the URL printed by Streamlit. Try **Unit price**, then expand **Inspect sources**. The matching bearing [MAT-100003] costs USD 13.60 per EA.

Hybrid and Dense download the public MiniLM model from Hugging Face on first use. For an offline first search select BM25. Without an OpenRouter key the app supports simple lookups by exact ID or full description and variant. For example, try `Lead time for stainless ball valve DN40`. Each chat turn is a new search. Include the material in each question.

## Enable the hosted workflow

1. Copy `.env.example` to `.env`. Set `PINECONE_API_KEY` and `OPENROUTER_API_KEY` locally. Keep secrets out of git and chat. Use a dedicated index name. Service usage can incur charges.
2. Run `python retrieval.py`. This creates the index if missing (AWS us-east-1, serverless, cosine, 384 dimensions) and upserts 100 records. An existing index must use the same dimensions and metric. The namespace depends on the model revision and catalog content. Repeat after catalog changes. Older namespaces are retained. Allow time for Pinecone indexing.
3. Restart Streamlit. Select Pinecone, Hybrid and **Generate with OpenRouter**. Try `What can absorb humidity inside a package?` and check the cited sources. Ask `Who supplies MAT-100003?` to test missing information. The catalog has no supplier field.
4. Optionally configure both Langfuse keys and your project region's base URL, then set `TRACE_LANGFUSE=true` and restart. This traces the LangChain generation call, including prompts and responses. Use synthetic questions only. Pinecone receives vectors and material metadata. OpenRouter receives the question and retrieved rows. The configured model must support JSON object output.

If the hosted path fails, check index readiness, account quota and credentials. Select Local to bypass Pinecone or turn off generation to bypass OpenRouter. Service errors are displayed separately from insufficient evidence.

## How it works

- **Prepare** · `generate.py` rebuilds [the catalog](data/materials.csv) from 20 families with five variants each. `retrieval.py` normalizes whitespace and codes, checks the schema and numeric fields, and rejects missing values or duplicate IDs. Each row becomes one LangChain Document so prices stay attached to the right material.
- **Search** · BM25 scores matching words and codes. Dense uses [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) through ONNX with masked mean pooling and unit normalization. It compares the question to material vectors locally or in Pinecone. Hybrid combines both rank lists using reciprocal rank fusion with offset 60 and at least 20 candidates per list where available. Numeric questions give the keyword list triple weight. Exact material IDs receive a one-point bonus. Scores are specific to each strategy and are not probabilities.
- **Answer** · `assistant.py` asks OpenRouter via LangChain to generate a structured selection of material IDs and fields. Python checks those against retrieved rows and inserts the actual values and citations. Missing IDs, invalid selections or empty answers trigger the insufficient-information message. The model may still select an irrelevant row or field. Inspect the evidence before relying on a match. The assistant is intended for record lookup, not exhaustive totals.
- **Inspect** · `app.py` keeps chat history in the session. Each answer retains the retrieval method, ranked scores and source records used for that turn.

## Evaluation

Run the tests and compare rankings without LLM calls.

```bash
python -m pytest -q
python evaluate.py --backend Local --k 5 > local-run.json
# After ingestion, with Pinecone credentials
python evaluate.py --backend Pinecone --k 5 > pinecone-run.json
```

Measured on the [15 labeled questions](data/questions.csv) using local MiniLM vectors. [Full report with retrieved IDs](evaluation-local.json).

| Strategy | Queries with a hit @5 | Mean recall @5 | MRR @5 |
| --- | ---: | ---: | ---: |
| BM25 | 11/15 | 73.3% | 0.733 |
| Dense | 12/15 | 80.0% | 0.713 |
| Hybrid | 15/15 | 96.0% | 0.933 |

A hit means at least one labeled material appeared. Recall measures the fraction of labeled materials found per question. MRR averages the reciprocal rank of the first correct match, counting misses as zero. Dense found more questions with matches than BM25 but sometimes ranked the first match lower. Hybrid had the highest recall on this small development set. Ranking rules were adjusted during development, so these figures are not an independent estimate of future performance. They do not measure hosted latency, answer correctness or tracing. Tests use mocks for Pinecone and OpenRouter.
