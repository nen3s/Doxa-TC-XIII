"""Tests sans LLM réel (réponses simulées) ni Backend réel."""
import asyncio
import json

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from app import llm, config
from app.agents.grill_me import GrillTurn
from app.backend import backend, MockBackend
from app.main import app
from app.prompt_registry import load_prompt

client = TestClient(app)

def auth(role, user_id="u1"):
    key = config.JWT_SECRET or "cle-de-test-locale-de-32-octets!!"
    token = jwt.encode({"sub": user_id, "role": role}, key, algorithm="HS256")
    return {"Authorization": "Bearer " + token}

@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    assert isinstance(backend, MockBackend), "lancer les tests avec MOCK_BACKEND=true"
    async def fake(messages):
        return '{"intent":"RESCHEDULE","evaluator_id":"eval-1","date_range":"mardi"}'
    original_chat = llm.chat
    monkeypatch.setattr(llm, "chat", fake)
    backend.commits.clear()
    return original_chat

def propose(role="INTERNAL_EVALUATOR", user_id="u1"):
    return client.post(
        "/ai/chat",
        json={"message": "reprogramme"},
        headers=auth(role, user_id),
    ).json()

def test_candidate_refused():
    assert client.post("/ai/chat", json={"message": "x"}, headers=auth("CANDIDATE")).status_code == 403

def test_malformed_role_claim_is_refused():
    token = jwt.encode(
        {"sub": "u1", "role": {"unexpected": "object"}},
        config.JWT_SECRET or "cle-de-test-locale-de-32-octets!!",
        algorithm="HS256",
    )
    response = client.post(
        "/ai/chat",
        json={"message": "reprogramme"},
        headers={"Authorization": "Bearer " + token},
    )
    assert response.status_code == 403

def test_role_without_right():
    assert propose("OPERATIONAL_EVALUATOR")["proposed_action"] is None

def test_cancel_writes_nothing():
    action = propose()["proposed_action"]["action_id"]
    assert client.post(f"/ai/actions/{action}/cancel", headers=auth("INTERNAL_EVALUATOR")).status_code == 200
    assert backend.commits == []

def test_legacy_role_alias_is_normalized():
    response = propose("INTERNAL_EVAL")
    assert response["proposed_action"] is not None

def test_action_cannot_be_confirmed_by_another_user():
    action = propose()["proposed_action"]["action_id"]
    response = client.post(
        f"/ai/actions/{action}/confirm",
        headers=auth("INTERNAL_EVALUATOR", "u2"),
    )
    assert response.status_code == 404
    assert backend.commits == []

def test_failed_commit_can_be_retried(monkeypatch):
    action = propose()["proposed_action"]["action_id"]
    original_commit = backend.commit
    calls = 0

    async def fail_once(user, action_id, payload):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("Backend indisponible")
        return await original_commit(user, action_id, payload)

    async def fake_generate(user, interview_id):
        return []

    monkeypatch.setattr(backend, "commit", fail_once)
    monkeypatch.setattr("app.agents.questions.generate", fake_generate)
    url = f"/ai/actions/{action}/confirm"
    assert client.post(url, headers=auth("INTERNAL_EVALUATOR")).status_code == 502
    assert client.post(url, headers=auth("INTERNAL_EVALUATOR")).status_code == 200
    assert calls == 2
    assert backend.commits == [action]

def test_commit_only_once(monkeypatch):
    action = propose()["proposed_action"]["action_id"]
    assert backend.commits == []
    async def fake_generate(user, interview_id):
        return []
    monkeypatch.setattr("app.agents.questions.generate", fake_generate)
    url = f"/ai/actions/{action}/confirm"
    assert client.post(url, headers=auth("INTERNAL_EVALUATOR")).status_code == 200
    assert client.post(url, headers=auth("INTERNAL_EVALUATOR")).status_code == 404
    assert backend.commits == [action]

def test_llm_requires_configured_api_key(monkeypatch, fake_llm):
    monkeypatch.setattr(config, "LLM_API_KEY", "")
    with pytest.raises(llm.LLMError, match="LLM_API_KEY"):
        asyncio.run(fake_llm([]))

def test_prompt_registry_loads_active_git_version(tmp_path, monkeypatch):
    prompt_root = tmp_path / "prompt_versions"
    prompt_directory = prompt_root / "grill_me"
    prompt_directory.mkdir(parents=True)
    (prompt_directory / "v1.md").write_text("ancienne version", encoding="utf-8")
    (prompt_directory / "v2.md").write_text("version active", encoding="utf-8")
    (prompt_root / "active.json").write_text(
        json.dumps({"grill_me": "v2"}),
        encoding="utf-8",
    )
    monkeypatch.setattr("app.prompt_registry.PROMPT_ROOT", prompt_root)

    assert load_prompt("grill_me") == "version active"

def test_grill_me_skill_is_explicit_and_session_scoped(monkeypatch):
    calls = []

    async def fake_structured(system, user, model):
        calls.append((system, user))
        return model(challenge="Hypothèse à vérifier.", question="Comment le vérifierais-tu ?")

    monkeypatch.setattr("app.agents.grill_me.llm.structured", fake_structured)
    session_id = "explicit-grill-me-test"

    activation = client.post(
        "/ai/chat",
        json={"session_id": session_id, "message": "/skill grill-me"},
        headers=auth("INTERNAL_EVALUATOR"),
    )
    assert "activé" in activation.json()["message"]
    assert calls == []

    response = client.post(
        "/ai/chat",
        json={"session_id": session_id, "message": "Je veux lancer une nouvelle offre."},
        headers=auth("INTERNAL_EVALUATOR"),
    )
    assert response.json()["message"] == "Hypothèse à vérifier.\n\nComment le vérifierais-tu ?"
    assert "coach exigeant" in calls[0][0]
    assert "nouvelle offre" in calls[0][1]

    deactivation = client.post(
        "/ai/chat",
        json={"session_id": session_id, "message": "/skill off"},
        headers=auth("INTERNAL_EVALUATOR"),
    )
    assert "désactivé" in deactivation.json()["message"]
