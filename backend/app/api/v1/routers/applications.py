"""Endpoints 19-25: Applications, preselection, manager opinion & documents."""
from pathlib import Path
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response  # type: ignore[import-not-found]
from fastapi.responses import FileResponse  # type: ignore[import-not-found]
from sqlalchemy import func, or_, select  # type: ignore[import-not-found]
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore[import-not-found]

from app.core.config import get_settings
from app.core.enums import ApplicationStatus, OfferStatus, Role
from app.core.errors import AppError, ErrorCode
from app.core.security import create_magic_token, get_current_user, require_roles
from app.db.session import get_session
from app.models.tables import (
    Application,
    Candidate,
    Document,
    Evaluation,
    EvaluationScore,
    Interview,
    JobOffer,
    RecruitmentRequest,
    User,
)
from app.schemas import application as ap
from app.schemas import decision as de
from app.schemas import interview as iv_s
from app.schemas.common import Page, Slot
from app.services.audit import write_audit_log
from app.services.notifications import create_notification, send_candidate_email
from app.services.object_storage import is_object_storage_uri, read_document_object
from app.services.rbac import assert_application_read_access, assert_offer_read_access

router = APIRouter(tags=["applications"])


def _app_to_out(app: Application, cand: Candidate) -> ap.ApplicationOut:
    return ap.ApplicationOut(
        id=app.id,
        offer_id=app.offer_id,
        candidate=ap.CandidateOut.model_validate(cand),
        status=app.status,
        created_at=app.created_at,
        evaluated_at=app.evaluated_at,
        retention_expires_at=app.retention_expires_at,
        transmitted_at=app.transmitted_at,
        final_outcome=app.final_outcome.value if app.final_outcome else None,
    )


async def _query_applications(
    db: AsyncSession,
    user: User,
    *,
    offer_id: UUID | None,
    status: ApplicationStatus | None,
    q: str | None,
    sort: str,
    order: str,
    page: int,
    size: int,
) -> Page[ap.ApplicationOut]:
    stmt = (
        select(Application, Candidate)
        .join(Candidate, Candidate.id == Application.candidate_id)
        .join(JobOffer, JobOffer.id == Application.offer_id)
        .where(Application.is_purged.is_(False))
    )
    if offer_id is not None:
        stmt = stmt.where(Application.offer_id == offer_id)
    if user.role == Role.RECRUITER:
        stmt = stmt.where(JobOffer.recruiter_id == user.id)
    elif user.role == Role.MANAGER:
        stmt = stmt.join(RecruitmentRequest, RecruitmentRequest.id == JobOffer.request_id)
        if user.department:
            stmt = stmt.where(RecruitmentRequest.department == user.department)
        stmt = stmt.where(Application.status != ApplicationStatus.RECEIVED)
    elif user.role == Role.OPERATIONAL_EVALUATOR:
        stmt = stmt.where(JobOffer.status != OfferStatus.CLOSED).where(
            Application.id.in_(
                select(Interview.application_id)
                .join(Evaluation, Evaluation.interview_id == Interview.id)
                .where(Evaluation.evaluator_id == user.id)
            )
        )
    elif user.role not in (Role.DRH, Role.ADMIN, Role.INTERNAL_EVALUATOR):
        raise AppError(ErrorCode.FORBIDDEN)

    if status is not None:
        stmt = stmt.where(Application.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Candidate.full_name.ilike(like), Candidate.email.ilike(like)))

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    sort_col = Application.status if sort == "status" else Application.created_at
    stmt = stmt.order_by(sort_col.asc() if order == "asc" else sort_col.desc())
    rows = (await db.execute(stmt.offset((page - 1) * size).limit(size))).all()
    items = [_app_to_out(app, cand) for app, cand in rows]
    return Page[ap.ApplicationOut](items=items, total=total, page=page, size=size)


