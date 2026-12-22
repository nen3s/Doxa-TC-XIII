"""Client LLM : requête, reprise, réponses invalides et lecture du JSON."""
import asyncio
import json

import httpx
import pytest

from app import llm
from app.agents.grill_me import GrillTurn


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setattr(llm.settings, "llm_api_key", "test-token")
    monkeypatch.setattr(llm.settings, "llm_model", "test-model")

    async def no_wait(_):
        return None

    monkeypatch.setattr(llm.asyncio, "sleep", no_wait)


def provider(monkeypatch, *responses):
    """Répond dans l'ordre ; une exception est levée comme une panne réseau."""
    seen, queue, real = [], list(responses), httpx.AsyncClient

    def handler(request):
        seen.append(request)
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(
        llm.httpx, "AsyncClient",
        lambda *, timeout: real(transport=httpx.MockTransport(handler), timeout=timeout),
    )
    return seen


def reply(content, **choice):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}, **choice}]})


def ask():
    return asyncio.run(llm.chat([{"role": "user", "content": "bonjour"}]))


def test_chat_sends_model_and_token(monkeypatch):
    seen = provider(monkeypatch, reply("ok"))
    assert ask() == "ok"
    body = json.loads(seen[0].read())
    assert body["model"] == "test-model"
    assert body["temperature"] == 0
    assert seen[0].headers["Authorization"] == "Bearer test-token"


@pytest.mark.parametrize("failure", [
    httpx.Response(503), httpx.Response(429), httpx.ReadTimeout("lent"), httpx.ConnectError("coupure"),
])
def test_chat_retries_once_on_transient_failure(monkeypatch, failure):
    seen = provider(monkeypatch, failure, reply("ok"))
    assert ask() == "ok"
    assert len(seen) == 2


def test_chat_does_not_retry_a_bad_key(monkeypatch):
    seen = provider(monkeypatch, httpx.Response(401))
    with pytest.raises(llm.LLMError):
        ask()
    assert len(seen) == 1


@pytest.mark.parametrize("payload", [
    [], {}, {"choices": []}, {"choices": [{"message": None}]},
    {"choices": [{"message": {"content": {"inattendu": True}}}]},
    {"choices": [{"message": {"content": "{\"a\": "}, "finish_reason": "length"}]},
])
def test_chat_rejects_unusable_responses(monkeypatch, payload):
    provider(monkeypatch, httpx.Response(200, json=payload))
    with pytest.raises(llm.LLMError):
        ask()


@pytest.mark.parametrize("field, name", [("llm_api_key", "LLM_API_KEY"), ("llm_model", "LLM_MODEL")])
def test_missing_configuration_is_explicit(monkeypatch, field, name):
    monkeypatch.setattr(llm.settings, field, "")
    with pytest.raises(llm.LLMConfigError, match=name):
        ask()


@pytest.mark.parametrize("text", [
    '{"intent": "PLAN"}',
    '```json\n{"intent": "PLAN"}\n```',
    '<think>peut-être {"intent": "OTHER"}</think>{"intent": "PLAN"}',
    '<think>réflexion non fermée {x} {"a": 1}\n{"intent": "PLAN"}',
])
def test_extract_json_keeps_the_final_answer(text):
    assert llm.extract_json(text) == {"intent": "PLAN"}


@pytest.mark.parametrize("text", ["", "bonjour", "[1, 2]"])
def test_extract_json_rejects_text_without_object(text):
    with pytest.raises(ValueError):
        llm.extract_json(text)


def test_structured_retries_invalid_json(monkeypatch):
    replies = iter(["pas du JSON", '{"challenge":"check","question":"why?"}'])
    calls = []

    async def fake_chat(messages):
        calls.append(list(messages))
        return next(replies)

    monkeypatch.setattr(llm, "chat", fake_chat)
    result = asyncio.run(llm.structured("system", "user", GrillTurn))
    assert result == GrillTurn(challenge="check", question="why?")
    assert calls[1][-1]["content"].startswith("JSON invalide")
