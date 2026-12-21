"""API v1 router aggregating all 45 core endpoints and 6 Calendly integration routes."""
from fastapi import APIRouter

from app.api.v1.routers import (
    ai_tools,
    applications,
    auth,
    calendly,
    candidate,
    evaluations,
    interviews,
    offers,
    requests,
    system,
)
from app.core.errors import ErrorResponse

errors = {s: {"model": ErrorResponse} for s in (400, 401, 403, 404, 409, 410, 422, 429, 500, 503)}

api_router = APIRouter(prefix="/api/v1", responses=errors)

for sub in (
    auth.router,
    requests.router,
    offers.router,
    candidate.router,
    applications.router,
    interviews.router,
    evaluations.router,
    system.router,
    ai_tools.router,
    calendly.router,
):
    api_router.include_router(sub)
