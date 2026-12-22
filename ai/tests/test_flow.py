"""Tests sans LLM réel (réponses simulées) ni Backend réel."""
import json
import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from app import llm, config
from app import guard, prompt_registry, routes_ai_a
from app.agents import scheduling
from app.backend import backend, MockBackend
from app import main
from app.main import app
from app.agents.divergence_agent import DivergenceSummary
from app.agents.need_agent import DraftOfferOut
from app.backend_client import BackendForbidden

client = TestClient(app)

def auth(role, user_id="u1"):
    key = config.JWT_SECRET or "cle-de-test-locale-de-32-octets!!"
    return {"Authorization": "Bearer " + jwt.encode({"sub": user_id, "role": role}, key, algorithm="HS256")}

@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    assert isinstance(backend, MockBackend), "lancer les tests avec MOCK_BACKEND=true"
    async def fake(messages):
        return '{"intent":"RESCHEDULE","interview_id":"44444444-4444-4444-8444-444444444444","date_range":"mardi"}'
    monkeypatch.setattr(llm, "chat", fake)
    backend.commits.clear()

def propose(role="INTERNAL_EVAL"):
    return client.post("/ai/chat", json={"message": "reprogramme"}, headers=auth(role)).json()

def test_candidate_refused():
    assert client.post("/ai/chat", json={"message": "x"}, headers=auth("CANDIDATE")).status_code == 403

def test_role_without_right():
    assert propose("OP_EVAL")["proposed_action"] is None

def test_cancel_writes_nothing():
    action = propose()["proposed_action"]["action_id"]
    assert client.post(f"/ai/actions/{action}/cancel", headers=auth("INTERNAL_EVAL")).status_code == 200
    assert backend.commits == []

def test_commit_only_once(monkeypatch):
    action = propose()["proposed_action"]["action_id"]
    assert backend.commits == []
    async def fake_generate(user, interview_id):
        return []
    monkeypatch.setattr("app.agents.questions.generate", fake_generate)
    url = f"/ai/actions/{action}/confirm"
    assert client.post(url, headers=auth("INTERNAL_EVAL")).status_code == 200
    assert client.post(url, headers=auth("INTERNAL_EVAL")).status_code == 404
    assert backend.commits == [action]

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
    assert client.post(url, headers=auth("INTERNAL_EVAL")).status_code == 502
    assert client.post(url, headers=auth("INTERNAL_EVAL")).status_code == 200
    assert calls == 2
    assert backend.commits == [action]

def test_action_cannot_be_confirmed_by_another_user():
    action = propose()["proposed_action"]["action_id"]
    response = client.post(
        f"/ai/actions/{action}/confirm",
        headers=auth("INTERNAL_EVAL", user_id="u2"),
    )
    assert response.status_code == 404
    assert backend.commits == []

def test_second_confirmation_while_processing_returns_conflict():
    action = propose()["proposed_action"]["action_id"]
    scheduling.PENDING[action]["status"] = "processing"

    response = client.post(
        f"/ai/actions/{action}/confirm",
        headers=auth("INTERNAL_EVAL"),
    )

    assert response.status_code == 409
    scheduling.PENDING.pop(action, None)

def test_only_operational_evaluator_can_report_unavailability():
    assert guard.allowed("UNAVAILABLE", "OPERATIONAL_EVALUATOR")
    assert not guard.allowed("UNAVAILABLE", "RECRUITER")
    assert not guard.allowed("UNAVAILABLE", "INTERNAL_EVALUATOR")

def test_grill_me_skill_is_scoped_to_session(monkeypatch):
    seen = []

    class FakeGraph:
        async def ainvoke(self, state):
            seen.append((state["skill"], list(state["history"])))
            return {"message": "Question de suivi"}

    monkeypatch.setattr(main, "graph", FakeGraph())
    session_id = "grill-me-session"
    headers = auth("INTERNAL_EVAL")

    activated = client.post(
        "/ai/chat",
        json={"session_id": session_id, "message": "/skill grill-me"},
        headers=headers,
    )
    assert activated.status_code == 200
    assert "activé" in activated.json()["message"]
    assert seen == []

    challenged = client.post(
        "/ai/chat",
        json={"session_id": session_id, "message": "Mon idée de recrutement"},
        headers=headers,
    )
    assert challenged.status_code == 200
    assert seen[-1] == ("grill_me", ["Utilisateur : Mon idée de recrutement"])

    client.post(
        "/ai/chat",
        json={"session_id": session_id, "message": "/skill off"},
        headers=headers,
    )
    client.post(
        "/ai/chat",
        json={"session_id": session_id, "message": "Une autre demande"},
        headers=headers,
    )
    assert seen[-1] == (None, [
        "Utilisateur : Mon idée de recrutement",
        "Assistant : Question de suivi",
        "Utilisateur : Une autre demande",
    ])

