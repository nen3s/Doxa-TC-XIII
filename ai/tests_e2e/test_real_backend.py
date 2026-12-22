import os
import uuid

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_REAL_BACKEND_TESTS") != "1",
    reason="Set RUN_REAL_BACKEND_TESTS=1 (or run ai/run-tests.ps1 -RealBackend)",
)

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")
AI_URL = os.getenv("AI_URL", "http://localhost:8001").rstrip("/")
PASSWORD = os.getenv("DOXA_E2E_PASSWORD", "")
INTERNAL_EMAIL = os.getenv(
    "DOXA_E2E_INTERNAL_EMAIL", "internal.evaluator@doxa-smoke.com"
)
OPERATIONAL_EMAIL = os.getenv(
    "DOXA_E2E_OPERATIONAL_EMAIL", "op.evaluator@doxa-smoke.com"
)
RECRUITER_EMAIL = os.getenv(
    "DOXA_E2E_RECRUITER_EMAIL", "recruiter@doxa-smoke.com"
)


@pytest.fixture(scope="module")
def client():
    with httpx.Client(timeout=120.0, trust_env=False) as http:
        yield http


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: httpx.Client, email: str) -> tuple[str, dict]:
    assert PASSWORD, "DOXA_E2E_PASSWORD is required"
    response = client.post(
        f"{BACKEND_URL}/api/v1/auth/login",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 200, (
        f"Login failed for {email}: {response.status_code} {response.text}"
    )
    data = response.json()
    return data["access_token"], data["user"]


def _open_offer_with_preselected_application(
    client: httpx.Client, token: str
) -> tuple[str, str]:
    offers_response = client.get(
        f"{BACKEND_URL}/api/v1/offers",
        params={"status": "OPEN", "size": 100},
        headers=_headers(token),
    )
    assert offers_response.status_code == 200, offers_response.text
    for offer in offers_response.json().get("items", []):
        applications_response = client.get(
            f"{BACKEND_URL}/api/v1/offers/{offer['id']}/applications",
            params={"status": "PRESELECTED", "size": 100},
            headers=_headers(token),
        )
        assert applications_response.status_code == 200, applications_response.text
        items = applications_response.json().get("items", [])
        if items:
            return str(offer["id"]), str(items[0]["id"])
    pytest.skip("Aucune offre OPEN avec candidature PRESELECTED dans la base")


def test_live_services_use_real_http_backend(client: httpx.Client):
    backend_health = client.get(f"{BACKEND_URL}/health")
    assert backend_health.status_code == 200, backend_health.text

    ai_health = client.get(f"{AI_URL}/ai/health")
    assert ai_health.status_code == 200, ai_health.text
    payload = ai_health.json()
    assert payload["status"] == "ok"
    assert payload["scheduling_backend_mode"] == "http"
    assert payload["rag_backend_mode"] == "http"
    assert payload["ready"] is True


def test_planning_uses_real_backend_and_cancel_writes_nothing(
    client: httpx.Client,
):
    token, _ = _login(client, INTERNAL_EMAIL)
    offer_id, _ = _open_offer_with_preselected_application(client, token)

    before_response = client.get(
        f"{BACKEND_URL}/api/v1/interviews", headers=_headers(token)
    )
    assert before_response.status_code == 200, before_response.text
    before_ids = {str(item["id"]) for item in before_response.json()}

    response = client.post(
        f"{AI_URL}/ai/chat",
        headers=_headers(token),
        json={
            "session_id": f"e2e-plan-{uuid.uuid4().hex}",
            "offer_id": offer_id,
            "message": (
                "Propose des créneaux pour planifier les entretiens de l'offre "
                f"{offer_id} sur les 7 prochains jours"
            ),
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    action = data.get("proposed_action")
    assert action is not None, data

    payload = action["payload"]
    assert payload.get("slots"), payload
    commit = payload.get("commit")
    assert commit and commit.get("confirmation_token"), payload
    assert commit.get("proposals"), payload

    cancel_response = client.post(
        f"{AI_URL}/ai/actions/{action['action_id']}/cancel",
        headers=_headers(token),
    )
    assert cancel_response.status_code == 200, cancel_response.text

    after_response = client.get(
        f"{BACKEND_URL}/api/v1/interviews", headers=_headers(token)
    )
    assert after_response.status_code == 200, after_response.text
    after_ids = {str(item["id"]) for item in after_response.json()}
    assert after_ids == before_ids


def test_interview_questions_use_real_backend(client: httpx.Client):
    token, _ = _login(client, OPERATIONAL_EMAIL)
    interviews_response = client.get(
        f"{BACKEND_URL}/api/v1/interviews", headers=_headers(token)
    )
    assert interviews_response.status_code == 200, interviews_response.text
    interviews = interviews_response.json()
    if not interviews:
        pytest.skip("Aucun entretien affecté à l'évaluateur opérationnel")

    interview_id = str(interviews[0]["id"])
    response = client.post(
        f"{AI_URL}/ai/chat",
        headers=_headers(token),
        json={
            "session_id": f"e2e-questions-{uuid.uuid4().hex}",
            "message": f"Prépare les questions pour l'entretien {interview_id}",
        },
    )
    assert response.status_code == 200, response.text
    message = response.json()["message"]
    assert "1. [" in message, message


def test_rag_search_uses_real_backend(client: httpx.Client):
    token, _ = _login(client, RECRUITER_EMAIL)
    response = client.post(
        f"{AI_URL}/ai/rag/search",
        headers=_headers(token),
        json={
            "session_id": f"e2e-rag-{uuid.uuid4().hex}",
            "question": "Quelles expériences professionnelles sont mentionnées dans les CV ?",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["message"].strip()
    if not data["citations"]:
        pytest.skip("Aucun chunk indexé dans la base pour interroger le RAG")
    assert data["citations"][0]["document_id"]
