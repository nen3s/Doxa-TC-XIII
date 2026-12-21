"""Audit, notifications, retention and AI tools."""
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, Field

from app.core.enums import InterviewType
from app.schemas.common import Request, Response, TimeRange
from app.schemas.interview import AssignmentIn, InterviewOut, SlotsPayload, SuggestedQuestion


class AuditLogOut(Response):
    id: UUID
    actor_id: UUID | None
    actor_role: str
    action: str
    entity_type: str
    entity_id: UUID
    offer_id: UUID | None
    application_id: UUID | None
    offer_version: str | None
    reason: str | None
    metadata: dict[str, Any] = Field(validation_alias="meta")
    created_at: datetime


class NotificationOut(Response):
    id: UUID
    type: str
    title: str
    body: str
    entity_type: str | None
    entity_id: UUID | None
    is_read: bool
    created_at: datetime


class PurgeOut(Response):
    purged_count: int
    purged_application_ids: list[UUID]


class ChunkIn(Request):
    section: str | None = None
    page: int | None = Field(None, ge=1)
    content: str = Field(min_length=1)
    embedding: list[float]  # length checked against EMBEDDING_DIM


class ChunkUpsertIn(Request):
    document_id: UUID
    chunks: list[ChunkIn] = Field(min_length=1, max_length=500)


class ChunkUpsertOut(Response):
    document_id: UUID
    upserted: int


class RagSearchIn(Request):
    query_embedding: list[float]
    offer_id: UUID | None = None
    top_k: int = Field(5, ge=1, le=50)


class RagHit(Response):
    chunk_id: UUID
    document_id: UUID
    application_id: UUID
    offer_id: UUID
    section: str | None
    page: int | None
    content: str
    distance: float


class SchedulingProposeIn(Request):
    application_ids: list[UUID] = Field(min_length=1)
    required_skills: list[str]
    date_from: AwareDatetime
    date_to: AwareDatetime
    duration_min: int = Field(60, ge=15, le=480)


class Proposal(Response):
    application_id: UUID
    evaluator_ids: list[UUID]
    proposed_slots: list[TimeRange]
    is_fallback: bool = False


class SchedulingProposeOut(Response):
    proposals: list[Proposal]
    unschedulable_application_ids: list[UUID]
    confirmation_token: str
    expires_at: datetime


class CommitItem(SlotsPayload):
    application_id: UUID
    interview_type: InterviewType
    evaluator_assignments: list[AssignmentIn] = Field(min_length=1)


class SchedulingCommitIn(Request):
    confirmation_token: str
    proposals: list[CommitItem] = Field(min_length=1)


class SchedulingCommitOut(Response):
    interviews: list[InterviewOut]


class SuggestedQuestionsIn(Request):
    questions: list[SuggestedQuestion] = Field(min_length=1)
