import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from ai.app.backend import HttpBackend
from ai.app.backend_client import BackendForbidden, BackendRejected, BackendUnavailable

USER_ID = "11111111-1111-4111-8111-111111111111"
OFFER_ID = "22222222-2222-4222-8222-222222222222"
APP_ID = "33333333-3333-4333-8333-333333333333"
IV_ID = "44444444-4444-4444-8444-444444444444"
DOC_ID = "55555555-5555-4555-8555-555555555555"
EVAL_ID = "66666666-6666-4666-8666-666666666666"
NEW_IV_ID = "88888888-8888-4888-8888-888888888888"


def install_transport(monkeypatch, responder):
    requests = []
    real_client = httpx.AsyncClient

    def tracking_responder(request):
        requests.append(request)
        return responder(request)

    transport = httpx.MockTransport(tracking_responder)

    def factory(*args, **kwargs):
        kwargs.pop("transport", None)
        return real_client(*args, transport=transport, **kwargs)

    monkeypatch.setattr("ai.app.backend.httpx.AsyncClient", factory)
    return requests


def user():
    return SimpleNamespace(id=USER_ID, token="jwt-token")


def test_propose_unavailability_and_commit(monkeypatch):
    committed_bodies = []

    def responder(request):
        if request.method == "POST" and request.url.path == "/api/v1/evaluators/unavailability":
            committed_bodies.append(json.loads(request.content))
            return httpx.Response(201, json={"slot": {}, "cancelled_interview_ids": [IV_ID]})
        raise AssertionError(f"Unexpected {request.method} {request.url.path}")

    install_transport(monkeypatch, responder)
    client = HttpBackend()
    result = asyncio.run(client.propose(user(), {
        "intent": "UNAVAILABLE",
        "evaluator_id": USER_ID,
        "date_range": "mardi",
        "reason": "Congé",
    }))
    assert result["slots"][0]["after"].endswith("Congé")
    assert result["unavailability"]["reason"] == "Congé"

    committed = asyncio.run(
        client.commit(user(), "act-1", {"unavailability": result["unavailability"]})
    )
    assert committed["cancelled_interview_ids"] == [IV_ID]
    assert committed_bodies[0]["evaluator_id"] == USER_ID
    assert committed_bodies[0]["reason"] == "Congé"
    assert committed_bodies[0]["start_at"].endswith("+00:00")


def test_interview_context_is_composed_from_real_endpoints(monkeypatch):
    def responder(request):
        path = request.url.path
        if path == f"/api/v1/interviews/{IV_ID}":
            return httpx.Response(200, json={
                "id": IV_ID,
                "application_id": APP_ID,
                "evaluators": [
                    {"evaluator_id": USER_ID, "assigned_skills": ["SQL"], "status": "ASSIGNED"},
                    {"evaluator_id": EVAL_ID, "assigned_skills": ["Power BI"], "status": "ASSIGNED"},
                ],
            })
        if path == f"/api/v1/applications/{APP_ID}":
            return httpx.Response(200, json={
                "id": APP_ID,
                "offer_id": OFFER_ID,
                "documents": [
                    {"id": "doc-letter", "doc_type": "COVER_LETTER", "is_purged": False},
                    {"id": DOC_ID, "doc_type": "CV", "is_purged": False},
                ],
            })
        if path == f"/api/v1/offers/{OFFER_ID}":
            return httpx.Response(200, json={
                "id": OFFER_ID,
                "current_version": {"version_number": "v1.0"},
            })
        if path == f"/api/v1/offers/{OFFER_ID}/grid":
            return httpx.Response(200, json={"criteria": [{"label": "SQL"}, {"label": "Power BI"}]})
        if path == f"/api/v1/documents/{DOC_ID}/text":
            return httpx.Response(200, json={
                "document_id": DOC_ID,
                "doc_type": "CV",
                "filename": "cv.pdf",
                "extracted_text": "Expérience SQL et Power BI.",
            })
        raise AssertionError(f"Unexpected {request.method} {path}")

    install_transport(monkeypatch, responder)
    ctx = asyncio.run(HttpBackend().interview_context(user(), IV_ID))

    assert ctx["cv_text"] == "Expérience SQL et Power BI."
    assert ctx["skills"] == ["SQL"]
    assert ctx["grid"]["version"] == "v1.0"
    assert ctx["grid"]["requirements"] == ["SQL", "Power BI"]


def test_save_questions_maps_agent4_output_to_backend_schema(monkeypatch):
    bodies = []

    def responder(request):
        if request.method == "POST" and request.url.path == (
            f"/api/v1/ai-tools/interviews/{IV_ID}/suggested-questions"
        ):
            bodies.append(json.loads(request.content))
            return httpx.Response(200, json={"id": IV_ID})
        raise AssertionError(f"Unexpected {request.method} {request.url.path}")

    install_transport(monkeypatch, responder)
    asyncio.run(HttpBackend().save_questions(user(), IV_ID, [
        {"competence": "SQL", "question": "Décrivez une requête complexe.", "a_observer": "Rigueur"}
    ]))
    assert bodies == [{
        "questions": [{
            "skill": "SQL",
            "question": "Décrivez une requête complexe.",
            "rationale": "Rigueur",
        }]
    }]


def test_partial_commit_is_reported_and_not_replayed(monkeypatch):
    def responder(request):
        assert request.headers["authorization"] == "Bearer jwt-token"
        if request.url.path == "/api/v1/ai-tools/scheduling/commit":
            return httpx.Response(201, json={"interviews": [{"id": NEW_IV_ID}]})
        assert (request.method, request.url.path) == ("PATCH", f"/api/v1/interviews/{IV_ID}/reschedule")
        return httpx.Response(409, json={"detail": "conflit"})

    install_transport(monkeypatch, responder)
    result = asyncio.run(HttpBackend().commit(user(), "act-1", {
        "commit": {"confirmation_token": "tok", "proposals": []},
        "reschedules": [{"interview_id": IV_ID, "label": "Rachid Khelifi", "body": {}}],
    }))
    assert result == {"interview_ids": [NEW_IV_ID], "failed": ["Rachid Khelifi"]}


def test_http_errors_are_mapped_to_backend_exceptions(monkeypatch):
    statuses = iter([403, 503, 404])

    def responder(request):
        return httpx.Response(next(statuses), json={"detail": "nope"})

    install_transport(monkeypatch, responder)
    client = HttpBackend()
    with pytest.raises(BackendForbidden):
        asyncio.run(client.propose(user(), {"intent": "PLAN", "offer_id": OFFER_ID}))
    with pytest.raises(BackendUnavailable):
        asyncio.run(client.propose(user(), {"intent": "PLAN", "offer_id": OFFER_ID}))
    with pytest.raises(BackendRejected):
        asyncio.run(client.propose(user(), {"intent": "PLAN", "offer_id": OFFER_ID}))
