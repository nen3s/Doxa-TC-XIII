"""End-to-end workflow, RBAC, magic-link, Calendly webhook, and mandatory security tests."""
import hashlib
import hmac
from io import BytesIO
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.enums import (
    ApplicationStatus,
    CriterionCategory,
    DocumentType,
    InterviewStatus,
    InterviewType,
    OfferStatus,
    RequestReason,
    Role,
)
from app.core.security import create_access_token, create_magic_token, hash_password
from app.db.session import get_session
from app.main import app
from app.models.tables import (
    Application,
    Candidate,
    Document,
    DocumentChunk,
    Evaluation,
    EvaluationCriterion,
    Interview,
    JobOffer,
    JobOfferVersion,
    RecruitmentRequest,
    User,
)
from app.services.calendly import generate_pkce_pair
from app.services import object_storage


@pytest_asyncio.fixture
async def async_client(alembic_cfg):
    settings = get_settings()
    engine = create_async_engine(settings.database_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_session():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, session_factory
    app.dependency_overrides.clear()
    await engine.dispose()


def _auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user)}"}


async def _seed_user(session: AsyncSession, role: Role, dept: str = "IT", skills: list[str] | None = None) -> User:
    u = User(
        email=f"{role.value.lower()}-{uuid4().hex[:8]}@doxa.dz",
        password_hash=hash_password("Secret123!"),
        full_name=f"{role.value} User",
        role=role,
        department=dept,
        skills=skills or [],
    )
    session.add(u)
    await session.flush()
    return u


@pytest.mark.asyncio
async def test_mandatory_closed_offer_returns_403_for_evaluator(async_client):
    client, sf = async_client
    async with sf() as db:
        mgr = await _seed_user(db, Role.MANAGER)
        rec = await _seed_user(db, Role.RECRUITER)
        op_eval = await _seed_user(db, Role.OPERATIONAL_EVALUATOR, skills=["Python"])
        req = RecruitmentRequest(
            requester_id=mgr.id, department="IT", title="Backend Dev", reason=RequestReason.CREATION,
            locations=["Alger"], headcount=1, missions="Build APIs", must_have_skills=["Python"],
        )
        db.add(req)
        await db.flush()
        offer = JobOffer(request_id=req.id, recruiter_id=rec.id, status=OfferStatus.CLOSED)
        db.add(offer)
        await db.flush()
        ver = JobOfferVersion(
            offer_id=offer.id, version_number="v1.0", title="Backend Dev", description="d",
            locations=["Alger"], qualifications="Python", conditions="CDI", is_frozen=True, created_by=rec.id,
        )
        db.add(ver)
        await db.flush()
        cand = Candidate(email=f"c-{uuid4().hex[:6]}@x.dz", full_name="Cand A")
        db.add(cand)
        await db.flush()
        application = Application(offer_id=offer.id, candidate_id=cand.id, status=ApplicationStatus.PRESELECTED)
        db.add(application)
        await db.flush()
        iv = Interview(
            application_id=application.id, offer_version_id=ver.id, interview_type=InterviewType.TECHNICAL,
            location_or_link="Meet", candidate_instructions="Join", scheduled_by=rec.id,
        )
        db.add(iv)
        await db.flush()
        db.add(Evaluation(interview_id=iv.id, evaluator_id=op_eval.id, offer_version_id=ver.id))
        await db.commit()

    resp = await client.get(f"/api/v1/applications/{application.id}", headers=_auth(op_eval))
    assert resp.status_code == 403
    assert resp.json()["code"] == "OFFER_CLOSED_ACCESS_REVOKED"


