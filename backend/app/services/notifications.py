"""In-app notifications and Mailpit SMTP email delivery."""
import logging
import smtplib
from email.message import EmailMessage
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.tables import Notification

logger = logging.getLogger(__name__)


async def create_notification(
    db: AsyncSession,
    *,
    user_id: UUID,
    type: str,
    title: str,
    body: str,
    entity_type: str | None = None,
    entity_id: UUID | None = None,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        type=type,
        title=title,
        body=body,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(notif)
    await db.flush()
    return notif


def send_candidate_email(to_email: str, subject: str, body_text: str) -> None:
    """Send transactional email via configured SMTP (Mailpit in local dev)."""
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.smtp_from
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=3) as smtp:
            smtp.send_message(msg)
    except OSError as exc:
        logger.warning("SMTP delivery skipped (%s:%s): %s", settings.smtp_host, settings.smtp_port, exc)
