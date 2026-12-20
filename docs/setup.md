# Install and run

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

Edit the ignored file privately using [.env.example](../.env.example) as the key list. Process variables take precedence. Do not paste credentials into chat, source files or recorded terminals.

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

## Langfuse observability

The project owner verified hosted trace ingestion, retrieval, generation, prompt execution, JSON parsing and individual model costs. [Tracing](../tracing.py) creates a root observation and attaches the LangChain model callback under generation. The pipeline records source IDs, scores, elapsed time, usage when available and exception classes. It closes observations before flushing the SDK. The optional integration is designed to preserve lookup if tracing fails.

```powershell
python smoke_trace.py
python smoke_trace.py --online
```

The first check uses BM25 and Langfuse. The second includes Pinecone and OpenRouter. In Langfuse, look for `sap-metadata-smoke` and `sap-metadata-mapper`. Monitor errors, latency, fallback frequency and token coverage. A generated trace ID alone does not prove delivery. [The diagnostics guide](observability.md) explains export and read-back checks.

Only use synthetic, non-sensitive questions. Pinecone receives vectors and metadata. OpenRouter receives questions and retrieved context. Tracing can capture prompts, responses and operational identifiers. Keep exports and credentials private.

<details>
<summary>View a Langfuse smoke trace</summary>

![Langfuse smoke trace showing retrieval, generation, prompt execution, model cost and JSON parsing](screenshots/10-langfuse-trace.png)

</details>