@pytest.mark.asyncio
async def test_mandatory_purged_application_returns_410(async_client):
    client, sf = async_client
    async with sf() as db:
        drh = await _seed_user(db, Role.DRH)
        mgr = await _seed_user(db, Role.MANAGER)
        rec = await _seed_user(db, Role.RECRUITER)
        req = RecruitmentRequest(
            requester_id=mgr.id, department="IT", title="QA", reason=RequestReason.CREATION,
            locations=["Alger"], headcount=1, missions="Test", must_have_skills=["Pytest"],
        )
        db.add(req)
        await db.flush()
        offer = JobOffer(request_id=req.id, recruiter_id=rec.id, status=OfferStatus.OPEN)
        db.add(offer)
        await db.flush()
        cand = Candidate(email=f"p-{uuid4().hex[:6]}@x.dz", full_name="Purged")
        db.add(cand)
        await db.flush()
        application = Application(offer_id=offer.id, candidate_id=cand.id, is_purged=True)
        db.add(application)
        await db.flush()
        doc = Document(application_id=application.id, doc_type=DocumentType.CV, is_purged=True)
        db.add(doc)
        await db.commit()

    resp_app = await client.get(f"/api/v1/applications/{application.id}", headers=_auth(drh))
    assert resp_app.status_code == 410
    assert resp_app.json()["code"] == "RESOURCE_PURGED"

    resp_doc = await client.get(f"/api/v1/documents/{doc.id}/download", headers=_auth(drh))
    assert resp_doc.status_code == 410
    assert resp_doc.json()["code"] == "RESOURCE_PURGED"