@router.get("/offers/{id}/applications", response_model=Page[ap.ApplicationOut])
async def list_offer_applications(
    id: UUID,
    status: ApplicationStatus | None = None,
    q: str | None = None,
    sort: str = "created_at",
    order: str = "desc",
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_offer_read_access(db, user, offer)
    return await _query_applications(db, user, offer_id=id, status=status, q=q, sort=sort, order=order, page=page, size=size)


@router.get("/applications", response_model=Page[ap.ApplicationOut])
async def list_applications(
    status: ApplicationStatus | None = None,
    q: str | None = None,
    sort: str = "created_at",
    order: str = "desc",
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    return await _query_applications(db, user, offer_id=None, status=status, q=q, sort=sort, order=order, page=page, size=size)


@router.get("/applications/{id}", response_model=ap.ApplicationDetailOut)
async def get_application(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    row = (
        await db.execute(
            select(Application, Candidate)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .where(Application.id == id)
        )
    ).first()
    if not row:
        raise AppError(ErrorCode.NOT_FOUND)
    app, cand = row
    await assert_application_read_access(db, user, app)

    docs = (await db.scalars(select(Document).where(Document.application_id == app.id))).all()
    interviews = (await db.scalars(select(Interview).where(Interview.application_id == app.id))).all()

    eval_stmt = (
        select(Evaluation)
        .join(Interview, Interview.id == Evaluation.interview_id)
        .where(Interview.application_id == app.id)
    )
    if user.role == Role.OPERATIONAL_EVALUATOR:
        eval_stmt = eval_stmt.where(Evaluation.evaluator_id == user.id)
    evals = (await db.scalars(eval_stmt)).all()

    evals_by_iv: dict[UUID, list[iv_s.AssignmentOut]] = {}
    for ev in evals:
        evals_by_iv.setdefault(ev.interview_id, []).append(
            iv_s.AssignmentOut(evaluator_id=ev.evaluator_id, assigned_skills=ev.assigned_skills, status=ev.status)
        )

    iv_outs = [
        iv_s.InterviewOut(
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
            evaluators=evals_by_iv.get(iv.id, []),
            calendar_provider=iv.calendar_provider,
            provider_event_uri=iv.provider_event_uri,
            provider_invitee_uri=iv.provider_invitee_uri,
            provider_cancel_url=iv.provider_cancel_url,
            provider_reschedule_url=iv.provider_reschedule_url,
            provider_booking_status=iv.provider_booking_status,
        )
        for iv in interviews
    ]

    ev_outs = []
    for ev in evals:
        scores = (await db.scalars(select(EvaluationScore).where(EvaluationScore.evaluation_id == ev.id))).all()
        ev_outs.append(
            de.EvaluationOut(
                id=ev.id,
                interview_id=ev.interview_id,
                evaluator_id=ev.evaluator_id,
                offer_version_id=ev.offer_version_id,
                assigned_skills=ev.assigned_skills,
                status=ev.status,
                ai_suggested_questions=[iv_s.SuggestedQuestion.model_validate(q) for q in (ev.ai_suggested_questions or [])],
                overall_comment=ev.overall_comment,
                recommendation=ev.recommendation,
                submitted_at=ev.submitted_at,
                scores=[de.ScoreOut.model_validate(s) for s in scores],
            )
        )

    final_dec = de.FinalDecisionOut(
        application_id=app.id,
        drh_vote=app.drh_vote,
        drh_comment=app.drh_comment,
        drh_voted_at=app.drh_voted_at,
        manager_vote=app.manager_vote,
        manager_comment=app.manager_comment,
        manager_voted_at=app.manager_voted_at,
        final_outcome=app.final_outcome,
        decision_recorded_by=app.decision_recorded_by,
        decision_recorded_at=app.decision_recorded_at,
    )

    return ap.ApplicationDetailOut(
        **_app_to_out(app, cand).model_dump(),
        preselection_reason=app.preselection_reason,
        manager_opinion=app.manager_opinion,
        manager_stance=app.manager_stance,
        documents=[ap.DocumentOut.model_validate(d) for d in docs],
        interviews=iv_outs,
        evaluations=ev_outs,
        final_decision=final_dec,
    )


@router.post("/applications/{id}/preselect", response_model=ap.ApplicationOut)
async def preselect_application(
    id: UUID,
    payload: ap.PreselectIn,
    user: User = Depends(require_roles(Role.RECRUITER)),
    db: AsyncSession = Depends(get_session),
):
    row = (
        await db.execute(
            select(Application, Candidate, JobOffer)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .join(JobOffer, JobOffer.id == Application.offer_id)
            .where(Application.id == id)
        )
    ).first()
    if not row:
        raise AppError(ErrorCode.NOT_FOUND)
    app, cand, offer = row
    if app.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    if offer.recruiter_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)
    if offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED)
    if app.status != ApplicationStatus.RECEIVED:
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION)

    app.status = ApplicationStatus(payload.decision)
    app.preselection_reason = payload.reason
    app.preselected_by = user.id

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action=f"APPLICATION_{payload.decision}",
        entity_type="application",
        entity_id=app.id,
        offer_id=offer.id,
        application_id=app.id,
        reason=payload.reason,
    )
    if payload.ask_manager:
        req = await db.scalar(select(RecruitmentRequest).where(RecruitmentRequest.id == offer.request_id))
        if req:
            await create_notification(
                db,
                user_id=req.requester_id,
                type="MANAGER_OPINION_REQUESTED",
                title="Manager opinion requested",
                body=f"Recruiter requested your opinion on {cand.full_name}.",
                entity_type="application",
                entity_id=app.id,
            )
    await db.commit()
    await db.refresh(app)

    magic_url = f"{get_settings().frontend_url}/candidate/magic/{create_magic_token(cand.id, app.id)}"
    send_candidate_email(
        cand.email,
        f"Doxa — Application {payload.decision}",
        f"Hello {cand.full_name},\n\nYour application status has been updated to {payload.decision}.\n"
        f"Track your progress: {magic_url}\n",
    )
    return _app_to_out(app, cand)


