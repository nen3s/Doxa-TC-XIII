"""Endpoints 26-30: Interview scheduling, rescheduling, and evaluator unavailability."""
from datetime import date
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import (
    ApplicationStatus,
    EvaluationStatus,
    InterviewStatus,
    OfferStatus,
    Role,
)
from app.core.errors import AppError, ErrorCode
from app.core.security import create_magic_token, get_current_user, require_roles
from app.db.session import get_session
from app.models.tables import (
    Application,
    AvailabilitySlot,
    Candidate,
    Evaluation,
    Interview,
    JobOffer,
    User,
)
from app.schemas import interview as iv_s
from app.schemas.common import Slot
from app.services.audit import write_audit_log
from app.services.calendly import cancel_provider_event, get_connected_integration
from app.services.notifications import create_notification, send_candidate_email
from app.services.rbac import assert_application_read_access

router = APIRouter(tags=["interviews"])


async def _interview_to_out(db: AsyncSession, iv: Interview) -> iv_s.InterviewOut:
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
        calendar_provider=iv.calendar_provider,
        provider_event_uri=iv.provider_event_uri,
        provider_invitee_uri=iv.provider_invitee_uri,
        provider_cancel_url=iv.provider_cancel_url,
        provider_reschedule_url=iv.provider_reschedule_url,
        provider_booking_status=iv.provider_booking_status,
    )


def _serialize_proposed_slots(ranges) -> list[dict]:
    return [
        {
            "slot_id": str(uuid4()),
            "start_at": r.start_at.isoformat(),
            "end_at": r.end_at.isoformat(),
        }
        for r in ranges
    ]


