"""Endpoints 41-45: AI tools (always under authenticated user JWT)."""
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import EvaluationStatus, InterviewStatus, OfferStatus, Role
from app.core.errors import AppError, ErrorCode
from app.core.security import (
    create_confirmation_token,
    create_magic_token,
    get_current_user,
    require_roles,
    verify_confirmation_token,
)
from app.db.session import get_session
from app.models.tables import (
    Application,
    AuditLog,
    Candidate,
    Document,
    DocumentChunk,
    Evaluation,
    Interview,
    JobOffer,
    RecruitmentRequest,
    User,
)
from app.schemas import interview as iv_s
from app.schemas import system as sy
from app.schemas.common import Slot, TimeRange
from app.services.audit import write_audit_log
from app.services.notifications import create_notification, send_candidate_email
from app.services.scheduling import compute_free_slots

router = APIRouter(prefix="/ai-tools", tags=["ai-tools"])


@router.post("/chunks/upsert", response_model=sy.ChunkUpsertOut)
async def upsert_chunks(
    payload: sy.ChunkUpsertIn,
    user: User = Depends(require_roles(Role.RECRUITER, Role.DRH, Role.ADMIN)),
    db: AsyncSession = Depends(get_session),
):
    row = (
        await db.execute(
            select(Document, Application, JobOffer)
            .join(Application, Application.id == Document.application_id)
            .join(JobOffer, JobOffer.id == Application.offer_id)
            .where(Document.id == payload.document_id)
        )
    ).first()
    if not row:
        raise AppError(ErrorCode.NOT_FOUND)
    doc, app, offer = row
    if doc.is_purged or app.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    if user.role == Role.RECRUITER and offer.recruiter_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)

    dim = get_settings().embedding_dim
    for ch in payload.chunks:
        if len(ch.embedding) != dim:
            raise AppError(ErrorCode.VALIDATION_ERROR, f"Embedding length must be {dim}")

    await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
    for ch in payload.chunks:
        db.add(DocumentChunk(
            document_id=doc.id,
            section=ch.section,
            page=ch.page,
            content=ch.content,
            embedding=ch.embedding,
        ))
    await db.commit()
    return sy.ChunkUpsertOut(document_id=doc.id, upserted=len(payload.chunks))


@router.post("/rag/search", response_model=list[sy.RagHit])
async def rag_search(
    payload: sy.RagSearchIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    if len(payload.query_embedding) != get_settings().embedding_dim:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"query_embedding length must be {get_settings().embedding_dim}")

    dist_expr = DocumentChunk.embedding.cosine_distance(payload.query_embedding).label("distance")
    stmt = (
        select(DocumentChunk, Document.id, Application.id, JobOffer.id, dist_expr)
        .join(Document, Document.id == DocumentChunk.document_id)
        .join(Application, Application.id == Document.application_id)
        .join(JobOffer, JobOffer.id == Application.offer_id)
        .where(
            JobOffer.status == OfferStatus.OPEN,
            Application.is_purged.is_(False),
            Document.is_purged.is_(False),
        )
    )
    if payload.offer_id is not None:
        stmt = stmt.where(JobOffer.id == payload.offer_id)

    if user.role == Role.RECRUITER:
        stmt = stmt.where(JobOffer.recruiter_id == user.id)
    elif user.role == Role.MANAGER:
        stmt = stmt.join(RecruitmentRequest, RecruitmentRequest.id == JobOffer.request_id)
        if user.department:
            stmt = stmt.where(RecruitmentRequest.department == user.department)
    elif user.role == Role.OPERATIONAL_EVALUATOR:
        stmt = stmt.where(
            Application.id.in_(
                select(Interview.application_id)
                .join(Evaluation, Evaluation.interview_id == Interview.id)
                .where(Evaluation.evaluator_id == user.id)
            )
        )
    elif user.role not in (Role.DRH, Role.ADMIN, Role.INTERNAL_EVALUATOR):
        raise AppError(ErrorCode.FORBIDDEN)

    rows = (await db.execute(stmt.order_by(dist_expr.asc()).limit(payload.top_k))).all()
    return [
        sy.RagHit(
            chunk_id=chunk.id,
            document_id=doc_id,
            application_id=app_id,
            offer_id=offer_id,
            section=chunk.section,
            page=chunk.page,
            content=chunk.content,
            distance=float(distance),
        )
        for chunk, doc_id, app_id, offer_id, distance in rows
    ]


