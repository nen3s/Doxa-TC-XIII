"""Endpoints 4-8: Recruitment requests & DRH review."""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import OfferStatus, RequestStatus, Role
from app.core.errors import AppError, ErrorCode
from app.core.security import get_current_user, require_roles
from app.db.session import get_session
from app.models.tables import (
    EvaluationCriterion,
    JobOffer,
    JobOfferVersion,
    RecruitmentRequest,
    User,
)
from app.schemas import recruitment as rc
from app.schemas.common import Page
from app.services.audit import write_audit_log
from app.services.notifications import create_notification

router = APIRouter(tags=["requests"])


@router.get("/requests", response_model=Page[rc.RequestOut])
async def list_requests(
    status: RequestStatus | None = None,
    department: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(RecruitmentRequest)
    if user.role == Role.MANAGER:
        stmt = stmt.where(RecruitmentRequest.requester_id == user.id)
    elif user.role not in (Role.DRH, Role.RECRUITER, Role.ADMIN):
        raise AppError(ErrorCode.FORBIDDEN)
    if status is not None:
        stmt = stmt.where(RecruitmentRequest.status == status)
    if department is not None:
        stmt = stmt.where(RecruitmentRequest.department == department)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        await db.scalars(stmt.order_by(RecruitmentRequest.created_at.desc()).offset((page - 1) * size).limit(size))
    ).all()
    return Page[rc.RequestOut](items=list(rows), total=total, page=page, size=size)


@router.post("/requests", response_model=rc.RequestOut, status_code=201)
async def create_request(
    payload: rc.RequestIn,
    user: User = Depends(require_roles(Role.MANAGER)),
    db: AsyncSession = Depends(get_session),
):
    dept = payload.department or user.department
    if not dept:
        raise AppError(ErrorCode.VALIDATION_ERROR, "department is required")
    status = RequestStatus.SUBMITTED if payload.submit else RequestStatus.DRAFT
    req = RecruitmentRequest(
        requester_id=user.id,
        department=dept,
        title=payload.title,
        reason=payload.reason,
        locations=payload.locations,
        headcount=payload.headcount,
        target_date=payload.target_date,
        missions=payload.missions,
        must_have_skills=payload.must_have_skills,
        learnable_skills=payload.learnable_skills,
        proposed_criteria=[c.model_dump() for c in payload.proposed_criteria],
        status=status,
    )
    db.add(req)
    await db.flush()
    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="REQUEST_CREATED" if not payload.submit else "REQUEST_SUBMITTED",
        entity_type="recruitment_request",
        entity_id=req.id,
    )
    if payload.submit:
        drh_users = (await db.scalars(select(User).where(User.role == Role.DRH, User.is_active.is_(True)))).all()
        for drh in drh_users:
            await create_notification(
                db,
                user_id=drh.id,
                type="REQUEST_SUBMITTED",
                title="New recruitment request",
                body=f"{user.full_name} submitted '{req.title}' ({req.department}).",
                entity_type="recruitment_request",
                entity_id=req.id,
            )
    await db.commit()
    await db.refresh(req)
    return req


@router.get("/requests/{id}", response_model=rc.RequestOut)
async def get_request(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    req = await db.scalar(select(RecruitmentRequest).where(RecruitmentRequest.id == id))
    if not req:
        raise AppError(ErrorCode.NOT_FOUND)
    if user.role == Role.MANAGER and req.requester_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)
    if user.role not in (Role.MANAGER, Role.DRH, Role.RECRUITER, Role.ADMIN):
        raise AppError(ErrorCode.FORBIDDEN)
    return req


@router.patch("/requests/{id}", response_model=rc.RequestOut)
async def update_request(
    id: UUID,
    payload: rc.RequestPatch,
    user: User = Depends(require_roles(Role.MANAGER)),
    db: AsyncSession = Depends(get_session),
):
    req = await db.scalar(select(RecruitmentRequest).where(RecruitmentRequest.id == id))
    if not req:
        raise AppError(ErrorCode.NOT_FOUND)
    if req.requester_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)
    if req.status not in (RequestStatus.DRAFT, RequestStatus.NEEDS_CLARIFICATION):
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION, "Request can only be edited in DRAFT or NEEDS_CLARIFICATION")

    for field in ("title", "reason", "locations", "headcount", "target_date", "missions",
                  "must_have_skills", "learnable_skills"):
        val = getattr(payload, field)
        if val is not None:
            setattr(req, field, val)
    if payload.proposed_criteria is not None:
        req.proposed_criteria = [c.model_dump() for c in payload.proposed_criteria]
    if payload.submit:
        req.status = RequestStatus.SUBMITTED

    await db.flush()
    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="REQUEST_UPDATED",
        entity_type="recruitment_request",
        entity_id=req.id,
    )
    await db.commit()
    await db.refresh(req)
    return req


@router.post("/requests/{id}/review", response_model=rc.RequestOut)
async def review_request(
    id: UUID,
    payload: rc.RequestReviewIn,
    user: User = Depends(require_roles(Role.DRH)),
    db: AsyncSession = Depends(get_session),
):
    req = await db.scalar(select(RecruitmentRequest).where(RecruitmentRequest.id == id))
    if not req:
        raise AppError(ErrorCode.NOT_FOUND)
    if req.status != RequestStatus.SUBMITTED:
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION, "Only SUBMITTED requests can be reviewed")

    req.status = RequestStatus(payload.decision)
    req.drh_comment = payload.comment

    if payload.decision == "APPROVED":
        recruiter = None
        if payload.recruiter_id:
            recruiter = await db.scalar(
                select(User).where(User.id == payload.recruiter_id, User.role == Role.RECRUITER, User.is_active.is_(True))
            )
        if not recruiter:
            recruiter = await db.scalar(
                select(User).where(User.role == Role.RECRUITER, User.is_active.is_(True)).limit(1)
            )
        if not recruiter:
            raise AppError(ErrorCode.CONFLICT, "No active RECRUITER found to assign the offer")

        now = datetime.now(UTC)
        offer = JobOffer(
            request_id=req.id,
            recruiter_id=recruiter.id,
            status=OfferStatus.DRAFT,
            grid_validated_by=user.id,
            grid_frozen_at=now,
        )
        db.add(offer)
        await db.flush()

        version = JobOfferVersion(
            offer_id=offer.id,
            version_number="v1.0",
            title=req.title,
            description=req.missions,
            locations=req.locations,
            qualifications=", ".join(req.must_have_skills),
            conditions="Standard",
            is_frozen=True,
            created_by=user.id,
        )
        db.add(version)
        await db.flush()
        offer.current_version_id = version.id

        for crit in req.proposed_criteria:
            db.add(EvaluationCriterion(
                offer_id=offer.id,
                label=crit["label"],
                category=crit["category"],
                weight=crit["weight"],
                max_score=crit.get("max_score", 20),
            ))

        await create_notification(
            db,
            user_id=recruiter.id,
            type="OFFER_CREATED",
            title="New job offer assigned",
            body=f"DRH approved '{req.title}'. Offer v1.0 is ready for completion and strategy.",
            entity_type="job_offer",
            entity_id=offer.id,
        )

    await create_notification(
        db,
        user_id=req.requester_id,
        type="REQUEST_REVIEWED",
        title=f"Request {payload.decision}",
        body=payload.comment or f"Your request '{req.title}' was {payload.decision.lower()}.",
        entity_type="recruitment_request",
        entity_id=req.id,
    )
    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action=f"REQUEST_{payload.decision}",
        entity_type="recruitment_request",
        entity_id=req.id,
        reason=payload.comment,
    )
    await db.commit()
    await db.refresh(req)
    return req