def test_pending_action_persists_across_restart(monkeypatch):
    action_id = propose()["proposed_action"]["action_id"]
    persisted = scheduling._store.load()
    assert action_id in persisted

    scheduling.PENDING.clear()
    scheduling.PENDING.update(persisted)

    async def fake_generate(user, interview_id):
        return []

    monkeypatch.setattr("app.agents.questions.generate", fake_generate)
    response = client.post(
        f"/ai/actions/{action_id}/confirm",
        headers=auth("INTERNAL_EVAL"),
    )
    assert response.status_code == 200
    assert backend.commits == [action_id]
    assert action_id not in scheduling._store.load()


def test_expired_pending_action_is_ignored():
    action_id = propose()["proposed_action"]["action_id"]
    scheduling.PENDING[action_id]["expires_at"] = 0
    scheduling._store.save(scheduling.PENDING)
    assert action_id not in scheduling._store.load()
    scheduling.PENDING.pop(action_id, None)


def test_agent_a_routes_are_mounted():
    paths = app.openapi()["paths"]
    assert "/ai/draft-request" in paths
    assert "/ai/draft-offer" in paths
    assert "/ai/rag/search" in paths
    assert "/ai/divergence-summary/{application_id}" in paths

def test_all_active_prompts_load_from_the_registry():
    manifest = prompt_registry.PROMPT_ROOT.joinpath("active.json")
    active = json.loads(manifest.read_text(encoding="utf-8"))
    assert active
    for name in active:
        assert prompt_registry.load_prompt(name)

def test_health_reports_readiness_configuration():
    response = client.get("/ai/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["scheduling_backend_mode"] == "mock"
    assert response.json()["rag_backend_mode"] == "http"
    assert isinstance(response.json()["ready"], bool)
    assert isinstance(response.json()["llm_configured"], bool)
    assert isinstance(response.json()["embeddings_configured"], bool)

def test_llm_failure_is_returned_as_service_unavailable(monkeypatch):
    class FailedGraph:
        async def ainvoke(self, state):
            raise llm.LLMError("simulated failure")

    monkeypatch.setattr(main, "graph", FailedGraph())
    response = client.post(
        "/ai/chat",
        json={"session_id": "llm-failure-test", "message": "test"},
        headers=auth("INTERNAL_EVAL"),
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "Service LLM temporairement indisponible"

def test_draft_offer_route_returns_structured_offer(monkeypatch):
    monkeypatch.setattr(
        routes_ai_a,
        "draft_offer_from_text",
        lambda text: DraftOfferOut(
            title="Analyste",
            missions=["Analyser les données"],
            location="Lyon",
            qualifications=["SQL"],
            conditions="CDI",
        ),
    )
    response = client.post(
        "/ai/draft-offer",
        json={"text": "Besoin validé"},
        headers=auth("RECRUITER"),
    )
    assert response.status_code == 200
    assert json.loads(response.json()["message"])["title"] == "Analyste"

def test_divergence_route_exposes_structured_result(monkeypatch):
    monkeypatch.setattr(
        routes_ai_a,
        "divergence_summary",
        lambda ranking, evaluator, manager: DivergenceSummary(
            consensus_points=[{"text": "Accord"}],
            divergence_points=[],
            verification_points=[],
            summary_text="Synthèse",
        ),
    )
    response = client.post(
        "/ai/divergence-summary/app-1",
        json={
            "ranking_data": {"has_divergence": False},
            "evaluator_comments": "",
            "manager_comments": "",
        },
        headers=auth("DRH"),
    )
    assert response.status_code == 200
    assert response.json()["divergence_summary"]["consensus_points"][0]["text"] == "Accord"

def test_rag_route_translates_backend_permission_failure(monkeypatch):
    async def forbidden(*args, **kwargs):
        raise BackendForbidden()

    monkeypatch.setattr(routes_ai_a, "answer_rag", forbidden)
    response = client.post(
        "/ai/rag/search",
        json={"question": "Power BI", "offer_id": "offer-1"},
        headers=auth("OP_EVAL"),
    )
    assert response.status_code == 403
