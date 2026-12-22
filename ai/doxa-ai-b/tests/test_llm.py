import asyncio

import httpx
import pytest

from app import config, llm
from app.agents.grill_me import GrillTurn


def run(coro):
    return asyncio.run(coro)


def mock_provider(monkeypatch, response, capture):
    original_client = httpx.AsyncClient

    def handler(request):
        capture.append(request)
        return response

    def client_factory(*, timeout):
        return original_client(
            transport=httpx.MockTransport(handler),
            timeout=timeout,
        )

    monkeypatch.setattr(llm.httpx, "AsyncClient", client_factory)


def test_chat_sends_expected_completion_request(monkeypatch):
    capture = []
    mock_provider(
        monkeypatch,
        httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "provider reply"}}],
                "usage": {"total_tokens": 12},
            },
        ),
        capture,
    )
    monkeypatch.setattr(config, "LLM_API_KEY", "test-token")

    content = run(llm.chat([{"role": "user", "content": "hello"}]))

    request = capture[0]
    assert str(request.url) == f"{config.LLM_BASE_URL}/chat/completions"
    assert request.headers["Authorization"] == "Bearer test-token"
    assert request.headers["Content-Type"].startswith("application/json")
    assert request.read().decode("utf-8") == (
        '{"model":"' + config.LLM_MODEL +
        '","messages":[{"role":"user","content":"hello"}],'
        '"temperature":0.2,"max_tokens":2000}'
    )
    assert content == "provider reply"


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"choices": []},
        {"choices": [{"message": None}]},
        {"choices": [{"message": {"content": {"unexpected": True}}}]},
    ],
)
def test_chat_rejects_malformed_provider_responses(monkeypatch, payload):
    capture = []
    mock_provider(monkeypatch, httpx.Response(200, json=payload), capture)
    monkeypatch.setattr(config, "LLM_API_KEY", "test-token")

    with pytest.raises(llm.LLMError, match="réponse fournisseur invalide"):
        run(llm.chat([]))


def test_chat_maps_provider_http_errors(monkeypatch):
    capture = []
    mock_provider(monkeypatch, httpx.Response(401, json={"error": "unauthorized"}), capture)
    monkeypatch.setattr(config, "LLM_API_KEY", "test-token")

    with pytest.raises(llm.LLMError):
        run(llm.chat([]))


def test_chat_requires_api_key(monkeypatch):
    monkeypatch.setattr(config, "LLM_API_KEY", "")

    with pytest.raises(llm.LLMError, match="LLM_API_KEY"):
        run(llm.chat([]))


def test_structured_retries_invalid_json(monkeypatch):
    replies = iter(["not JSON", '{"challenge":"check","question":"why?"}'])
    calls = []

    async def fake_chat(messages):
        calls.append(messages)
        return next(replies)

    monkeypatch.setattr(llm, "chat", fake_chat)

    result = run(llm.structured("system", "user", GrillTurn))

    assert result == GrillTurn(challenge="check", question="why?")
    assert len(calls) == 2
    assert calls[1][-1]["content"].startswith("JSON invalide")
