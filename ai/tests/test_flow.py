"""Tests sans LLM réel (réponses simulées) ni Backend réel."""
import jwt, pytest
from fastapi.testclient import TestClient
from app import llm, config
from app.backend import backend, MockBackend
from app import main
from app.main import app

client = TestClient(app)

def auth(role):
    key = config.JWT_SECRET or "cle-de-test-locale-de-32-octets!!"
    return {"Authorization": "Bearer " + jwt.encode({"sub": "u1", "role": role}, key, algorithm="HS256")}

@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    assert isinstance(backend, MockBackend), "lancer les tests avec MOCK_BACKEND=true"
    async def fake(messages):
        return '{"intent":"RESCHEDULE","evaluator_id":"eval-1","date_range":"mardi"}'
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
    assert seen[-1] == ("grill_me", ["Mon idée de recrutement"])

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
    assert seen[-1] == (None, ["Mon idée de recrutement", "Une autre demande"])

def test_agent_a_routes_are_mounted():
    paths = app.openapi()["paths"]
    assert "/ai/draft-request" in paths
    assert "/ai/draft-offer" in paths
    assert "/ai/rag/search" in paths
    assert "/ai/divergence-summary/{application_id}" in paths
