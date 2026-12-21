from uuid import UUID

from pydantic import EmailStr, Field

from app.core.enums import Role
from app.schemas.common import Request, Response


class LoginIn(Request):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserOut(Response):
    id: UUID
    email: str
    full_name: str
    role: Role
    department_id: UUID | None
    skills: list[str]


class TokenOut(Response):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
