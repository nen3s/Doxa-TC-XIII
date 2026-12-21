"""Phase 0 contract: every endpoint declared with its schemas; handlers answer 501.

Later phases move each operation into its own router module with real logic.
"""
from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from fastapi.security import HTTPBearer

from app.core.enums import ApplicationStatus, InterviewStatus, OfferStatus, RequestStatus, Role
from app.core.errors import AppError, ErrorCode, ErrorResponse
from app.schemas import application as ap
from app.schemas import auth as au
from app.schemas import decision as de
from app.schemas import interview as iv
from app.schemas import recruitment as rc
from app.schemas import system as sy
from app.schemas.common import Page

errors = {s: {"model": ErrorResponse} for s in (401, 403, 404, 409, 410, 422, 501)}
public = APIRouter(prefix="/api/v1", responses=errors)
private = APIRouter(prefix="/api/v1", responses=errors,
                    dependencies=[Depends(HTTPBearer(auto_error=False))])


def todo():
    raise AppError(ErrorCode.NOT_IMPLEMENTED)


def op(router, method: str, path: str, tag: str, endpoint, model=None, status: int = 200, **kw):
    name = f"{method.lower()}_{path.strip('/').replace('/', '_').replace('-', '_').replace('{', '').replace('}', '')}"
    router.add_api_route(path, endpoint, methods=[method], tags=[tag], response_model=model,
                         status_code=status, name=name, operation_id=name, **kw)


def body(schema):
    def endpoint(payload: schema):
        todo()
    return endpoint


def on_id(schema=None):
    if schema is None:
        def endpoint(id: UUID):
            todo()
    else:
        def endpoint(id: UUID, payload: schema):
            todo()
    return endpoint


def empty():
    todo()


# --- Auth & users
op(public, "POST", "/auth/login", "auth", body(au.LoginIn), au.TokenOut)
op(private, "GET", "/auth/me", "auth", empty, au.UserOut)


def list_users(role: Role | None = None, skill: str | None = None, department_id: UUID | None = None):
    todo()


op(private, "GET", "/users", "auth", list_users, list[au.UserOut])


# --- Requests
def list_requests(status: RequestStatus | None = None, department_id: UUID | None = None,
                  page: int = 1, size: int = 20):
    todo()


op(private, "GET", "/requests", "requests", list_requests, Page[rc.RequestOut])
op(private, "POST", "/requests", "requests", body(rc.RequestIn), rc.RequestOut, 201)
op(private, "GET", "/requests/{id}", "requests", on_id(), rc.RequestOut)
op(private, "PATCH", "/requests/{id}", "requests", on_id(rc.RequestPatch), rc.RequestOut)
op(private, "POST", "/requests/{id}/review", "requests", on_id(rc.RequestReviewIn), rc.RequestOut)


# --- Offers & grids
def list_offers(status: OfferStatus | None = None, department_id: UUID | None = None,
                page: int = 1, size: int = 20):
    todo()


op(private, "GET", "/offers", "offers", list_offers, Page[rc.OfferOut])
op(private, "POST", "/offers", "offers", body(rc.OfferIn), rc.OfferDetailOut, 201)
op(private, "GET", "/offers/{id}", "offers", on_id(), rc.OfferDetailOut)
op(private, "POST", "/offers/{id}/versions", "offers", on_id(rc.NewVersionIn), rc.VersionOut, 201)
op(private, "POST", "/offers/{id}/strategy", "offers", on_id(rc.StrategyIn), rc.StrategyOut, 201)
op(private, "POST", "/offers/{id}/strategy/review", "offers", on_id(rc.StrategyReviewIn), rc.StrategyOut)
op(private, "POST", "/offers/{id}/close", "offers", on_id(rc.CloseOfferIn), rc.OfferOut)
op(private, "POST", "/offers/{id}/grid/propose", "grids", on_id(rc.GridProposeIn), rc.GridOut, 201)
op(private, "POST", "/offers/{id}/grid/freeze", "grids", on_id(), rc.GridOut)
op(private, "POST", "/offers/{id}/grid/reject", "grids", on_id(rc.GridRejectIn), rc.GridOut)
op(private, "GET", "/offers/{id}/grid", "grids", on_id(), rc.GridOut)


# --- Applications & documents
def list_applications(id: UUID, status: ApplicationStatus | None = None, q: str | None = None,
                      sort: str = "created_at", order: str = "desc", page: int = 1, size: int = 20):
    todo()


