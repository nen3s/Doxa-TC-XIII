"""Endpoints 16-19: Candidate magic-link portal (no internal JWT)."""
import logging
from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile  # type: ignore[import-not-found]
from sqlalchemy import and_, select  # type: ignore[import-not-found]
from sqlalchemy.exc import SQLAlchemyError  # type: ignore[import-not-found]
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore[import-not-found]

from app.core.enums import ApplicationStatus, CalendarProvider, DocumentType, InterviewStatus, OfferStatus
from app.core.errors import AppError, ErrorCode
from app.core.security import get_magic_context
from app.db.session import get_session
from app.models.tables import Application, Candidate, Document, Evaluation, Interview, JobOffer, JobOfferVersion, User
from app.schemas import application as ap
from app.schemas.common import Slot
from app.services.audit import write_audit_log
from app.services.calendly import (
    cancel_provider_event,
    create_invitee_booking,
    get_connected_integration,
    list_event_types,
)
from app.services.notifications import create_notification, send_candidate_email
from app.services.object_storage import (
    MAX_DOCUMENT_SIZE,
    delete_document_object,
    storage_uri_for_key,
    upload_document_object,
    validate_candidate_document,
)

router = APIRouter(tags=["candidate"])
logger = logging.getLogger(__name__)


def _to_candidate_status(status: ApplicationStatus) -> ap.CandidateStatus:
    if status == ApplicationStatus.RECEIVED:
        return "RECEIVED"
    if status in (ApplicationStatus.REJECTED, ApplicationStatus.FINAL_NOT_SELECTED):
        return "NOT_RETAINED"
    if status == ApplicationStatus.FINAL_SELECTED:
        return "SELECTED"
    return "IN_PROGRESS"


def _to_candidate_interview(iv: Interview) -> ap.CandidateInterviewOut:
    return ap.CandidateInterviewOut(
        id=iv.id,
        interview_type=iv.interview_type,
        location_or_link=iv.location_or_link,
        candidate_instructions=iv.candidate_instructions,
        status=iv.status,
        start_at=iv.start_at,
        end_at=iv.end_at,
        proposed_slots=[Slot.model_validate(s) for s in (iv.proposed_slots or [])],
    )


@router.get("/candidate/magic/{token}", response_model=ap.CandidateSpaceOut)
async def magic_space(
    ctx: tuple[Candidate, Application, JobOffer] = Depends(get_magic_context),
    db: AsyncSession = Depends(get_session),
):
    candidate, application, offer = ctx
    version = await db.scalar(select(JobOfferVersion).where(JobOfferVersion.id == offer.current_version_id))
    interviews = (
        await db.scalars(
            select(Interview)
            .where(Interview.application_id == application.id)
            .order_by(Interview.created_at.desc())
        )
    ).all()
    docs = (
        await db.scalars(select(Document).where(Document.application_id == application.id, Document.is_purged.is_(False)))
    ).all()

    return ap.CandidateSpaceOut(
        full_name=candidate.full_name,
        applications=[
            ap.CandidateApplicationOut(
                application_id=application.id,
                offer_title=version.title if version else "Position",
                status=_to_candidate_status(application.status),
                interviews=[_to_candidate_interview(iv) for iv in interviews],
                documents=[ap.DocumentOut.model_validate(d) for d in docs],
            )
        ],
    )


@router.post(
    "/candidate/magic/{token}/documents",
    response_model=ap.DocumentOut,
    status_code=201,
)
async def upload_candidate_document(
    file: UploadFile = File(...),
    doc_type: DocumentType = Form(...),
    ctx: tuple[Candidate, Application, JobOffer] = Depends(get_magic_context),
    db: AsyncSession = Depends(get_session),
):
    candidate, application, offer = ctx
    try:
        content = await file.read(MAX_DOCUMENT_SIZE + 1)
        filename, mime_type = validate_candidate_document(file.filename, content)
    finally:
        await file.close()

    doc_id = uuid4()
    object_key = f"applications/{application.id}/documents/{doc_id}"
    storage_uri = storage_uri_for_key(object_key)
    document = Document(
        id=doc_id,
        application_id=application.id,
        doc_type=doc_type,
        filename=filename,
        storage_path=storage_uri,
        mime_type=mime_type,
    )

    await upload_document_object(object_key, content, mime_type)
    try:
        db.add(document)
        await write_audit_log(
            db,
            actor_id=candidate.id,
            actor_role="CANDIDATE",
            action="CANDIDATE_DOCUMENT_UPLOADED",
            entity_type="document",
            entity_id=document.id,
            offer_id=offer.id,
            application_id=application.id,
            meta={"doc_type": doc_type.value},
        )
        await db.commit()
    except SQLAlchemyError as exc:
        await db.rollback()
        try:
            await delete_document_object(storage_uri)
        except AppError:
            logger.error("Could not clean up uploaded object after document transaction failed")
        raise AppError(ErrorCode.INTERNAL_ERROR, "Could not save uploaded document metadata") from exc

    await db.refresh(document)
    return document


