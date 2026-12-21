"""Calendly OAuth integration and webhook schemas (PRD §9)."""
from datetime import datetime
from typing import Literal

from app.core.enums import CalendarIntegrationStatus, CalendarProvider
from app.schemas.common import Response


class CalendlyStatusOut(Response):
    provider: CalendarProvider = CalendarProvider.CALENDLY
    status: CalendarIntegrationStatus
    provider_user_uri: str | None = None
    provider_organization_uri: str | None = None
    scopes: list[str] = []
    token_expires_at: datetime | None = None
    updated_at: datetime | None = None


class CalendlyDisconnectOut(Response):
    provider: CalendarProvider = CalendarProvider.CALENDLY
    status: CalendarIntegrationStatus


class CalendlyEventTypeOut(Response):
    uri: str
    name: str
    slug: str | None = None
    duration_minutes: int
    scheduling_url: str | None = None
    active: bool = True


class CalendlyWebhookAckOut(Response):
    received: bool = True
    event_id: str | None = None
    status: Literal["RECEIVED", "PROCESSED", "FAILED", "IGNORED"]