op(private, "GET", "/offers/{id}/applications", "applications", list_applications, Page[ap.ApplicationOut])
op(private, "GET", "/applications/{id}", "applications", on_id(), ap.ApplicationDetailOut)
op(private, "POST", "/applications/{id}/preselect", "applications", on_id(ap.PreselectIn), ap.ApplicationOut)
op(private, "POST", "/applications/{id}/request-manager-opinion", "applications", on_id(), ap.ApplicationOut)
op(private, "POST", "/applications/{id}/manager-opinion", "applications", on_id(ap.ManagerOpinionIn), ap.ApplicationOut)
op(private, "GET", "/documents/{id}/download", "documents", on_id(), response_class=FileResponse)
op(private, "GET", "/documents/{id}/text", "documents", on_id(), ap.DocumentTextOut)


# --- Candidate space (magic link, no JWT)
def magic_space(token: str):
    todo()


def magic_select(token: str, payload: ap.SelectSlotIn):
    todo()


def magic_reschedule(token: str, payload: ap.RescheduleRequestIn):
    todo()


def magic_download(token: str, document_id: UUID):
    todo()


op(public, "GET", "/candidate/magic/{token}", "candidate", magic_space, ap.CandidateSpaceOut)
op(public, "POST", "/candidate/magic/{token}/select-slot", "candidate", magic_select, ap.CandidateInterviewOut)
op(public, "POST", "/candidate/magic/{token}/request-reschedule", "candidate", magic_reschedule, ap.CandidateInterviewOut)
op(public, "GET", "/candidate/magic/{token}/documents/{document_id}/download", "candidate",
   magic_download, response_class=FileResponse)


# --- Scheduling
def list_interviews(offer_id: UUID | None = None, evaluator_id: UUID | None = None,
                    status: InterviewStatus | None = None, from_: date | None = Query(None, alias="from"), to: date | None = None):
    todo()


def free_slots(evaluator_ids: str, date_from: datetime, date_to: datetime, duration_min: int = 60):
    todo()


op(private, "GET", "/interviews", "interviews", list_interviews, list[iv.InterviewOut])
op(private, "POST", "/interviews", "interviews", body(iv.InterviewIn), iv.InterviewOut, 201)
op(private, "PATCH", "/interviews/{id}/reschedule", "interviews", on_id(iv.RescheduleIn), iv.InterviewOut)
op(private, "POST", "/interviews/{id}/decline", "interviews", on_id(iv.DeclineIn), iv.InterviewOut)
op(private, "POST", "/evaluators/availability", "availability", body(iv.AvailabilityIn), iv.AvailabilityOut, 201)
op(private, "POST", "/evaluators/unavailability", "availability", body(iv.UnavailabilityIn), iv.UnavailabilityOut, 201)
op(private, "GET", "/availability/slots", "availability", free_slots, list[iv.FreeSlot])

# --- Evaluation & decision
op(private, "POST", "/interviews/{id}/evaluations", "evaluations", on_id(de.EvaluationIn), de.EvaluationOut, 201)
op(private, "GET", "/offers/{id}/ranking", "evaluations", on_id(), de.RankingOut)
op(private, "POST", "/applications/{id}/transmit-to-drh", "decision", on_id(), ap.ApplicationOut)
op(private, "POST", "/applications/{id}/final-decision/vote", "decision", on_id(de.VoteIn), de.FinalDecisionOut)
op(private, "POST", "/applications/{id}/final-decision/record", "decision", on_id(de.RecordDecisionIn), de.FinalDecisionOut)


# --- Audit, notifications, retention
def audit_logs(offer_id: UUID | None = None, application_id: UUID | None = None, actor_id: UUID | None = None,
               action: str | None = None, from_: datetime | None = Query(None, alias="from"), to: datetime | None = None,
               page: int = 1, size: int = 50):
    todo()


def notifications(unread_only: bool = False):
    todo()


op(private, "GET", "/audit-logs", "audit", audit_logs, Page[sy.AuditLogOut])
op(private, "GET", "/notifications", "notifications", notifications, list[sy.NotificationOut])
op(private, "PATCH", "/notifications/{id}/read", "notifications", on_id(), sy.NotificationOut)
op(private, "POST", "/admin/retention/purge", "admin", empty, sy.PurgeOut)

# --- AI tools (always under the user's JWT)
op(private, "POST", "/ai-tools/chunks/upsert", "ai-tools", body(sy.ChunkUpsertIn), sy.ChunkUpsertOut)
op(private, "POST", "/ai-tools/rag/search", "ai-tools", body(sy.RagSearchIn), list[sy.RagHit])
op(private, "POST", "/ai-tools/scheduling/propose", "ai-tools", body(sy.SchedulingProposeIn), sy.SchedulingProposeOut)
op(private, "POST", "/ai-tools/scheduling/commit", "ai-tools", body(sy.SchedulingCommitIn), sy.SchedulingCommitOut, 201)
op(private, "POST", "/ai-tools/interviews/{id}/suggested-questions", "ai-tools",
   on_id(sy.SuggestedQuestionsIn), iv.InterviewOut)
