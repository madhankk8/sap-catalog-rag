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
    assert path.read_bytes() == PATH.read_bytes()
    docs = documents(path)
    assert len(docs) == 100
    assert all(mid == doc.id and mid in doc.page_content for mid, doc in docs.items())


def test_clean_and_validate(tmp_path):
    header, row = PATH.read_text().splitlines()[:2]
    path = tmp_path / "test.csv"
    path.write_text(
        header + "\n" + row.replace("MAT", "mat").replace("Deep ", "Deep   ")
    )
    assert (
        documents(path)["MAT-100001"].metadata["description"]
        == "Deep groove ball bearing"
    )
    for invalid in [
        row + "\n" + row,
        row.replace("8.00", "-1"),
        row.replace("P100", ""),
    ]:
        path.write_text(header + "\n" + invalid)
        with pytest.raises(ValueError):
            documents(path)


def test_bm25():
    c = Catalog()
    assert c.search("mat-100003", "BM25")[0][0] == "MAT-100003"
    assert c.search("unobtainium", "BM25") == []


def test_hybrid(monkeypatch):
    c = Catalog()
    monkeypatch.setattr(c, "dense", lambda q, k: [("MAT-100080", 0.8)])
    assert c.search("Show stock for MAT-100082", "Hybrid", 1)[0][0] == "MAT-100082"
    assert fuse([("a", 99), ("b", 2)], [("b", 0.1)])[0][0] == "b"


def test_pinecone_contract(monkeypatch):
    index = Mock()
    index.upsert.return_value.upserted_count = 100
    index.query.return_value.matches = [Mock(id="MAT-100002", score=0.7)]
    model = Mock()
    model.embed_documents.return_value = [[0.0] * 384] * 100
    model.embed_query.return_value = [0.0] * 384
    monkeypatch.setattr(retrieval, "encoder", lambda: model)
    monkeypatch.setattr(retrieval, "pinecone_index", lambda **kw: index)
    c = Catalog("Pinecone")
    assert c.ingest() == 100
    assert len(index.upsert.call_args.kwargs["vectors"]) == 100
    assert c.search("bearing", "Dense", 1) == [("MAT-100002", 0.7)]
    assert (
        index.query.call_args.kwargs["namespace"]
        == index.upsert.call_args.kwargs["namespace"]
    )


def test_local():
    docs = [documents()["MAT-100003"]]
    assert "13.60" in assistant.answer("price of MAT-100003", docs)
    for q in ["MAT-999999", "Warranty of MAT-100003?", "airplane"]:
        assert assistant.answer(q, docs) == assistant.FALLBACK


@pytest.mark.parametrize(
    "result",
    [
        None,
        {},
        {"answers": []},
        {"answers": [{"id": "MAT-100004", "fields": ["price_usd"]}]},
        {"answers": [{"id": "MAT-100003", "fields": ["supplier"]}]},
    ],
)
def test_reject_invalid_response(monkeypatch, result):
    monkeypatch.setattr(assistant, "generate", lambda *a: result)
    assert (
        assistant.answer("price", [documents()["MAT-100003"]], True)
        == assistant.FALLBACK
    )


def test_openrouter_chain(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only")
    monkeypatch.setenv("TRACE_LANGFUSE", "false")

    def respond(request):
        assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
        assert "MAT-100003" in json.loads(request.content)["messages"][1]["content"]
        content = json.dumps(
            {"answers": [{"id": "MAT-100003", "fields": ["price_usd"]}]}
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
    result = assistant.answer("price", [documents()["MAT-100003"]], True)
    assert "[MAT-100003]" in result and "USD 13.60" in result and "stock" not in result


def test_benchmark():
    cases = list(
        csv.DictReader(PATH.with_name("questions.csv").read_text().splitlines())
    )
    assert len({c["question"] for c in cases}) == 15
    assert metrics(["a", "b"], {"b", "c"}) == {"hit": 1, "recall": 0.5, "rr": 0.5}


def test_streamlit(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    app = AppTest.from_file(str(PATH.parents[1] / "app.py"), default_timeout=15).run()
    app.radio[0].set_value("BM25").run()
    app.chat_input[0].set_value("price of MAT-100003").run()
    assert not app.exception
    assert "13.60" in app.session_state.turns[0]["answer"]
    assert app.expander
    app.sidebar.button[0].click().run()
    assert not app.session_state.turns
