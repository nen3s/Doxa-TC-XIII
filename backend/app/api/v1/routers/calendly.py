"""Calendly OAuth 2.1 + PKCE routes and signature-verified webhook receiver."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import CalendarIntegrationStatus, CalendarProvider, InterviewStatus, Role
from app.core.errors import AppError, ErrorCode
from app.core.security import encrypt_secret, require_roles
from app.db.session import get_session
from app.models.tables import AuditLog, CalendarIntegration, Interview, User
from app.schemas import calendly as cal
from app.services import calendly as cal_svc
from app.services.audit import write_audit_log

router = APIRouter()


@router.get("/integrations/calendly/authorize", tags=["integrations"], status_code=302)
async def calendly_authorize(
    user: User = Depends(require_roles(Role.OPERATIONAL_EVALUATOR)),
):
    verifier, challenge = cal_svc.generate_pkce_pair()
    state = cal_svc.create_oauth_state_token(user.id, verifier)
    url = cal_svc.build_authorize_url(state, challenge)
    return RedirectResponse(url=url, status_code=302)


@router.get("/integrations/calendly/callback", response_model=cal.CalendlyStatusOut, tags=["integrations"])
async def calendly_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_session),
):
    user_id, code_verifier = await cal_svc.consume_oauth_state_token(db, state)
    tokens = await cal_svc.exchange_code_for_tokens(code, code_verifier)
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]
    expires_at = datetime.now(UTC) + timedelta(seconds=int(tokens.get("expires_in", 7200)))
    scopes = tokens.get("scope", "").split()

    provider_user = await cal_svc.fetch_provider_user(access_token)
    provider_user_uri = provider_user["uri"]
    provider_org_uri = provider_user.get("current_organization")

    integ = await db.scalar(
        select(CalendarIntegration).where(
            CalendarIntegration.user_id == user_id,
            CalendarIntegration.provider == CalendarProvider.CALENDLY,
        )
    )
    if not integ:
        integ = CalendarIntegration(
            user_id=user_id,
            provider=CalendarProvider.CALENDLY,
            provider_user_uri=provider_user_uri,
            provider_organization_uri=provider_org_uri,
            access_token_encrypted=encrypt_secret(access_token),
            refresh_token_encrypted=encrypt_secret(refresh_token),
            token_expires_at=expires_at,
            scopes=scopes,
            status=CalendarIntegrationStatus.CONNECTED,
        )
        db.add(integ)
    else:
        integ.provider_user_uri = provider_user_uri
        integ.provider_organization_uri = provider_org_uri
        integ.access_token_encrypted = encrypt_secret(access_token)
        integ.refresh_token_encrypted = encrypt_secret(refresh_token)
        integ.token_expires_at = expires_at
        integ.scopes = scopes
        integ.status = CalendarIntegrationStatus.CONNECTED

    await db.flush()
    await write_audit_log(
        db,
        actor_id=user_id,
        actor_role=Role.OPERATIONAL_EVALUATOR.value,
        action="CALENDLY_CONNECTED",
        entity_type="calendar_integration",
        entity_id=integ.id,
    )
    await db.commit()
    await db.refresh(integ)

    # Best-effort user-scope webhook subscription (requires https:// callback URL)
    redirect_uri = get_settings().calendly_redirect_uri
    if redirect_uri.startswith("https://"):
        webhook_url = redirect_uri.split("/api/v1/")[0] + "/api/v1/webhooks/calendly"
        try:
            await cal_svc.ensure_user_webhook_subscription(db, integ, webhook_url)
            await db.commit()
        except AppError:
            pass

    return integ


@router.get("/integrations/calendly/status", response_model=cal.CalendlyStatusOut, tags=["integrations"])
async def calendly_status(
    user: User = Depends(require_roles(Role.OPERATIONAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    integ = await db.scalar(
        select(CalendarIntegration).where(
            CalendarIntegration.user_id == user.id,
            CalendarIntegration.provider == CalendarProvider.CALENDLY,
        )
    )
    if not integ:
        return cal.CalendlyStatusOut(status=CalendarIntegrationStatus.DISCONNECTED)
    return integ


@router.delete("/integrations/calendly/connection", response_model=cal.CalendlyDisconnectOut, tags=["integrations"])
async def calendly_disconnect(
    user: User = Depends(require_roles(Role.OPERATIONAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    integ = await db.scalar(
        select(CalendarIntegration).where(
            CalendarIntegration.user_id == user.id,
            CalendarIntegration.provider == CalendarProvider.CALENDLY,
        )
    )
    if not integ:
        raise AppError(ErrorCode.NOT_FOUND)
    integ.status = CalendarIntegrationStatus.DISCONNECTED
    integ.access_token_encrypted = ""
    integ.refresh_token_encrypted = ""
    await write_audit_log(
        db,
        actor_id=user.id,
        actor_role=user.role.value,
        action="CALENDLY_DISCONNECTED",
        entity_type="calendar_integration",
        entity_id=integ.id,
    )
    await db.commit()
    return cal.CalendlyDisconnectOut(status=CalendarIntegrationStatus.DISCONNECTED)


@router.get("/integrations/calendly/event-types", response_model=list[cal.CalendlyEventTypeOut], tags=["integrations"])
async def calendly_event_types(
    user: User = Depends(require_roles(Role.OPERATIONAL_EVALUATOR)),
    db: AsyncSession = Depends(get_session),
):
    integ = await cal_svc.get_connected_integration(db, user.id)
    if not integ:
        raise AppError(ErrorCode.INTEGRATION_NOT_CONNECTED)
    raw = await cal_svc.list_event_types(db, integ)
    await db.commit()
    return [
        cal.CalendlyEventTypeOut(
            uri=et["uri"],
            name=et["name"],
            slug=et.get("slug"),
            duration_minutes=int(et.get("duration", 30)),
            scheduling_url=et.get("scheduling_url"),
            active=bool(et.get("active", True)),
        )
        for et in raw
    ]


@router.post("/webhooks/calendly", response_model=cal.CalendlyWebhookAckOut, tags=["webhooks"])
async def calendly_webhook(
    request: Request,
    calendly_webhook_signature: str | None = Header(None, alias="Calendly-Webhook-Signature"),
    db: AsyncSession = Depends(get_session),
):
    raw_body = await request.body()
    if not cal_svc.verify_webhook_signature(raw_body, calendly_webhook_signature):
        raise AppError(ErrorCode.INVALID_WEBHOOK_SIGNATURE)

    body = await request.json()
    event_type = body.get("event", "")
    payload = body.get("payload", {})
    invitee_uri = payload.get("uri")
    event_uri = payload.get("event")
    event_key = f"{event_type}:{invitee_uri or event_uri or ''}"

    already = await db.scalar(
        select(AuditLog.id).where(
            AuditLog.action == "CALENDLY_WEBHOOK_PROCESSED",
            AuditLog.meta["event_key"].astext == event_key,
        )
    )
    if already:
        return cal.CalendlyWebhookAckOut(received=True, event_id=event_key, status="IGNORED")

    iv = None
    if invitee_uri:
        iv = await db.scalar(select(Interview).where(Interview.provider_invitee_uri == invitee_uri))
    if not iv and event_uri:
        iv = await db.scalar(select(Interview).where(Interview.provider_event_uri == event_uri))

    if iv:
        if event_type == "invitee.created":
            iv.status = InterviewStatus.CONFIRMED
            iv.provider_booking_status = "active"
            iv.provider_cancel_url = payload.get("cancel_url") or iv.provider_cancel_url
            iv.provider_reschedule_url = payload.get("reschedule_url") or iv.provider_reschedule_url
        elif event_type == "invitee.canceled":
            iv.status = InterviewStatus.CANCELLED_EVALUATOR
            iv.provider_booking_status = "canceled"

    await write_audit_log(
        db,
        actor_id=None,
        actor_role="SYSTEM",
        action="CALENDLY_WEBHOOK_PROCESSED",
        entity_type="interview",
        entity_id=iv.id if iv else uuid4(),
        meta={"event_key": event_key, "event_type": event_type},
    )
    await db.commit()
    return cal.CalendlyWebhookAckOut(received=True, event_id=event_key, status="PROCESSED" if iv else "IGNORED")
