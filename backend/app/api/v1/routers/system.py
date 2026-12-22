"""Endpoints 37-40: Audit logs, notifications, and 1-year retention purge."""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import Role
from app.core.errors import AppError, ErrorCode
from app.core.security import get_current_user, require_roles
from app.db.session import get_session
from app.models.tables import (
    Application,
    AuditLog,
    Candidate,
    Document,
    DocumentChunk,
    JobOffer,
    Notification,
    RecruitmentRequest,
    User,
)
from app.schemas import system as sy
from app.schemas.common import Page
from app.services.audit import write_audit_log
from app.services.object_storage import delete_document_object

router = APIRouter()


@router.get("/audit-logs", response_model=Page[sy.AuditLogOut], tags=["audit"])
async def list_audit_logs(
    offer_id: UUID | None = None,
    application_id: UUID | None = None,
    actor_id: UUID | None = None,
    action: str | None = None,
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(AuditLog)
    if user.role in (Role.DRH, Role.ADMIN):
        pass
    elif user.role == Role.RECRUITER:
        my_offers = select(JobOffer.id).where(JobOffer.recruiter_id == user.id)
        stmt = stmt.where(AuditLog.offer_id.in_(my_offers))
    elif user.role == Role.MANAGER:
        my_reqs = select(RecruitmentRequest.id).where(RecruitmentRequest.requester_id == user.id)
        my_offers = select(JobOffer.id).where(JobOffer.request_id.in_(my_reqs))
        stmt = stmt.where((AuditLog.entity_id.in_(my_reqs)) | (AuditLog.offer_id.in_(my_offers)))
    elif user.role == Role.INTERNAL_EVALUATOR:
        stmt = stmt.where(AuditLog.actor_id == user.id)
    else:
        raise AppError(ErrorCode.FORBIDDEN)

    if offer_id is not None:
        stmt = stmt.where(AuditLog.offer_id == offer_id)
    if application_id is not None:
        stmt = stmt.where(AuditLog.application_id == application_id)
    if actor_id is not None:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if action is not None:
        stmt = stmt.where(AuditLog.action == action)
    if from_ is not None:
        stmt = stmt.where(AuditLog.created_at >= from_)
    if to is not None:
        stmt = stmt.where(AuditLog.created_at <= to)

    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        await db.scalars(stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * size).limit(size))
    ).all()
    return Page[sy.AuditLogOut](items=list(rows), total=total, page=page, size=size)


@router.get("/notifications", response_model=list[sy.NotificationOut], tags=["notifications"])
async def list_notifications(
    unread_only: bool = False,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    rows = (await db.scalars(stmt.order_by(Notification.created_at.desc()).limit(100))).all()
    return list(rows)


@router.patch("/notifications/{id}/read", response_model=sy.NotificationOut, tags=["notifications"])
async def mark_notification_read(
    id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    notif = await db.scalar(select(Notification).where(Notification.id == id, Notification.user_id == user.id))
    if not notif:
        raise AppError(ErrorCode.NOT_FOUND)
    notif.is_read = True
    await db.commit()
    await db.refresh(notif)
    return notif


@router.post("/admin/retention/purge", response_model=sy.PurgeOut, tags=["admin"])
async def run_retention_purge(
    user: User = Depends(require_roles(Role.ADMIN, Role.DRH)),
    db: AsyncSession = Depends(get_session),
):
    now = datetime.now(UTC)
    expired_apps = (
        await db.scalars(
            select(Application).where(
                Application.is_purged.is_(False),
                Application.retention_expires_at.is_not(None),
                Application.retention_expires_at < now,
            )
        )
    ).all()

    purged_ids: list[UUID] = []
    for app in expired_apps:
        docs = (await db.scalars(select(Document).where(Document.application_id == app.id))).all()
        doc_ids = [d.id for d in docs]
        if doc_ids:
            await db.execute(delete(DocumentChunk).where(DocumentChunk.document_id.in_(doc_ids)))
        for doc in docs:
            if doc.storage_path:
                await delete_document_object(doc.storage_path)
            doc.filename = None
            doc.storage_path = None
            doc.mime_type = None
            doc.extracted_text = None
            doc.is_purged = True
            doc.purged_at = now
        app.preselection_reason = None
        app.manager_opinion = None
        app.drh_comment = None
        app.manager_comment = None
        app.record_comment = None
        app.is_purged = True
        purged_ids.append(app.id)

        cand = await db.scalar(select(Candidate).where(Candidate.id == app.candidate_id))
        if cand and cand.anonymized_at is None:
            cand.full_name = "Purged Candidate"
            cand.phone = None
            cand.anonymized_at = now

        await write_audit_log(
            db,
            actor_id=user.id,
            actor_role=user.role.value,
            action="RETENTION_PURGE",
            entity_type="application",
            entity_id=app.id,
            offer_id=app.offer_id,
            application_id=app.id,
        )

    await db.commit()
    return sy.PurgeOut(purged_count=len(purged_ids), purged_application_ids=purged_ids)
