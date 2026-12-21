# SAP Metadata Mapper

Look up an SAP field by business name or enter a field code to see its definition and source. The demo uses 100 synthetic mappings.

## Run locally

With Git and Python 3.12 installed, open PowerShell and run the following commands.

```powershell
git clone --branch feature/week2-catalog-assistant https://github.com/madhankk8/sap-catalog-rag.git
Set-Location sap-catalog-rag
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open [localhost:8501](http://localhost:8501). For a demo without API keys, select **BM25** and turn off **Generate with OpenRouter**. Try “What does MARA-MATNR mean?”

For subsequent runs, use `python -m streamlit run app.py` from the repository folder.

## Architecture

```mermaid
flowchart LR
    Q["Streamlit question"] --> R["Retrieve matches"]
    D["SAP metadata CSV"] --> R
    R --> S["Local lookup or OpenRouter"]
    S --> V["Validate sources"]
    V --> A["Cited answer or fallback"]
```

[Hosted setup](docs/setup.md) · [Architecture details](docs/architecture.md) · [Evaluation](docs/evaluation.md) · [Week 2 submission](docs/Week-2-Submission.md)
