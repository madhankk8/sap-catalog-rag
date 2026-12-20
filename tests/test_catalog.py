import csv
import json
from unittest.mock import Mock

import httpx
import pytest
from streamlit.testing.v1 import AppTest

import assistant
import retrieval
from evaluate import metrics
from generate import PATH, generate
from retrieval import Catalog, documents, fuse


def test_dataset(tmp_path):
    path = tmp_path / "catalog.csv"
    generate(path)
    assert path.read_text() == PATH.read_text()
    docs = documents(path)
    assert len(docs) == 100
    assert all(mid == doc.id and mid in doc.page_content for mid, doc in docs.items())


def test_clean_and_validate(tmp_path):
    header, row = PATH.read_text().splitlines()[:2]
    path = tmp_path / "test.csv"
    path.write_text(
        header
        + "\n"
        + row.replace("MARA", "mara").replace("Material number", "Material   number")
    )
    assert documents(path)["MARA.MATNR"].metadata["business_name"] == "Material number"
    for invalid in [
        row + "\n" + row,
        row.replace("MATNR", "BAD!"),
        row.replace("CHAR", ""),
    ]:
        path.write_text(header + "\n" + invalid)
        with pytest.raises(ValueError):
            documents(path)


def test_bm25():
    c = Catalog()
    assert c.search("mara-matnr", "BM25")[0][0] == "MARA.MATNR"
    assert c.search("unobtainium", "BM25") == []


def test_hybrid(monkeypatch):
    c = Catalog()
    monkeypatch.setattr(c, "dense", lambda q, k: [("BKPF.BUDAT", 0.8)])
    assert c.search("Explain EKPO.MENGE", "Hybrid", 1)[0][0] == "EKPO.MENGE"
    assert fuse([("a", 99), ("b", 2)], [("b", 0.1)])[0][0] == "b"


def test_pinecone_contract(monkeypatch):
    index = Mock()
    index.upsert.return_value.upserted_count = 100
    index.fetch.return_value.vectors = documents()
    index.query.return_value.matches = [Mock(id="MARA.MTART", score=0.7)]
    model = Mock()
    model.embed_documents.return_value = [[0.0] * 384] * 100
    model.embed_query.return_value = [0.0] * 384
    monkeypatch.setattr(retrieval, "encoder", lambda: model)
    monkeypatch.setattr(retrieval, "pinecone_index", lambda **kw: index)
    c = Catalog("Pinecone")
    assert c.namespace.startswith("sap-metadata-v1-")
    assert c.ingest() == 100
    assert index.fetch.call_args.kwargs["namespace"] == c.namespace
    assert index.upsert.call_args.kwargs["namespace"] == c.namespace
    assert len(index.upsert.call_args.kwargs["vectors"]) == 100
    assert c.search("material type", "Dense", 1) == [("MARA.MTART", 0.7)]
    index.query.return_value.matches = [Mock(id=mid, score=0.7) for mid in c.ids[:20]]
    c.search("material type", "Hybrid", 1)
    assert all(
        call.kwargs["namespace"] == c.namespace for call in index.query.call_args_list
    )
    index.delete.assert_not_called()
    assert (
        index.query.call_args.kwargs["namespace"]
        == index.upsert.call_args.kwargs["namespace"]
    )


def test_local():
    docs = [documents()["MARA.MATNR"]]
    assert "Material number" in assistant.answer("Meaning of MARA.MATNR", docs)
    for q in ["MARA.ZZZZZ", "Warranty of MARA.MATNR?", "airplane"]:
        assert assistant.answer(q, docs) == assistant.FALLBACK


@pytest.mark.parametrize(
    "result",
    [
        None,
        {},
        {"answers": []},
        {"answers": [{"id": "MARA.MEINS", "fields": ["definition"]}]},
        {"answers": [{"id": "MARA.MATNR", "fields": ["supplier"]}]},
    ],
)
def test_reject_invalid_response(monkeypatch, result):
    monkeypatch.setattr(assistant, "generate", lambda *a: result)
    assert (
        assistant.answer("meaning", [documents()["MARA.MATNR"]], True)
        == assistant.FALLBACK
    )


def test_openrouter_chain(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only")
    monkeypatch.setenv("TRACE_LANGFUSE", "false")

    def respond(request):
        assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
        assert "MARA.MATNR" in json.loads(request.content)["messages"][1]["content"]
        content = json.dumps(
            {"answers": [{"id": "MARA.MATNR", "fields": ["definition"]}]}
        )
        return httpx.Response(
            200,
            request=request,
            json={
                "id": "test",
                "object": "chat.completion",
                "created": 1,
                "model": "test",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content},
                    }
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(respond))
    chat = assistant.ChatOpenAI
    monkeypatch.setattr(
        assistant, "ChatOpenAI", lambda **kw: chat(http_client=client, **kw)
    )
    result = assistant.answer("meaning", [documents()["MARA.MATNR"]], True)
    assert (
        "[MARA.MATNR]" in result
        and "Material number" in result
        and "stock" not in result
    )


def test_benchmark():
    cases = list(
        csv.DictReader(PATH.with_name("questions.csv").read_text().splitlines())
    )
    assert len({c["question"] for c in cases}) == 15
    assert metrics(["a", "b"], {"b", "c"}) == {"hit": 1, "recall": 0.5, "rr": 0.5}


def test_streamlit(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("PINECONE_API_KEY", "")
    app = AppTest.from_file(str(PATH.parents[1] / "app.py"), default_timeout=15).run()
    app.radio[0].set_value("BM25").run()
    app.chat_input[0].set_value("Meaning of MARA.MATNR").run()
    assert not app.exception
    assert "Material number" in app.session_state.turns[0]["answer"]
    assert app.expander
    app.sidebar.button[0].click().run()
    assert not app.session_state.turns


def test_existing_index_only(monkeypatch):
    import pinecone

    client = Mock()
    client.describe_index.return_value = Mock(
        dimension=384, metric="cosine", host="test"
    )
    monkeypatch.setenv("PINECONE_API_KEY", "test-only")
    monkeypatch.setenv("PINECONE_INDEX", "sap-catalog-week2")
    monkeypatch.setattr(pinecone, "Pinecone", lambda **kwargs: client)
    retrieval.pinecone_index()
    client.describe_index.assert_called_once_with("sap-catalog-week2")
    client.describe_index.return_value.dimension = 768
    with pytest.raises(ValueError):
        retrieval.pinecone_index()
    client.create_index.assert_not_called()
    client.delete_index.assert_not_called()


def test_field_context():
    c = Catalog()
    for query, expected in [
        ("Which field represents safety stock?", ["MARC.EISBE"]),
        ("Compare BKPF-BLDAT and BKPF-BUDAT", ["BKPF.BLDAT", "BKPF.BUDAT"]),
        ("NETWR", ["EKPO.NETWR", "VBAK.NETWR", "VBAP.NETWR"]),
    ]:
        docs = [c.docs[mid] for mid, _ in c.search(query, "BM25")]
        result = assistant.answer(query, docs)
        assert all(f"[{mid}]" in result for mid in expected)
