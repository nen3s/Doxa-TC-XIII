"""JWT auth, password hashing, HMAC magic-link tokens, and Fernet credential encryption."""
import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.enums import OfferStatus, Role
from app.core.errors import AppError, ErrorCode
from app.db.session import get_session
from app.models.tables import Application, Candidate, JobOffer, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "role": user.role.value,
        "department": user.department,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise AppError(ErrorCode.UNAUTHENTICATED, "Invalid or expired token") from exc


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_session),
) -> User:
    if not creds or not creds.credentials:
        raise AppError(ErrorCode.UNAUTHENTICATED)
    payload = decode_access_token(creds.credentials)
    sub = payload.get("sub")
    if not sub:
        raise AppError(ErrorCode.UNAUTHENTICATED)
    try:
        user_id = UUID(sub)
    except ValueError as exc:
        raise AppError(ErrorCode.UNAUTHENTICATED) from exc
    user = await db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if not user:
        raise AppError(ErrorCode.UNAUTHENTICATED, "User not found or inactive")
    return user


def require_roles(*roles: Role):
    async def _dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise AppError(ErrorCode.FORBIDDEN)
        return user
    return _dep


# --- HMAC-signed candidate magic-link tokens (recalculable, no plaintext DB storage) ---

def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def create_magic_token(candidate_id: UUID, application_id: UUID, expires_at: datetime | None = None) -> str:
    settings = get_settings()
    if expires_at is None:
        expires_at = datetime.now(UTC) + timedelta(days=30)
    payload = {
        "cid": str(candidate_id),
        "aid": str(application_id),
        "exp": int(expires_at.timestamp()),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    body = _b64u_encode(raw)
    sig = hmac.new(settings.magic_link_secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64u_encode(sig)}"


def verify_magic_token(token: str) -> tuple[UUID, UUID]:
    settings = get_settings()
    try:
        body, sig_b64 = token.split(".", 1)
    except ValueError as exc:
        raise AppError(ErrorCode.INVALID_MAGIC_LINK) from exc
    expected_sig = hmac.new(
        settings.magic_link_secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256
    ).digest()
    try:
        actual_sig = _b64u_decode(sig_b64)
    except Exception as exc:
        raise AppError(ErrorCode.INVALID_MAGIC_LINK) from exc
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise AppError(ErrorCode.INVALID_MAGIC_LINK)
    try:
        payload = json.loads(_b64u_decode(body).decode("utf-8"))
        exp = int(payload["exp"])
        if datetime.now(UTC).timestamp() > exp:
            raise AppError(ErrorCode.INVALID_MAGIC_LINK, "Magic link has expired")
        return UUID(payload["cid"]), UUID(payload["aid"])
    except AppError:
        raise
    except Exception as exc:
        raise AppError(ErrorCode.INVALID_MAGIC_LINK) from exc


async def get_magic_context(
    token: str,
    db: AsyncSession = Depends(get_session),
) -> tuple[Candidate, Application, JobOffer]:
    candidate_id, application_id = verify_magic_token(token)
    candidate = await db.scalar(select(Candidate).where(Candidate.id == candidate_id))
    application = await db.scalar(
        select(Application).where(Application.id == application_id, Application.candidate_id == candidate_id)
    )
    if not candidate or not application:
        raise AppError(ErrorCode.INVALID_MAGIC_LINK)
    if application.is_purged:
        raise AppError(ErrorCode.RESOURCE_PURGED)
    offer = await db.scalar(select(JobOffer).where(JobOffer.id == application.offer_id))
    if not offer:
        raise AppError(ErrorCode.INVALID_MAGIC_LINK)
    if offer.status == OfferStatus.CLOSED:
        raise AppError(ErrorCode.OFFER_CLOSED_ACCESS_REVOKED)
    return candidate, application, offer


# --- AI scheduling HITL confirmation tokens ---

def create_confirmation_token(user_id: UUID, application_ids: list[UUID]) -> tuple[str, datetime]:
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.ai_confirmation_ttl_minutes)
    payload = {
        "purpose": "ai_scheduling_commit",
        "uid": str(user_id),
        "aids": [str(a) for a in application_ids],
        "jti": str(uuid4()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM), expires_at


def verify_confirmation_token(token: str, user_id: UUID) -> dict:
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise AppError(ErrorCode.CONFIRMATION_TOKEN_INVALID) from exc
    if payload.get("purpose") != "ai_scheduling_commit" or payload.get("uid") != str(user_id):
        raise AppError(ErrorCode.CONFIRMATION_TOKEN_INVALID)
    return payload


# --- Fernet encryption for Calendly OAuth tokens ---

def _fernet() -> Fernet:
    settings = get_settings()
    raw_key = settings.calendly_token_encryption_key or settings.jwt_secret
    digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise AppError(ErrorCode.INTERNAL_ERROR, "Failed to decrypt stored credential") from exc