@router.post("/scheduling/propose", response_model=sy.SchedulingProposeOut)
async def scheduling_propose(
    payload: sy.SchedulingProposeIn,
    user: User = Depends(require_roles(Role.INTERNAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    evaluators = (
        await db.scalars(
            select(User).where(User.role == Role.OPERATIONAL_EVALUATOR, User.is_active.is_(True))
        )
    ).all()
    req_skills = set(payload.required_skills)
    matched = [e for e in evaluators if not req_skills or req_skills.issubset(set(e.skills or []))]
    if not matched:
        matched = list(evaluators[:2])

    proposals: list[sy.Proposal] = []
    unschedulable: list[UUID] = []

    for app_id in payload.application_ids:
        if not matched:
            unschedulable.append(app_id)
            continue
        eval_ids = [e.id for e in matched[:2]]
        slots = await compute_free_slots(db, eval_ids, payload.date_from, payload.date_to, payload.duration_min, limit=5)
        if len(slots) < 3:
            unschedulable.append(app_id)
            continue
        proposals.append(sy.Proposal(
            application_id=app_id,
            evaluator_ids=eval_ids,
            proposed_slots=[TimeRange(start_at=s.start_at, end_at=s.end_at) for s in slots[:5]],
            is_fallback=all(s.source == "DOXA" for s in slots),
        ))

    token, expires_at = create_confirmation_token(user.id, payload.application_ids)
    return sy.SchedulingProposeOut(
        proposals=proposals,
        unschedulable_application_ids=unschedulable,
        confirmation_token=token,
        expires_at=expires_at,
    )


@router.post("/scheduling/commit", response_model=sy.SchedulingCommitOut, status_code=201)
async def scheduling_commit(
    payload: sy.SchedulingCommitIn,
    user: User = Depends(require_roles(Role.INTERNAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    claims = verify_confirmation_token(payload.confirmation_token, user.id)
    jti = claims["jti"]
    already_used = await db.scalar(
        select(AuditLog.id).where(
            AuditLog.action == "AI_SCHEDULING_COMMIT",
            AuditLog.meta["confirmation_jti"].astext == jti,
        )
    )
    if already_used:
        raise AppError(ErrorCode.CONFIRMATION_TOKEN_INVALID, "Confirmation token already consumed")

    created_out: list[iv_s.InterviewOut] = []
    for item in payload.proposals:
        app = await db.scalar(select(Application).where(Application.id == item.application_id))
        if not app or app.is_purged:
            raise AppError(ErrorCode.NOT_FOUND)
        offer = await db.scalar(select(JobOffer).where(JobOffer.id == app.offer_id))
        if not offer or offer.status == OfferStatus.CLOSED or not offer.current_version_id:
            raise AppError(ErrorCode.OFFER_CLOSED)

        slots_json = [
            {"slot_id": str(uuid4()), "start_at": s.start_at.isoformat(), "end_at": s.end_at.isoformat()}
            for s in item.proposed_slots
        ]
        iv = Interview(
            application_id=app.id,
            offer_version_id=offer.current_version_id,
            interview_type=item.interview_type,
            proposed_slots=slots_json,
            location_or_link=item.location_or_link,
            candidate_instructions=item.candidate_instructions,
            status=InterviewStatus.PROPOSED,
            scheduled_by=user.id,
        )
        db.add(iv)
        await db.flush()

        eval_outs = []
        for assign in item.evaluator_assignments:
            ev = Evaluation(
                interview_id=iv.id,
                evaluator_id=assign.evaluator_id,
                offer_version_id=offer.current_version_id,
                assigned_skills=assign.assigned_skills,
                status=EvaluationStatus.ASSIGNED,
            )
            db.add(ev)
            eval_outs.append(iv_s.AssignmentOut(
                evaluator_id=assign.evaluator_id,
                assigned_skills=assign.assigned_skills,
                status=EvaluationStatus.ASSIGNED,
            ))
            await create_notification(
                db,
                user_id=assign.evaluator_id,
                type="AI_INTERVIEW_ASSIGNED",
                title="AI-assisted interview proposed",
                body="You have been assigned to a proposed interview.",
                entity_type="interview",
                entity_id=iv.id,
            )

        await write_audit_log(
            db,
            actor_id=user.id,
            actor_role=user.role.value,
            action="AI_SCHEDULING_COMMIT",
            entity_type="interview",
            entity_id=iv.id,
            offer_id=offer.id,
            application_id=app.id,
            meta={"confirmation_jti": jti, "assisted_by_ai": True},
        )
        cand = await db.scalar(select(Candidate).where(Candidate.id == app.candidate_id))
        if cand:
            magic_url = f"{get_settings().frontend_url}/c/{create_magic_token(cand.id, app.id)}"
            send_candidate_email(
                cand.email,
                "Doxa — Choose Your Interview Slot",
                f"Hello {cand.full_name},\n\nPlease select your interview slot: {magic_url}\n",
            )
        created_out.append(iv_s.InterviewOut(
            id=iv.id,
            application_id=iv.application_id,
            offer_version_id=iv.offer_version_id,
            interview_type=iv.interview_type,
            status=iv.status,
            start_at=iv.start_at,
            end_at=iv.end_at,
            proposed_slots=[Slot.model_validate(s) for s in slots_json],
            candidate_constraint_text=iv.candidate_constraint_text,
            location_or_link=iv.location_or_link,
            candidate_instructions=iv.candidate_instructions,
            rescheduled_from_id=iv.rescheduled_from_id,
            evaluators=eval_outs,
        ))

    await db.commit()
    return sy.SchedulingCommitOut(interviews=created_out)


@router.post("/interviews/{id}/suggested-questions", response_model=iv_s.InterviewOut)
async def save_suggested_questions(
    id: UUID,
    payload: sy.SuggestedQuestionsIn,
    user: User = Depends(require_roles(Role.OPERATIONAL_EVALUATOR, Role.INTERNAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    iv = await db.scalar(select(Interview).where(Interview.id == id))
    if not iv:
        raise AppError(ErrorCode.NOT_FOUND)
    evals = list(
        (await db.scalars(select(Evaluation).where(Evaluation.interview_id == iv.id))).all()
    )
    targets = [ev for ev in evals if ev.evaluator_id == user.id]
    if not targets and user.role == Role.INTERNAL_EVALUATOR and iv.scheduled_by == user.id:
        op_ids = set(
            (
                await db.scalars(
                    select(User.id).where(
                        User.id.in_([ev.evaluator_id for ev in evals]),
                        User.role == Role.OPERATIONAL_EVALUATOR,
                    )
                )
            ).all()
        )
        targets = [ev for ev in evals if ev.evaluator_id in op_ids]
    if not targets:
        raise AppError(ErrorCode.FORBIDDEN, "Suggested questions can only be stored on your own evaluation assignment")

    for ev in targets:
        ev.ai_suggested_questions = [q.model_dump() for q in payload.questions]
    await db.commit()
    await db.refresh(iv)

    evals = (await db.scalars(select(Evaluation).where(Evaluation.interview_id == iv.id))).all()
    return iv_s.InterviewOut(
        id=iv.id,
        application_id=iv.application_id,
        offer_version_id=iv.offer_version_id,
        interview_type=iv.interview_type,
        status=iv.status,
        start_at=iv.start_at,
        end_at=iv.end_at,
        proposed_slots=[Slot.model_validate(s) for s in (iv.proposed_slots or [])],
        candidate_constraint_text=iv.candidate_constraint_text,
        location_or_link=iv.location_or_link,
        candidate_instructions=iv.candidate_instructions,
        rescheduled_from_id=iv.rescheduled_from_id,
        evaluators=[
            iv_s.AssignmentOut(evaluator_id=e.evaluator_id, assigned_skills=e.assigned_skills, status=e.status)
            for e in evals
        ],
    )