@router.get("/interviews", response_model=list[iv_s.InterviewOut])
async def list_interviews(
    offer_id: UUID | None = None,
    evaluator_id: UUID | None = None,
    status: InterviewStatus | None = None,
    from_: date | None = Query(None, alias="from"),
    to: date | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    stmt = (
        select(Interview)
        .join(Application, Application.id == Interview.application_id)
        .join(JobOffer, JobOffer.id == Application.offer_id)
        .where(Application.is_purged.is_(False))
    )
    if user.role == Role.OPERATIONAL_EVALUATOR:
        stmt = stmt.where(JobOffer.status != OfferStatus.CLOSED).where(
            Interview.id.in_(select(Evaluation.interview_id).where(Evaluation.evaluator_id == user.id))
        )
    elif user.role == Role.RECRUITER:
        stmt = stmt.where(JobOffer.recruiter_id == user.id)
    if offer_id is not None:
        stmt = stmt.where(Application.offer_id == offer_id)
    if evaluator_id is not None:
        stmt = stmt.where(
            Interview.id.in_(select(Evaluation.interview_id).where(Evaluation.evaluator_id == evaluator_id))
        )
    if status is not None:
        stmt = stmt.where(Interview.status == status)
    if from_ is not None:
        stmt = stmt.where(Interview.start_at >= from_)
    if to is not None:
        stmt = stmt.where(Interview.start_at <= to)

    rows = (await db.scalars(stmt.order_by(Interview.created_at.desc()))).all()
    return [await _interview_to_out(db, iv) for iv in rows]


@router.get("/interviews/{id}", response_model=iv_s.InterviewOut)
async def get_interview(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    iv = await db.scalar(select(Interview).where(Interview.id == id))
    if not iv:
        raise AppError(ErrorCode.NOT_FOUND)
    app = await db.scalar(select(Application).where(Application.id == iv.application_id))
    if not app:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_application_read_access(db, user, app)
    return await _interview_to_out(db, iv)


@router.post("/interviews", response_model=iv_s.InterviewOut, status_code=201)
async def create_interview(
    payload: iv_s.InterviewIn,
    user: User = Depends(require_roles(Role.INTERNAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    app = await db.scalar(select(Application).where(Application.id == payload.application_id))
    if not app:
        raise AppError(ErrorCode.NOT_FOUND)
    if app.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == app.offer_id))
    if not offer or offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED)
    if not offer.current_version_id or not offer.grid_frozen_at:
        raise AppError(ErrorCode.GRID_NOT_FROZEN)

    cand = await db.scalar(select(Candidate).where(Candidate.id == app.candidate_id))
    slots = _serialize_proposed_slots(payload.proposed_slots)

    iv = Interview(
        application_id=app.id,
        offer_version_id=offer.current_version_id,
        interview_type=payload.interview_type,
        proposed_slots=slots,
        location_or_link=payload.location_or_link,
        candidate_instructions=payload.candidate_instructions,
        status=InterviewStatus.PROPOSED,
        scheduled_by=user.id,
    )
    db.add(iv)
    await db.flush()

    for assign in payload.evaluator_assignments:
        db.add(Evaluation(
            interview_id=iv.id,
            evaluator_id=assign.evaluator_id,
            offer_version_id=offer.current_version_id,
            assigned_skills=assign.assigned_skills,
            status=EvaluationStatus.ASSIGNED,
        ))
        await create_notification(
            db,
            user_id=assign.evaluator_id,
            type="INTERVIEW_ASSIGNED",
            title="New interview assignment",
            body=f"You have been assigned to a {payload.interview_type.value} interview.",
            entity_type="interview",
            entity_id=iv.id,
        )

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="INTERVIEW_PROPOSED",
        entity_type="interview",
        entity_id=iv.id,
        offer_id=offer.id,
        application_id=app.id,
    )
    await db.commit()
    await db.refresh(iv)

    if cand:
        magic_url = f"{get_settings().frontend_url}/candidate/magic/{create_magic_token(cand.id, app.id)}"
        send_candidate_email(
            cand.email,
            "Doxa — Choose Your Interview Slot",
            f"Hello {cand.full_name},\n\nPlease select one of the proposed interview slots:\n{magic_url}\n",
        )
    return await _interview_to_out(db, iv)


@router.patch("/interviews/{id}/reschedule", response_model=iv_s.InterviewOut)
async def reschedule_interview(
    id: UUID,
    payload: iv_s.RescheduleIn,
    user: User = Depends(require_roles(Role.INTERNAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    old_iv = await db.scalar(select(Interview).where(Interview.id == id))
    if not old_iv:
        raise AppError(ErrorCode.NOT_FOUND)
    app = await db.scalar(select(Application).where(Application.id == old_iv.application_id))
    if not app or app.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == app.offer_id))
    if not offer or offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED)

    # Cancel Calendly event if linked
    if old_iv.provider_event_uri:
        old_evals = (await db.scalars(select(Evaluation).where(Evaluation.interview_id == old_iv.id))).all()
        for ev in old_evals:
            integ = await get_connected_integration(db, ev.evaluator_id)
            if integ:
                try:
                    await cancel_provider_event(db, integ, old_iv.provider_event_uri, payload.reason)
                except AppError:
                    pass
                break

    old_iv.status = InterviewStatus.RESCHEDULED
    new_iv = Interview(
        application_id=old_iv.application_id,
        offer_version_id=old_iv.offer_version_id,
        interview_type=old_iv.interview_type,
        proposed_slots=_serialize_proposed_slots(payload.proposed_slots),
        location_or_link=payload.location_or_link,
        candidate_instructions=payload.candidate_instructions,
        status=InterviewStatus.PROPOSED,
        scheduled_by=user.id,
        rescheduled_from_id=old_iv.id,
    )
    db.add(new_iv)
    await db.flush()

    old_evals = (await db.scalars(select(Evaluation).where(Evaluation.interview_id == old_iv.id))).all()
    for ev in old_evals:
        db.add(Evaluation(
            interview_id=new_iv.id,
            evaluator_id=ev.evaluator_id,
            offer_version_id=new_iv.offer_version_id,
            assigned_skills=ev.assigned_skills,
            status=EvaluationStatus.ASSIGNED,
        ))
        await create_notification(
            db,
            user_id=ev.evaluator_id,
            type="INTERVIEW_RESCHEDULED",
            title="Interview rescheduled",
            body=f"Previous slot cancelled ({payload.reason}). New slots proposed.",
            entity_type="interview",
            entity_id=new_iv.id,
        )

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="INTERVIEW_RESCHEDULED",
        entity_type="interview",
        entity_id=new_iv.id,
        offer_id=offer.id,
        application_id=app.id,
        reason=payload.reason,
        meta={"rescheduled_from_id": str(old_iv.id)},
    )
    await db.commit()
    await db.refresh(new_iv)

    cand = await db.scalar(select(Candidate).where(Candidate.id == app.candidate_id))
    if cand:
        magic_url = f"{get_settings().frontend_url}/candidate/magic/{create_magic_token(cand.id, app.id)}"
        send_candidate_email(
            cand.email,
            "Doxa — Interview Rescheduled (Previous Slot Cancelled)",
            f"Hello {cand.full_name},\n\nYour previous interview slot has been cancelled ({payload.reason}).\n"
            f"Please choose a new slot: {magic_url}\n",
        )
    return await _interview_to_out(db, new_iv)


