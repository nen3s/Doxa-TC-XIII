"""Endpoints 9-15: Job offers, versions, strategy, closure & grid."""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import OfferStatus, Role, StrategyStatus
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
from app.services.rbac import assert_offer_read_access

router = APIRouter(tags=["offers"])


async def _offer_to_out(db: AsyncSession, offer: JobOffer, detail: bool = False):
    versions = (
        await db.scalars(
            select(JobOfferVersion)
            .where(JobOfferVersion.offer_id == offer.id)
            .order_by(JobOfferVersion.created_at.asc())
        )
    ).all()
    current_v = next((v for v in versions if v.id == offer.current_version_id), versions[-1] if versions else None)
    base = rc.OfferOut(
        id=offer.id,
        request_id=offer.request_id,
        recruiter_id=offer.recruiter_id,
        status=offer.status,
        current_version=rc.VersionOut.model_validate(current_v) if current_v else None,
        strategy_channels=offer.strategy_channels or [],
        strategy_status=offer.strategy_status,
        grid_validated_by=offer.grid_validated_by,
        grid_frozen_at=offer.grid_frozen_at,
        closed_by=offer.closed_by,
        closed_at=offer.closed_at,
        created_at=offer.created_at,
    )
    if not detail:
        return base
    criteria = (
        await db.scalars(select(EvaluationCriterion).where(EvaluationCriterion.offer_id == offer.id))
    ).all()
    return rc.OfferDetailOut(
        **base.model_dump(),
        versions=[rc.VersionOut.model_validate(v) for v in versions],
        strategy_notes=offer.strategy_notes,
        strategy_validated_by=offer.strategy_validated_by,
        strategy_drh_comment=offer.strategy_drh_comment,
        criteria=[rc.CriterionOut.model_validate(c) for c in criteria],
    )


@router.get("/offers", response_model=Page[rc.OfferOut])
async def list_offers(
    status: OfferStatus | None = None,
    department: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(JobOffer).join(RecruitmentRequest, RecruitmentRequest.id == JobOffer.request_id)
    if user.role == Role.RECRUITER:
        stmt = stmt.where(JobOffer.recruiter_id == user.id)
    elif user.role == Role.MANAGER and user.department:
        stmt = stmt.where(RecruitmentRequest.department == user.department)
    elif user.role == Role.OPERATIONAL_EVALUATOR:
        stmt = stmt.where(JobOffer.status != OfferStatus.CLOSED)
    if status is not None:
        stmt = stmt.where(JobOffer.status == status)
    if department is not None:
        stmt = stmt.where(RecruitmentRequest.department == department)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    offers = (
        await db.scalars(stmt.order_by(JobOffer.created_at.desc()).offset((page - 1) * size).limit(size))
    ).all()
    items = [await _offer_to_out(db, o, detail=False) for o in offers]
    return Page[rc.OfferOut](items=items, total=total, page=page, size=size)


@router.get("/offers/{id}", response_model=rc.OfferDetailOut)
async def get_offer(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_offer_read_access(db, user, offer)
    return await _offer_to_out(db, offer, detail=True)


@router.post("/offers/{id}/versions", response_model=rc.VersionOut, status_code=201)
async def create_offer_version(
    id: UUID,
    payload: rc.VersionIn,
    user: User = Depends(require_roles(Role.RECRUITER, Role.DRH)),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    if offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED)
    if user.role == Role.RECRUITER and offer.recruiter_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)

    count = await db.scalar(select(func.count()).where(JobOfferVersion.offer_id == offer.id)) or 0
    version_number = f"v1.{count}"
    version = JobOfferVersion(
        offer_id=offer.id,
        version_number=version_number,
        title=payload.title,
        description=payload.description,
        locations=payload.locations,
        qualifications=payload.qualifications,
        conditions=payload.conditions,
        is_frozen=(offer.status == OfferStatus.OPEN),
        created_by=user.id,
    )
    db.add(version)
    await db.flush()
    offer.current_version_id = version.id

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="OFFER_VERSION_CREATED",
        entity_type="job_offer_version",
        entity_id=version.id,
        offer_id=offer.id,
        offer_version=version_number,
    )
    await db.commit()
    await db.refresh(version)
    return version