@pytest.mark.asyncio
async def test_mandatory_slot_double_booking_returns_409(async_client):
    client, sf = async_client
    start = datetime.now(UTC) + timedelta(days=3)
    end = start + timedelta(hours=1)
    slot_id = str(uuid4())
    async with sf() as db:
        mgr = await _seed_user(db, Role.MANAGER)
        rec = await _seed_user(db, Role.RECRUITER)
        ie = await _seed_user(db, Role.INTERNAL_EVALUATOR)
        op_eval = await _seed_user(db, Role.OPERATIONAL_EVALUATOR)
        req = RecruitmentRequest(
            requester_id=mgr.id, department="IT", title="Dev", reason=RequestReason.CREATION,
            locations=["Alger"], headcount=1, missions="Code", must_have_skills=["Go"],
        )
        db.add(req)
        await db.flush()
        offer = JobOffer(request_id=req.id, recruiter_id=rec.id, status=OfferStatus.OPEN)
        db.add(offer)
        await db.flush()
        ver = JobOfferVersion(
            offer_id=offer.id, version_number="v1.0", title="Dev", description="d",
            locations=["Alger"], qualifications="Go", conditions="CDI", is_frozen=True, created_by=rec.id,
        )
        db.add(ver)
        await db.flush()
        offer.current_version_id = ver.id

        # Evaluator already has a CONFIRMED interview at [start, end]
        cand1 = Candidate(email=f"c1-{uuid4().hex[:6]}@x.dz", full_name="Cand 1")
        cand2 = Candidate(email=f"c2-{uuid4().hex[:6]}@x.dz", full_name="Cand 2")
        db.add_all([cand1, cand2])
        await db.flush()
        app1 = Application(offer_id=offer.id, candidate_id=cand1.id, status=ApplicationStatus.INTERVIEW_SCHEDULED)
        app2 = Application(offer_id=offer.id, candidate_id=cand2.id, status=ApplicationStatus.PRESELECTED)
        db.add_all([app1, app2])
        await db.flush()
        iv1 = Interview(
            application_id=app1.id, offer_version_id=ver.id, interview_type=InterviewType.TECHNICAL,
            start_at=start, end_at=end, status=InterviewStatus.CONFIRMED,
            location_or_link="Meet", candidate_instructions="Join", scheduled_by=ie.id,
        )
        iv2 = Interview(
            application_id=app2.id, offer_version_id=ver.id, interview_type=InterviewType.TECHNICAL,
            proposed_slots=[{"slot_id": slot_id, "start_at": start.isoformat(), "end_at": end.isoformat()}],
            status=InterviewStatus.PROPOSED, location_or_link="Meet",
            candidate_instructions="Join", scheduled_by=ie.id,
        )
        db.add_all([iv1, iv2])
        await db.flush()
        db.add_all([
            Evaluation(interview_id=iv1.id, evaluator_id=op_eval.id, offer_version_id=ver.id),
            Evaluation(interview_id=iv2.id, evaluator_id=op_eval.id, offer_version_id=ver.id),
        ])
        await db.commit()

    token = create_magic_token(cand2.id, app2.id)
    resp = await client.post(
        f"/api/v1/candidate/magic/{token}/select-slot",
        json={"interview_id": str(iv2.id), "slot_id": slot_id},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "SLOT_UNAVAILABLE"


@pytest.mark.asyncio
async def test_calendly_webhook_signature_and_idempotency(async_client):
    client, _ = async_client
    settings = get_settings()
    settings.calendly_webhook_signing_key = "test-webhook-signing-key-123456"
    body = json.dumps({"event": "invitee.created", "payload": {"uri": "https://api.calendly.com/inv/1"}}).encode()
    ts = "1700000000"
    sig = hmac.new(
        settings.calendly_webhook_signing_key.encode(),
        f"{ts}.".encode() + body,
        hashlib.sha256,
    ).hexdigest()

    bad = await client.post("/api/v1/webhooks/calendly", content=body, headers={"Calendly-Webhook-Signature": "t=1,v1=bad"})
    assert bad.status_code == 401

    ok1 = await client.post(
        "/api/v1/webhooks/calendly",
        content=body,
        headers={"Calendly-Webhook-Signature": f"t={ts},v1={sig}"},
    )
    assert ok1.status_code == 200
    ok2 = await client.post(
        "/api/v1/webhooks/calendly",
        content=body,
        headers={"Calendly-Webhook-Signature": f"t={ts},v1={sig}"},
    )
    assert ok2.status_code == 200
    assert ok2.json()["status"] == "IGNORED"


@pytest.mark.asyncio
async def test_internal_evaluator_can_store_questions_for_scheduled_interview(async_client):
    client, sf = async_client
    async with sf() as db:
        mgr = await _seed_user(db, Role.MANAGER)
        rec = await _seed_user(db, Role.RECRUITER)
        ie = await _seed_user(db, Role.INTERNAL_EVALUATOR)
        other_ie = await _seed_user(db, Role.INTERNAL_EVALUATOR)
        op_eval = await _seed_user(db, Role.OPERATIONAL_EVALUATOR, skills=["Python"])
        req = RecruitmentRequest(
            requester_id=mgr.id, department="IT", title="Backend Dev", reason=RequestReason.CREATION,
            locations=["Alger"], headcount=1, missions="Build APIs", must_have_skills=["Python"],
        )
        db.add(req)
        await db.flush()
        offer = JobOffer(request_id=req.id, recruiter_id=rec.id, status=OfferStatus.OPEN)
        db.add(offer)
        await db.flush()
        ver = JobOfferVersion(
            offer_id=offer.id, version_number="v1.0", title="Backend Dev", description="d",
            locations=["Alger"], qualifications="Python", conditions="CDI", is_frozen=True, created_by=rec.id,
        )
        db.add(ver)
        await db.flush()
        offer.current_version_id = ver.id
        cand = Candidate(email=f"c-{uuid4().hex[:6]}@x.dz", full_name="Cand Questions")
        db.add(cand)
        await db.flush()
        application = Application(offer_id=offer.id, candidate_id=cand.id, status=ApplicationStatus.PRESELECTED)
        db.add(application)
        await db.flush()
        iv = Interview(
            application_id=application.id, offer_version_id=ver.id, interview_type=InterviewType.TECHNICAL,
            status=InterviewStatus.PROPOSED, location_or_link="Meet", candidate_instructions="Join",
            scheduled_by=ie.id,
        )
        db.add(iv)
        await db.flush()
        ev = Evaluation(interview_id=iv.id, evaluator_id=op_eval.id, offer_version_id=ver.id)
        db.add(ev)
        await db.commit()
        iv_id, ev_id = iv.id, ev.id

    questions = [{"skill": "Python", "question": "Explain asyncio.", "rationale": "Concurrency"}]
    resp = await client.post(
        f"/api/v1/ai-tools/interviews/{iv_id}/suggested-questions",
        headers=_auth(ie),
        json={"questions": questions},
    )
    assert resp.status_code == 200
    async with sf() as db:
        ev = await db.get(Evaluation, ev_id)
        assert ev.ai_suggested_questions == questions

    forbidden = await client.post(
        f"/api/v1/ai-tools/interviews/{iv_id}/suggested-questions",
        headers=_auth(other_ie),
        json={"questions": questions},
    )
    assert forbidden.status_code == 403


async def _seed_rag_offer(
    session: AsyncSession,
    manager: User,
    recruiter: User,
    content: str,
    *,
    closed: bool = False,
    purged: bool = False,
):
    suffix = uuid4().hex[:8]
    req = RecruitmentRequest(
        requester_id=manager.id, department="IT", title=f"RAG {suffix}", reason=RequestReason.CREATION,
        locations=["Alger"], headcount=1, missions="Search", must_have_skills=["SQL"],
    )
    session.add(req)
    await session.flush()
    offer = JobOffer(
        request_id=req.id,
        recruiter_id=recruiter.id,
        status=OfferStatus.CLOSED if closed else OfferStatus.OPEN,
    )
    session.add(offer)
    await session.flush()
    ver = JobOfferVersion(
        offer_id=offer.id, version_number="v1.0", title=f"RAG {suffix}", description="d",
        locations=["Alger"], qualifications="SQL", conditions="CDI", is_frozen=True, created_by=recruiter.id,
    )
    session.add(ver)
    await session.flush()
    offer.current_version_id = ver.id
    cand = Candidate(email=f"rag-{suffix}@x.dz", full_name=f"Cand {suffix}")
    session.add(cand)
    await session.flush()
    application = Application(
        offer_id=offer.id,
        candidate_id=cand.id,
        status=ApplicationStatus.PRESELECTED,
        is_purged=purged,
    )
    session.add(application)
    await session.flush()
    doc = Document(
        application_id=application.id,
        doc_type=DocumentType.CV,
        filename=None if purged else f"cv-{suffix}.txt",
        storage_path=None if purged else f"/tmp/cv-{suffix}.txt",
        mime_type=None if purged else "text/plain",
        extracted_text=None if purged else content,
        is_purged=purged,
    )
    session.add(doc)
    await session.flush()
    dim = get_settings().embedding_dim
    session.add(DocumentChunk(
        document_id=doc.id,
        section="EXPERIENCE",
        page=1,
        content=content,
        embedding=[1.0] + [0.0] * (dim - 1),
    ))
    await session.flush()
    return offer, application


@pytest.mark.asyncio
async def test_rag_search_enforces_scope_retention_and_offer_status(async_client):
    client, sf = async_client
    async with sf() as db:
        mgr = await _seed_user(db, Role.MANAGER)
        rec = await _seed_user(db, Role.RECRUITER)
        op_eval = await _seed_user(db, Role.OPERATIONAL_EVALUATOR, skills=["SQL"])
        offer_a, app_a = await _seed_rag_offer(db, mgr, rec, "Experience bancaire SQL Power BI")
        offer_b, app_b = await _seed_rag_offer(db, mgr, rec, "Experience retail Python")
        offer_c, app_c = await _seed_rag_offer(db, mgr, rec, "Experience purgee", purged=True)
        version_a = await db.get(JobOfferVersion, offer_a.current_version_id)
        interview = Interview(
            application_id=app_a.id,
            offer_version_id=version_a.id,
            interview_type=InterviewType.TECHNICAL,
            location_or_link="Meet",
            candidate_instructions="Join",
            scheduled_by=mgr.id,
        )
        db.add(interview)
        await db.flush()
        db.add(Evaluation(interview_id=interview.id, evaluator_id=op_eval.id, offer_version_id=version_a.id))
        await db.commit()
        vector = [1.0] + [0.0] * (get_settings().embedding_dim - 1)
        offer_a_id, offer_b_id = str(offer_a.id), str(offer_b.id)
        app_a_id, app_b_id, app_c_id = str(app_a.id), str(app_b.id), str(app_c.id)

    cross = await client.post(
        "/api/v1/ai-tools/rag/search",
        headers=_auth(op_eval),
        json={"query_embedding": vector, "offer_id": offer_b_id, "top_k": 8},
    )
    assert cross.status_code == 200
    assert cross.json() == []

    scoped = await client.post(
        "/api/v1/ai-tools/rag/search",
        headers=_auth(op_eval),
        json={"query_embedding": vector, "top_k": 8},
    )
    assert scoped.status_code == 200
    assert {hit["application_id"] for hit in scoped.json()} == {app_a_id}

    recruiter_view = await client.post(
        "/api/v1/ai-tools/rag/search",
        headers=_auth(rec),
        json={"query_embedding": vector, "top_k": 8},
    )
    assert recruiter_view.status_code == 200
    assert {hit["application_id"] for hit in recruiter_view.json()} == {app_a_id, app_b_id}
    assert app_c_id not in {hit["application_id"] for hit in recruiter_view.json()}

    async with sf() as db:
        offer = await db.get(JobOffer, offer_a.id)
        offer.status = OfferStatus.CLOSED
        await db.commit()

    closed = await client.post(
        "/api/v1/ai-tools/rag/search",
        headers=_auth(rec),
        json={"query_embedding": vector, "offer_id": offer_a_id, "top_k": 8},
    )
    assert closed.status_code == 200
    assert closed.json() == []


def test_pkce_pair_generation():
    v, c = generate_pkce_pair()
    assert len(v) >= 43 and c != v


@pytest.mark.asyncio
async def test_candidate_magic_link_uploads_private_document(async_client, monkeypatch):
    class MemoryS3:
        def __init__(self):
            self.objects = {}

        def put_object(self, *, Bucket, Key, Body, **_):
            self.objects[(Bucket, Key)] = Body

        def get_object(self, *, Bucket, Key):
            return {"Body": BytesIO(self.objects[(Bucket, Key)])}

    client, sf = async_client
    storage = MemoryS3()
    monkeypatch.setattr(object_storage, "get_s3_client", lambda: storage)
    monkeypatch.setattr(object_storage, "get_documents_bucket", lambda: "candidate-documents")

    async with sf() as db:
        manager = await _seed_user(db, Role.MANAGER)
        recruiter = await _seed_user(db, Role.RECRUITER)
        drh = await _seed_user(db, Role.DRH)
        req = RecruitmentRequest(
            requester_id=manager.id,
            department="IT",
            title="Backend Dev",
            reason=RequestReason.CREATION,
            locations=["Alger"],
            headcount=1,
            missions="Build APIs",
            must_have_skills=["Python"],
        )
        db.add(req)
        await db.flush()
        offer = JobOffer(request_id=req.id, recruiter_id=recruiter.id, status=OfferStatus.OPEN)
        db.add(offer)
        await db.flush()
        candidate = Candidate(email=f"upload-{uuid4().hex[:8]}@example.com", full_name="Upload Candidate")
        db.add(candidate)
        await db.flush()
        application = Application(offer_id=offer.id, candidate_id=candidate.id)
        db.add(application)
        await db.commit()
        token = create_magic_token(candidate.id, application.id)
        drh_headers = _auth(drh)

    uploaded = await client.post(
        f"/api/v1/candidate/magic/{token}/documents",
        data={"doc_type": "CV"},
        files={"file": ("resume.pdf", b"%PDF-1.7\ncandidate resume", "application/pdf")},
    )
    assert uploaded.status_code == 201
    assert uploaded.json()["doc_type"] == "CV"
    assert uploaded.json()["filename"] == "resume.pdf"
    document_id = uploaded.json()["id"]

    downloaded = await client.get(f"/api/v1/documents/{document_id}/download", headers=drh_headers)
    assert downloaded.status_code == 200
    assert downloaded.content == b"%PDF-1.7\ncandidate resume"

    invalid = await client.post(
        f"/api/v1/candidate/magic/{token}/documents",
        data={"doc_type": "CV"},
        files={"file": ("resume.pdf", b"not a PDF", "application/pdf")},
    )
    assert invalid.status_code == 422
