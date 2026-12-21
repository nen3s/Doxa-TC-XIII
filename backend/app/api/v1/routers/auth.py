"""Endpoints 1-3: Authentication & user directory."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import Role
from app.core.errors import AppError, ErrorCode
from app.core.security import create_access_token, get_current_user, verify_password
from app.db.session import get_session
from app.models.tables import User
from app.schemas import auth as au

router = APIRouter(tags=["auth"])


@router.post("/auth/login", response_model=au.TokenOut)
async def login(payload: au.LoginIn, db: AsyncSession = Depends(get_session)):
    user = await db.scalar(select(User).where(User.email == payload.email.lower(), User.is_active.is_(True)))
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(ErrorCode.INVALID_CREDENTIALS)
    token = create_access_token(user)
    return au.TokenOut(access_token=token, user=au.UserOut.model_validate(user))


@router.get("/auth/me", response_model=au.UserOut)
async def get_me(user: User = Depends(get_current_user)):
    return user


@router.get("/users", response_model=list[au.UserOut])
async def list_users(
    role: Role | None = None,
    skill: str | None = None,
    department: str | None = Query(None),
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
):
    stmt = select(User).where(User.is_active.is_(True))
    if role is not None:
        stmt = stmt.where(User.role == role)
    if department is not None:
        stmt = stmt.where(User.department == department)
    if skill is not None:
        stmt = stmt.where(User.skills.any(skill))
    rows = (await db.scalars(stmt.order_by(User.full_name))).all()
    return list(rows)