@router.post("/evaluators/unavailability", response_model=iv_s.UnavailabilityOut, status_code=201, tags=["availability"])
async def add_unavailability(
    payload: iv_s.UnavailabilityIn,
    user: User = Depends(require_roles(Role.OPERATIONAL_EVALUATOR, Role.RECRUITER, Role.INTERNAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    if user.role == Role.OPERATIONAL_EVALUATOR and payload.evaluator_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)

    slot = AvailabilitySlot(
        user_id=payload.evaluator_id,
        start_at=payload.start_at,
        end_at=payload.end_at,
        is_available=False,
        reason=payload.reason,
    )
    db.add(slot)
    await db.flush()

    impacted = (
        await db.scalars(
            select(Interview)
            .join(Evaluation, Evaluation.interview_id == Interview.id)
            .where(
                Evaluation.evaluator_id == payload.evaluator_id,
                Interview.status.in_([InterviewStatus.PROPOSED, InterviewStatus.CONFIRMED]),
                and_(Interview.start_at < payload.end_at, Interview.end_at > payload.start_at),
            )
        )
    ).all()

    cancelled_ids: list[UUID] = []
    for iv in impacted:
        iv.status = InterviewStatus.CANCELLED_EVALUATOR
        cancelled_ids.append(iv.id)
        await create_notification(
            db,
            user_id=iv.scheduled_by,
            type="INTERVIEW_CANCELLED_EVALUATOR",
            title="Interview cancelled due to evaluator unavailability",
            body=f"Evaluator marked unavailable: {payload.reason}",
            entity_type="interview",
            entity_id=iv.id,
        )
        app = await db.scalar(select(Application).where(Application.id == iv.application_id))
        if app:
            cand = await db.scalar(select(Candidate).where(Candidate.id == app.candidate_id))
            if cand:
                send_candidate_email(
                    cand.email,
                    "Doxa — Interview Cancelled",
                    f"Hello {cand.full_name},\n\nYour scheduled interview had to be cancelled ({payload.reason}). "
                    "Our team will propose new slots shortly.\n",
                )

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="EVALUATOR_UNAVAILABILITY",
        entity_type="availability_slot",
        entity_id=slot.id,
        reason=payload.reason,
        meta={"cancelled_interview_ids": [str(i) for i in cancelled_ids]},
    )
    await db.commit()
    await db.refresh(slot)
    return iv_s.UnavailabilityOut(
        slot=iv_s.AvailabilityOut.model_validate(slot),
        cancelled_interview_ids=cancelled_ids,
    )