@router.post("/candidate/magic/{token}/select-slot", response_model=ap.CandidateInterviewOut)
async def magic_select_slot(
    payload: ap.SelectSlotIn,
    ctx: tuple[Candidate, Application, JobOffer] = Depends(get_magic_context),
    db: AsyncSession = Depends(get_session),
):
    candidate, application, offer = ctx
    if offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED_ACCESS_REVOKED)

    iv = await db.scalar(
        select(Interview)
        .where(Interview.id == payload.interview_id, Interview.application_id == application.id)
        .with_for_update()
    )
    if not iv:
        raise AppError(ErrorCode.NOT_FOUND)
    if iv.status not in (InterviewStatus.PROPOSED, InterviewStatus.RESCHEDULE_REQUESTED):
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION, "Interview is not awaiting slot selection")

    slot = next((s for s in (iv.proposed_slots or []) if s.get("slot_id") == payload.slot_id), None)
    if not slot:
        raise AppError(ErrorCode.NOT_FOUND, "Slot not found on this interview")

    start_at = datetime.fromisoformat(slot["start_at"])
    end_at = datetime.fromisoformat(slot["end_at"])

    # Check atomic conflict for assigned evaluators
    eval_ids = list(
        (await db.scalars(select(Evaluation.evaluator_id).where(Evaluation.interview_id == iv.id))).all()
    )
    if eval_ids:
        conflict = await db.scalar(
            select(Interview.id)
            .join(Evaluation, Evaluation.interview_id == Interview.id)
            .where(
                Evaluation.evaluator_id.in_(eval_ids),
                Interview.id != iv.id,
                Interview.status == InterviewStatus.CONFIRMED,
                and_(Interview.start_at < end_at, Interview.end_at > start_at),
            )
            .limit(1)
        )
        if conflict:
            raise AppError(ErrorCode.SLOT_UNAVAILABLE)

    iv.start_at = start_at
    iv.end_at = end_at
    iv.status = InterviewStatus.CONFIRMED
    application.status = ApplicationStatus.INTERVIEW_SCHEDULED

    # Sync booking to Calendly if an assigned evaluator has a connected integration
    booked_integ = None
    booked_event_uri = None
    for eid in eval_ids:
        integ = await get_connected_integration(db, eid)
        if not integ:
            continue
        event_types = await list_event_types(db, integ)
        active_et = next((et for et in event_types if et.get("active")), None)
        if not active_et:
            continue
        resource = await create_invitee_booking(
            db,
            integ,
            active_et["uri"],
            start_at,
            candidate.full_name,
            candidate.email,
        )
        booked_integ = integ
        booked_event_uri = resource.get("event")
        iv.calendar_provider = CalendarProvider.CALENDLY
        iv.provider_event_uri = booked_event_uri
        iv.provider_invitee_uri = resource.get("uri")
        iv.provider_cancel_url = resource.get("cancel_url")
        iv.provider_reschedule_url = resource.get("reschedule_url")
        iv.provider_booking_status = resource.get("status") or "active"
        break

    for eid in eval_ids:
        await create_notification(
            db,
            user_id=eid,
            type="INTERVIEW_CONFIRMED",
            title="Interview confirmed",
            body=f"{candidate.full_name} confirmed slot {start_at.isoformat()}.",
            entity_type="interview",
            entity_id=iv.id,
        )
    await create_notification(
        db,
        user_id=iv.scheduled_by,
        type="INTERVIEW_CONFIRMED",
        title="Candidate selected slot",
        body=f"{candidate.full_name} confirmed {start_at.isoformat()}.",
        entity_type="interview",
        entity_id=iv.id,
    )
    await write_audit_log(
        db,
        actor_id=candidate.id,
        actor_role="CANDIDATE",
        action="INTERVIEW_SLOT_SELECTED",
        entity_type="interview",
        entity_id=iv.id,
        offer_id=offer.id,
        application_id=application.id,
        meta={"slot_id": payload.slot_id, "start_at": start_at.isoformat()},
    )
    try:
        await db.commit()
    except Exception as exc:
        await db.rollback()
        if booked_integ and booked_event_uri:
            try:
                await cancel_provider_event(db, booked_integ, booked_event_uri, "Doxa persistence rollback")
            except AppError:
                pass
        raise AppError(ErrorCode.CONFLICT, "Failed to persist interview booking") from exc
    await db.refresh(iv)

    send_candidate_email(
        candidate.email,
        "Doxa — Interview Confirmed",
        f"Hello {candidate.full_name},\n\nYour interview is confirmed for {start_at.isoformat()}.\n"
        f"Location/Link: {iv.location_or_link}\nInstructions: {iv.candidate_instructions}\n",
    )
    return _to_candidate_interview(iv)


@router.post("/candidate/magic/{token}/request-reschedule", response_model=ap.CandidateInterviewOut)
async def magic_request_reschedule(
    payload: ap.RescheduleRequestIn,
    ctx: tuple[Candidate, Application, JobOffer] = Depends(get_magic_context),
    db: AsyncSession = Depends(get_session),
):
    candidate, application, offer = ctx
    iv = await db.scalar(
        select(Interview).where(Interview.id == payload.interview_id, Interview.application_id == application.id)
    )
    if not iv:
        raise AppError(ErrorCode.NOT_FOUND)
    if iv.status not in (InterviewStatus.PROPOSED, InterviewStatus.CONFIRMED):
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION)

    iv.candidate_constraint_text = payload.constraint_text
    iv.status = InterviewStatus.RESCHEDULE_REQUESTED

    await create_notification(
        db,
        user_id=iv.scheduled_by,
        type="RESCHEDULE_REQUESTED",
        title="Candidate requested reschedule",
        body=f"{candidate.full_name}: {payload.constraint_text}",
        entity_type="interview",
        entity_id=iv.id,
    )
    await write_audit_log(
        db,
        actor_id=candidate.id,
        actor_role="CANDIDATE",
        action="INTERVIEW_RESCHEDULE_REQUESTED",
        entity_type="interview",
        entity_id=iv.id,
        offer_id=offer.id,
        application_id=application.id,
        reason=payload.constraint_text,
    )
    await db.commit()
    await db.refresh(iv)
    return _to_candidate_interview(iv)
