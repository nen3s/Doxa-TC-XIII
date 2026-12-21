"""Resource-level RBAC guards for offers, applications, documents, and interviews."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import ApplicationStatus, OfferStatus, Role
from app.core.errors import AppError, ErrorCode
from app.models.tables import (
    Application,
    Evaluation,
    Interview,
    JobOffer,
    RecruitmentRequest,
    User,
)


async def is_evaluator_assigned_to_offer(db: AsyncSession, evaluator_id, offer_id) -> bool:
    stmt = (
        select(Evaluation.id)
        .join(Interview, Interview.id == Evaluation.interview_id)
        .join(Application, Application.id == Interview.application_id)
        .where(Evaluation.evaluator_id == evaluator_id, Application.offer_id == offer_id)
        .limit(1)
    )
    return (await db.scalar(stmt)) is not None


async def is_evaluator_assigned_to_application(db: AsyncSession, evaluator_id, application_id) -> bool:
    stmt = (
        select(Evaluation.id)
        .join(Interview, Interview.id == Evaluation.interview_id)
        .where(Evaluation.evaluator_id == evaluator_id, Interview.application_id == application_id)
        .limit(1)
    )
    return (await db.scalar(stmt)) is not None


async def assert_offer_read_access(db: AsyncSession, user: User, offer: JobOffer) -> None:
    if user.role in (Role.DRH, Role.ADMIN, Role.INTERNAL_EVALUATOR):
        return
    if user.role == Role.RECRUITER:
        if offer.recruiter_id != user.id:
            raise AppError(ErrorCode.FORBIDDEN)
        return
    if user.role == Role.MANAGER:
        req = await db.scalar(select(RecruitmentRequest).where(RecruitmentRequest.id == offer.request_id))
        if not req or (user.department and req.department != user.department):
            raise AppError(ErrorCode.FORBIDDEN)
        return
    if user.role == Role.OPERATIONAL_EVALUATOR:
        if offer.status == OfferStatus.CLOSED:
            raise AppError(ErrorCode.OFFER_CLOSED_ACCESS_REVOKED)
        if not await is_evaluator_assigned_to_offer(db, user.id, offer.id):
            raise AppError(ErrorCode.FORBIDDEN)
        return
    raise AppError(ErrorCode.FORBIDDEN)


async def assert_application_read_access(
    db: AsyncSession,
    user: User,
    application: Application,
    offer: JobOffer | None = None,
) -> JobOffer:
    if application.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    if offer is None:
        offer = await db.scalar(select(JobOffer).where(JobOffer.id == application.offer_id))
        if not offer:
            raise AppError(ErrorCode.NOT_FOUND)
    if user.role in (Role.DRH, Role.ADMIN, Role.INTERNAL_EVALUATOR):
        return offer
    if user.role == Role.RECRUITER:
        if offer.recruiter_id != user.id:
            raise AppError(ErrorCode.FORBIDDEN)
        return offer
    if user.role == Role.MANAGER:
        req = await db.scalar(select(RecruitmentRequest).where(RecruitmentRequest.id == offer.request_id))
        if not req or (user.department and req.department != user.department):
            raise AppError(ErrorCode.FORBIDDEN)
        if application.status == ApplicationStatus.RECEIVED:
            raise AppError(ErrorCode.FORBIDDEN, "Manager can only view preselected or later applications")
        return offer
    if user.role == Role.OPERATIONAL_EVALUATOR:
        if offer.status == OfferStatus.CLOSED:
            raise AppError(ErrorCode.OFFER_CLOSED_ACCESS_REVOKED)
        if not await is_evaluator_assigned_to_application(db, user.id, application.id):
            raise AppError(ErrorCode.FORBIDDEN)
        return offer
    raise AppError(ErrorCode.FORBIDDEN)
