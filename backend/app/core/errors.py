"""Frozen error codes. Every error body is {"detail": str, "code": ErrorCode}."""
from enum import Enum

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException


class ErrorCode(str, Enum):
    def __new__(cls, value: str, status: int, message: str):
        obj = str.__new__(cls, value)
        obj._value_ = value
        obj.status = status
        obj.message = message
        return obj

    BAD_REQUEST = "BAD_REQUEST", 400, "Bad request"
    UNAUTHENTICATED = "UNAUTHENTICATED", 401, "Authentication required"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS", 401, "Invalid email or password"
    INVALID_MAGIC_LINK = "INVALID_MAGIC_LINK", 401, "Invalid or revoked link"
    FORBIDDEN = "FORBIDDEN", 403, "Access denied"
    OFFER_CLOSED_ACCESS_REVOKED = "OFFER_CLOSED_ACCESS_REVOKED", 403, "Offer is closed; access revoked"
    NOT_FOUND = "NOT_FOUND", 404, "Resource not found"
    CONFLICT = "CONFLICT", 409, "Conflict"
    INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION", 409, "Transition not allowed from current status"
    VERSION_FROZEN = "VERSION_FROZEN", 409, "Version is frozen"
    OFFER_CLOSED = "OFFER_CLOSED", 409, "Offer is closed"
    GRID_NOT_FROZEN = "GRID_NOT_FROZEN", 409, "A frozen evaluation grid is required"
    GRID_LOCKED = "GRID_LOCKED", 409, "Grid can no longer be changed"
    SLOT_UNAVAILABLE = "SLOT_UNAVAILABLE", 409, "Slot is no longer available"
    DUPLICATE_RESOURCE = "DUPLICATE_RESOURCE", 409, "Resource already exists"
    CONFIRMATION_TOKEN_INVALID = "CONFIRMATION_TOKEN_INVALID", 409, "Invalid, expired or used confirmation token"
    INTEGRATION_NOT_CONNECTED = "INTEGRATION_NOT_CONNECTED", 409, "Calendar integration is not connected"
    OAUTH_STATE_INVALID = "OAUTH_STATE_INVALID", 400, "Invalid or expired OAuth state"
    INVALID_WEBHOOK_SIGNATURE = "INVALID_WEBHOOK_SIGNATURE", 401, "Invalid webhook signature"
    PROVIDER_RATE_LIMITED = "PROVIDER_RATE_LIMITED", 429, "External calendar provider rate limit exceeded"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE", 503, "External calendar provider unavailable"
    STORAGE_UNAVAILABLE = "STORAGE_UNAVAILABLE", 503, "Document storage is unavailable"
    RESOURCE_PURGED = "RESOURCE_PURGED", 410, "Data was purged under the retention policy"
    VALIDATION_ERROR = "VALIDATION_ERROR", 422, "Validation error"
    GRID_WEIGHTS_INVALID = "GRID_WEIGHTS_INVALID", 422, "Criteria weights must sum to 100"
    SCORE_OUT_OF_RANGE = "SCORE_OUT_OF_RANGE", 422, "Score out of range"
    INCOMPLETE_GRID = "INCOMPLETE_GRID", 422, "All grid criteria must be scored"
    INTERNAL_ERROR = "INTERNAL_ERROR", 500, "Internal server error"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED", 501, "Not implemented yet"


class ErrorResponse(BaseModel):
    detail: str
    code: str


class AppError(Exception):
    def __init__(self, code: ErrorCode, detail: str | None = None):
        self.code = code
        self.detail = detail or code.message
        super().__init__(self.detail)


def _body(status: int, detail: str, code: str) -> JSONResponse:
    return JSONResponse({"detail": detail, "code": code}, status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return _body(exc.code.status, exc.detail, exc.code.value)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        # Never echo submitted input back (it can contain passwords or personal data).
        msg = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
        return _body(422, msg, ErrorCode.VALIDATION_ERROR.value)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        code = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND"}.get(exc.status_code, "BAD_REQUEST")
        return _body(exc.status_code, str(exc.detail), code)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, __: Exception):
        return _body(500, ErrorCode.INTERNAL_ERROR.message, ErrorCode.INTERNAL_ERROR.value)
