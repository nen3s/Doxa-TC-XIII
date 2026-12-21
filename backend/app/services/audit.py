"""Append-only audit logging helper."""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tables import AuditLog


async def write_audit_log(
    db: AsyncSession,
    *,
    actor_id: UUID | None,
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: UUID,
    offer_id: UUID | None = None,
    application_id: UUID | None = None,
    offer_version: str | None = None,
    reason: str | None = None,
    meta: dict | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        offer_id=offer_id,
        application_id=application_id,
        offer_version=offer_version,
        reason=reason,
        meta=meta or {},
    )
    db.add(entry)
    await db.flush()
    return entry