@router.post("/applications/{id}/manager-opinion", response_model=ap.ApplicationOut)
async def manager_opinion(
    id: UUID,
    payload: ap.ManagerOpinionIn,
    user: User = Depends(require_roles(Role.MANAGER)),
    db: AsyncSession = Depends(get_session),
):
    row = (
        await db.execute(
            select(Application, Candidate, JobOffer)
            .join(Candidate, Candidate.id == Application.candidate_id)
            .join(JobOffer, JobOffer.id == Application.offer_id)
            .where(Application.id == id)
        )
    ).first()
    if not row:
        raise AppError(ErrorCode.NOT_FOUND)
    app, cand, offer = row
    await assert_application_read_access(db, user, app, offer)

    app.manager_opinion = payload.opinion
    app.manager_stance = payload.stance
    app.manager_opinion_by = user.id

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="MANAGER_OPINION_RECORDED",
        entity_type="application",
        entity_id=app.id,
        offer_id=offer.id,
        application_id=app.id,
        reason=payload.opinion,
        meta={"stance": payload.stance.value},
    )
    await db.commit()
    await db.refresh(app)
    return _app_to_out(app, cand)


@router.get("/documents/{id}/download", tags=["documents"], response_class=FileResponse)
async def download_document(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    doc = await db.scalar(select(Document).where(Document.id == id))
    if not doc:
        raise AppError(ErrorCode.NOT_FOUND)
    if doc.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    app = await db.scalar(select(Application).where(Application.id == doc.application_id))
    if not app:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_application_read_access(db, user, app)
    if not doc.storage_path:
        raise AppError(ErrorCode.NOT_FOUND, "Document file missing on disk")
    if is_object_storage_uri(doc.storage_path):
        content = await read_document_object(doc.storage_path)
        filename = quote(doc.filename or "document")
        return Response(
            content=content,
            media_type=doc.mime_type or "application/octet-stream",
            headers={
                "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
                "Cache-Control": "private, no-store",
            },
        )
    if not Path(doc.storage_path).is_file():
        raise AppError(ErrorCode.NOT_FOUND, "Document file missing on disk")
    return FileResponse(doc.storage_path, media_type=doc.mime_type or "application/octet-stream", filename=doc.filename)


@router.get("/documents/{id}/text", response_model=ap.DocumentTextOut, tags=["documents"])
async def get_document_text(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    doc = await db.scalar(select(Document).where(Document.id == id))
    if not doc:
        raise AppError(ErrorCode.NOT_FOUND)
    if doc.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    app = await db.scalar(select(Application).where(Application.id == doc.application_id))
    if not app:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_application_read_access(db, user, app)
    return ap.DocumentTextOut(
        document_id=doc.id,
        filename=doc.filename or "",
        doc_type=doc.doc_type,
        extracted_text=doc.extracted_text,
    )
