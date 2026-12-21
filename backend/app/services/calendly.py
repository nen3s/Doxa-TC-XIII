"""Calendly OAuth 2.1 + PKCE, token rotation, API v2 client, and webhook verification."""
import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID, uuid4

import httpx
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import CalendarIntegrationStatus, CalendarProvider
from app.core.errors import AppError, ErrorCode
from app.core.security import ALGORITHM, decrypt_secret, encrypt_secret
from app.models.tables import AuditLog, CalendarIntegration


def generate_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def create_oauth_state_token(user_id: UUID, code_verifier: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "purpose": "calendly_oauth",
        "uid": str(user_id),
        "cv": encrypt_secret(code_verifier),
        "jti": str(uuid4()),
        "exp": int((now + timedelta(minutes=settings.calendly_oauth_state_ttl_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


async def consume_oauth_state_token(db: AsyncSession, state: str) -> tuple[UUID, str]:
    settings = get_settings()
    try:
        payload = jwt.decode(state, settings.jwt_secret, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise AppError(ErrorCode.OAUTH_STATE_INVALID) from exc
    if payload.get("purpose") != "calendly_oauth":
        raise AppError(ErrorCode.OAUTH_STATE_INVALID)
    jti = payload.get("jti")
    if not jti:
        raise AppError(ErrorCode.OAUTH_STATE_INVALID)
    already_used = await db.scalar(
        select(AuditLog.id).where(
            AuditLog.action == "CALENDLY_OAUTH_STATE_CONSUMED",
            AuditLog.meta["jti"].astext == jti,
        )
    )
    if already_used:
        raise AppError(ErrorCode.OAUTH_STATE_INVALID, "OAuth state already consumed")
    uid = UUID(payload["uid"])
    db.add(AuditLog(
        actor_id=uid,
        actor_role="OPERATIONAL_EVALUATOR",
        action="CALENDLY_OAUTH_STATE_CONSUMED",
        entity_type="calendar_integration",
        entity_id=uid,
        meta={"jti": jti},
    ))
    await db.flush()
    return uid, decrypt_secret(payload["cv"])


def build_authorize_url(state: str, code_challenge: str) -> str:
    settings = get_settings()
    if not settings.calendly_client_id:
        raise AppError(ErrorCode.PROVIDER_UNAVAILABLE, "Calendly client_id is not configured")
    params = {
        "client_id": settings.calendly_client_id,
        "response_type": "code",
        "redirect_uri": settings.calendly_redirect_uri,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "scope": "availability:read event_types:read scheduled_events:write scheduled_events:read webhooks:write",
    }
    return f"{settings.calendly_oauth_base_url}/oauth/authorize?{urlencode(params)}"


async def exchange_code_for_tokens(code: str, code_verifier: str) -> dict:
    settings = get_settings()
    data = {
        "grant_type": "authorization_code",
        "client_id": settings.calendly_client_id,
        "client_secret": settings.calendly_client_secret,
        "code": code,
        "redirect_uri": settings.calendly_redirect_uri,
        "code_verifier": code_verifier,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(f"{settings.calendly_oauth_base_url}/oauth/token", data=data)
    if resp.status_code == 429:
        raise AppError(ErrorCode.PROVIDER_RATE_LIMITED)
    if resp.status_code >= 400:
        raise AppError(ErrorCode.PROVIDER_UNAVAILABLE, "Calendly token exchange failed")
    return resp.json()


async def get_valid_access_token(db: AsyncSession, integration: CalendarIntegration) -> str:
    if integration.status != CalendarIntegrationStatus.CONNECTED:
        raise AppError(ErrorCode.INTEGRATION_NOT_CONNECTED)
    now = datetime.now(UTC)
    if integration.token_expires_at > now + timedelta(seconds=60):
        return decrypt_secret(integration.access_token_encrypted)

    settings = get_settings()
    refresh_token = decrypt_secret(integration.refresh_token_encrypted)
    data = {
        "grant_type": "refresh_token",
        "client_id": settings.calendly_client_id,
        "client_secret": settings.calendly_client_secret,
        "refresh_token": refresh_token,
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(f"{settings.calendly_oauth_base_url}/oauth/token", data=data)
    if resp.status_code == 400 and "invalid_grant" in resp.text:
        integration.status = CalendarIntegrationStatus.REAUTH_REQUIRED
        await db.commit()
        raise AppError(ErrorCode.INTEGRATION_NOT_CONNECTED, "Calendly refresh token expired; reconnection required")
    if resp.status_code == 429:
        raise AppError(ErrorCode.PROVIDER_RATE_LIMITED)
    if resp.status_code >= 400:
        raise AppError(ErrorCode.PROVIDER_UNAVAILABLE, "Calendly token refresh failed")

    tokens = resp.json()
    integration.access_token_encrypted = encrypt_secret(tokens["access_token"])
    integration.refresh_token_encrypted = encrypt_secret(tokens["refresh_token"])
    integration.token_expires_at = now + timedelta(seconds=int(tokens.get("expires_in", 7200)))
    await db.flush()
    return tokens["access_token"]


async def _api_request(
    method: str,
    path: str,
    access_token: str,
    *,
    params: dict | None = None,
    json_body: dict | None = None,
) -> dict:
    settings = get_settings()
    headers = {"Authorization": f"Bearer {access_token}"}
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.request(method, f"{settings.calendly_api_base_url}{path}",
                                    headers=headers, params=params, json=json_body)
    if resp.status_code == 429:
        raise AppError(ErrorCode.PROVIDER_RATE_LIMITED)
    if resp.status_code >= 500:
        raise AppError(ErrorCode.PROVIDER_UNAVAILABLE)
    if resp.status_code >= 400:
        raise AppError(ErrorCode.BAD_REQUEST, f"Calendly API error ({resp.status_code})")
    return resp.json() if resp.content else {}


async def fetch_provider_user(access_token: str) -> dict:
    data = await _api_request("GET", "/users/me", access_token)
    return data.get("resource", data)


async def list_event_types(db: AsyncSession, integration: CalendarIntegration) -> list[dict]:
    token = await get_valid_access_token(db, integration)
    data = await _api_request("GET", "/event_types", token, params={"user": integration.provider_user_uri})
    return data.get("collection", [])


async def fetch_available_times(
    db: AsyncSession,
    integration: CalendarIntegration,
    event_type_uri: str,
    start_time: datetime,
    end_time: datetime,
) -> list[dict]:
    token = await get_valid_access_token(db, integration)
    data = await _api_request(
        "GET",
        "/event_type_available_times",
        token,
        params={
            "event_type": event_type_uri,
            "start_time": start_time.astimezone(UTC).isoformat().replace("+00:00", "Z"),
            "end_time": end_time.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        },
    )
    return data.get("collection", [])


async def cancel_provider_event(
    db: AsyncSession,
    integration: CalendarIntegration,
    event_uri: str,
    reason: str,
) -> None:
    token = await get_valid_access_token(db, integration)
    event_uuid = event_uri.rstrip("/").split("/")[-1]
    await _api_request("POST", f"/scheduled_events/{event_uuid}/cancellation", token, json_body={"reason": reason})


async def create_invitee_booking(
    db: AsyncSession,
    integration: CalendarIntegration,
    event_type_uri: str,
    start_time: datetime,
    candidate_name: str,
    candidate_email: str,
) -> dict:
    """Create a Calendly invitee booking via POST /invitees (Scheduling API)."""
    token = await get_valid_access_token(db, integration)
    payload = {
        "event_type": event_type_uri,
        "start_time": start_time.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "invitee": {
            "name": candidate_name,
            "email": candidate_email,
        },
    }
    data = await _api_request("POST", "/invitees", token, json_body=payload)
    return data.get("resource", data)


async def ensure_user_webhook_subscription(
    db: AsyncSession,
    integration: CalendarIntegration,
    callback_url: str,
) -> dict | None:
    """Create a user-scope webhook subscription for invitee.created and invitee.canceled if missing."""
    if not callback_url.startswith("https://"):
        return None
    token = await get_valid_access_token(db, integration)
    existing = await _api_request(
        "GET",
        "/webhook_subscriptions",
        token,
        params={"scope": "user", "user": integration.provider_user_uri},
    )
    for sub in existing.get("collection", []):
        if sub.get("callback_url") == callback_url and sub.get("state") == "active":
            return sub
    body: dict = {
        "url": callback_url,
        "events": ["invitee.created", "invitee.canceled"],
        "user": integration.provider_user_uri,
        "scope": "user",
    }
    signing_key = get_settings().calendly_webhook_signing_key
    if signing_key:
        body["signing_key"] = signing_key
    data = await _api_request("POST", "/webhook_subscriptions", token, json_body=body)
    return data.get("resource", data)


def verify_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    signing_key = get_settings().calendly_webhook_signing_key
    if not signing_key or not signature_header:
        return False
    parts = dict(item.split("=", 1) for item in signature_header.split(",") if "=" in item)
    timestamp = parts.get("t")
    v1_sig = parts.get("v1")
    if not timestamp or not v1_sig:
        return False
    signed_payload = f"{timestamp}.".encode("utf-8") + raw_body
    expected = hmac.new(signing_key.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, v1_sig)


async def get_connected_integration(db: AsyncSession, user_id: UUID) -> CalendarIntegration | None:
    return await db.scalar(
        select(CalendarIntegration).where(
            CalendarIntegration.user_id == user_id,
            CalendarIntegration.provider == CalendarProvider.CALENDLY,
            CalendarIntegration.status == CalendarIntegrationStatus.CONNECTED,
        )
    )