@router.post("/offers/{id}/strategy", response_model=rc.StrategyOut, status_code=201)
async def submit_strategy(
    id: UUID,
    payload: rc.StrategyIn,
    user: User = Depends(require_roles(Role.RECRUITER)),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    if offer.recruiter_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)
    if offer.status not in (OfferStatus.DRAFT, OfferStatus.STRATEGY_PENDING):
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION)

    offer.strategy_channels = payload.channels
    offer.strategy_notes = payload.notes
    offer.strategy_status = StrategyStatus.PROPOSED
    offer.status = OfferStatus.STRATEGY_PENDING

    drh_users = (await db.scalars(select(User).where(User.role == Role.DRH, User.is_active.is_(True)))).all()
    for drh in drh_users:
        await create_notification(
            db,
            user_id=drh.id,
            type="STRATEGY_PROPOSED",
            title="Recruitment strategy submitted",
            body="A recruitment strategy is awaiting DRH validation.",
            entity_type="job_offer",
            entity_id=offer.id,
        )
    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="STRATEGY_PROPOSED",
        entity_type="job_offer",
        entity_id=offer.id,
        offer_id=offer.id,
    )
    await db.commit()
    await db.refresh(offer)
    return rc.StrategyOut(
        offer_id=offer.id,
        channels=offer.strategy_channels,
        notes=offer.strategy_notes,
        status=offer.strategy_status,
        validated_by=offer.strategy_validated_by,
        drh_comment=offer.strategy_drh_comment,
    )


@router.post("/offers/{id}/strategy/review", response_model=rc.StrategyOut)
async def review_strategy(
    id: UUID,
    payload: rc.StrategyReviewIn,
    user: User = Depends(require_roles(Role.DRH)),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    if offer.status != OfferStatus.STRATEGY_PENDING or offer.strategy_status != StrategyStatus.PROPOSED:
        raise AppError(ErrorCode.INVALID_STATE_TRANSITION)

    offer.strategy_status = StrategyStatus(payload.decision)
    offer.strategy_validated_by = user.id
    offer.strategy_drh_comment = payload.comment
    if payload.decision == "APPROVED":
        offer.status = OfferStatus.OPEN
    else:
        offer.status = OfferStatus.DRAFT

    await create_notification(
        db,
        user_id=offer.recruiter_id,
        type="STRATEGY_REVIEWED",
        title=f"Strategy {payload.decision}",
        body=payload.comment or f"Strategy was {payload.decision.lower()}.",
        entity_type="job_offer",
        entity_id=offer.id,
    )
    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action=f"STRATEGY_{payload.decision}",
        entity_type="job_offer",
        entity_id=offer.id,
        offer_id=offer.id,
        reason=payload.comment,
    )
    await db.commit()
    await db.refresh(offer)
    return rc.StrategyOut(
        offer_id=offer.id,
        channels=offer.strategy_channels,
        notes=offer.strategy_notes,
        status=offer.strategy_status,
        validated_by=offer.strategy_validated_by,
        drh_comment=offer.strategy_drh_comment,
    )


@router.post("/offers/{id}/close", response_model=rc.OfferOut)
async def close_offer(
    id: UUID,
    payload: rc.CloseOfferIn,
    user: User = Depends(require_roles(Role.RECRUITER)),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    if offer.recruiter_id != user.id:
        raise AppError(ErrorCode.FORBIDDEN)
    if offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED)

    offer.status = OfferStatus.CLOSED
    offer.closed_by = user.id
    offer.closed_at = datetime.now(UTC)

    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="OFFER_CLOSED",
        entity_type="job_offer",
        entity_id=offer.id,
        offer_id=offer.id,
        reason=payload.reason,
    )
    await db.commit()
    await db.refresh(offer)
    return await _offer_to_out(db, offer, detail=False)


@router.get("/offers/{id}/grid", response_model=rc.GridOut, tags=["grids"])
async def get_offer_grid(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == id))
    if not offer:
        raise AppError(ErrorCode.NOT_FOUND)
    await assert_offer_read_access(db, user, offer)
    criteria = (
        await db.scalars(select(EvaluationCriterion).where(EvaluationCriterion.offer_id == offer.id))
    ).all()
    return rc.GridOut(
        offer_id=offer.id,
        is_frozen=offer.grid_frozen_at is not None,
        grid_validated_by=offer.grid_validated_by,
        grid_frozen_at=offer.grid_frozen_at,
        criteria=[rc.CriterionOut.model_validate(c) for c in criteria],
    )
