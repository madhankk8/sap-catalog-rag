"""Generation regressions using the reported hybrid top five and other mappings."""

import pytest
from langchain_core.exceptions import OutputParserException

import assistant
from retrieval import documents

QUESTION = "Which SAP field represents safety stock?"
ROWS = documents()
TOP = [
    ROWS[key]
    for key in ("MARC.EISBE", "MARD.LGORT", "MARD.WERKS", "MARD.LFMON", "MARD.LFGJA")
]


@pytest.mark.parametrize(
    "response",
    [
        {"answers": []},
        {"answers": [{"id": "MARC.EISBE", "fields": []}]},
        {"answers": [{"id": "MARC.EISBE", "fields": ["EISBE"]}]},
        {"answers": [{"id": "MARD.WERKS", "fields": ["field"]}]},
        {"answers": [{"id": "ZZZZ.UNKNOWN"}]},
        OutputParserException("Malformed JSON"),
    ],
)
def test_exact_business_mapping(monkeypatch, response):
    def generate(*args):
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(assistant, "generate", generate)
    answer = assistant.answer(QUESTION, TOP, online=True)
    assert "[MARC.EISBE]" in answer and "Safety stock" in answer
    assert ROWS["MARC.EISBE"].metadata["definition"] in answer
    assert "MARD." not in answer


def test_reverse_lookup_across_dictionary(monkeypatch):
    monkeypatch.setattr(assistant, "generate", lambda *_: {"answers": []})
    for mid, doc in ROWS.items():
        question = f"Which SAP field represents {doc.metadata['business_name']}?"
        assert f"[{mid}]" in assistant.answer(question, list(ROWS.values()), True)


@pytest.mark.parametrize(
    "q,docs",
    [
        (QUESTION, TOP[1:]),
        ("Which SAP field represents safety stock in MARD?", TOP),
        ("What is the current safety stock at plant P100?", TOP),
        ("Which field represents safety stock valuation?", TOP),
        ("Which SAP field represents stock?", TOP),
        ("Which SAP field represents safety stock?", []),
        ("What does MARA.UNKNOWN mean?", TOP),
    ],
)
def test_no_guess_on_empty_selection(monkeypatch, q, docs):
    monkeypatch.setattr(assistant, "generate", lambda *_: {"answers": []})
    assert assistant.answer(q, docs, True) == assistant.FALLBACK


def test_id_only_paraphrase(monkeypatch):
    monkeypatch.setattr(
        assistant, "generate", lambda *_: {"answers": [{"id": "MARC.EISBE"}]}
    )
    assert "[MARC.EISBE]" in assistant.answer(
        "Which field buffers demand fluctuations?", TOP, True
    )


@pytest.mark.parametrize(
    "content", ['{"answers":[]}', "not JSON", '{"answers":[{"id":"MARC.EISBE"}]}']
)
def test_openrouter_reverse_chain(monkeypatch, content):
    import json

    import httpx

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-only")
    monkeypatch.setenv("TRACE_LANGFUSE", "false")

    def respond(request):
        payload = json.loads(request.content)
        assert '{"answers":[{"id":"TABLE.FIELD"}]}' in payload["messages"][0]["content"]
        assert "MARC.EISBE | Safety stock" in payload["messages"][1]["content"]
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

    chat = assistant.ChatOpenAI
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(
            assistant, "ChatOpenAI", lambda **kw: chat(http_client=client, **kw)
        )
        assert "[MARC.EISBE]" in assistant.answer(QUESTION, TOP, True)
