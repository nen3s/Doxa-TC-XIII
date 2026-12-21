"""The 15 core ERD tables plus calendar_integrations (16 tables total)."""
from datetime import date, datetime
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (CheckConstraint as CK, ForeignKey, Index, Numeric, String, Text,
                        UniqueConstraint as UQ, text)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core import enums as E
from app.core.config import get_settings
from app.db.base import Base, Created, Updated, UUIDPk, pg_enum

__all__ = [
    "User", "RecruitmentRequest", "JobOffer", "JobOfferVersion", "EvaluationCriterion",
    "Candidate", "Application", "Document", "DocumentChunk", "AvailabilitySlot",
    "Interview", "Evaluation", "EvaluationScore", "Notification", "AuditLog",
    "CalendarIntegration",
]

EMPTY_ARRAY = text("'{}'")
FALSE = text("false")


def fk(target: str, *, ondelete: str | None = None, **kw):
    kw.setdefault("index", True)
    return mapped_column(ForeignKey(target, ondelete=ondelete), **kw)


def strings(default: bool = False):
    return mapped_column(ARRAY(Text), server_default=EMPTY_ARRAY if default else None)


class User(UUIDPk, Created, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[E.Role] = mapped_column(pg_enum(E.Role, "role"), index=True)
    department: Mapped[str | None] = mapped_column(String(100))
    skills: Mapped[list[str]] = strings(default=True)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class RecruitmentRequest(UUIDPk, Updated, Base):
    __tablename__ = "recruitment_requests"
    __table_args__ = (CK("headcount > 0", name="headcount_positive"),)
    requester_id: Mapped[UUID] = fk("users.id")
    department: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(255))
    reason: Mapped[E.RequestReason] = mapped_column(pg_enum(E.RequestReason, "request_reason"))
    locations: Mapped[list[str]] = strings()
    headcount: Mapped[int]
    target_date: Mapped[date | None]
    missions: Mapped[str] = mapped_column(Text)
    must_have_skills: Mapped[list[str]] = strings()
    learnable_skills: Mapped[list[str]] = strings(default=True)
    proposed_criteria: Mapped[list[dict]] = mapped_column(JSONB, server_default=text("'[]'"))
    status: Mapped[E.RequestStatus] = mapped_column(
        pg_enum(E.RequestStatus, "request_status"), server_default="DRAFT", index=True)
    drh_comment: Mapped[str | None] = mapped_column(Text)


class JobOffer(UUIDPk, Created, Base):
    __tablename__ = "job_offers"
    request_id: Mapped[UUID] = fk("recruitment_requests.id", unique=True, index=False)
    recruiter_id: Mapped[UUID] = fk("users.id")
    status: Mapped[E.OfferStatus] = mapped_column(
        pg_enum(E.OfferStatus, "offer_status"), server_default="DRAFT", index=True)
    current_version_id: Mapped[UUID | None] = mapped_column(ForeignKey(
        "job_offer_versions.id", use_alter=True, name="fk_job_offers_current_version_id"))
    strategy_channels: Mapped[list[E.SearchChannel]] = mapped_column(
        ARRAY(pg_enum(E.SearchChannel, "search_channel")), server_default=EMPTY_ARRAY)
    strategy_notes: Mapped[str | None] = mapped_column(Text)
    strategy_status: Mapped[E.StrategyStatus] = mapped_column(
        pg_enum(E.StrategyStatus, "strategy_status"), server_default="PROPOSED")
    strategy_validated_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    strategy_drh_comment: Mapped[str | None] = mapped_column(Text)
    grid_validated_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    grid_frozen_at: Mapped[datetime | None]
    closed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    closed_at: Mapped[datetime | None]


class JobOfferVersion(UUIDPk, Created, Base):
    __tablename__ = "job_offer_versions"
    __table_args__ = (UQ("offer_id", "version_number"),)
    offer_id: Mapped[UUID] = fk("job_offers.id", index=False)
    version_number: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    locations: Mapped[list[str]] = strings()
    qualifications: Mapped[str] = mapped_column(Text)
    conditions: Mapped[str] = mapped_column(Text)
    is_frozen: Mapped[bool] = mapped_column(server_default=FALSE)
    created_by: Mapped[UUID] = fk("users.id", index=False)


class EvaluationCriterion(UUIDPk, Base):
    __tablename__ = "evaluation_criteria"
    __table_args__ = (CK("weight > 0 AND weight <= 100", name="weight_range"),
                      CK("max_score > 0", name="max_score_positive"))
    offer_id: Mapped[UUID] = fk("job_offers.id", ondelete="CASCADE")
    label: Mapped[str] = mapped_column(String(255))
    category: Mapped[E.CriterionCategory] = mapped_column(pg_enum(E.CriterionCategory, "criterion_category"))
    weight: Mapped[int]
    max_score: Mapped[int] = mapped_column(server_default=text("20"))


class Candidate(UUIDPk, Created, Base):
    __tablename__ = "candidates"
    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    anonymized_at: Mapped[datetime | None]


class Application(UUIDPk, Created, Base):
    __tablename__ = "applications"
    __table_args__ = (UQ("offer_id", "candidate_id"),
                      Index(None, "retention_expires_at", postgresql_where=text("NOT is_purged")))
    offer_id: Mapped[UUID] = fk("job_offers.id", index=False)
    candidate_id: Mapped[UUID] = fk("candidates.id")
    status: Mapped[E.ApplicationStatus] = mapped_column(
        pg_enum(E.ApplicationStatus, "application_status"), server_default="RECEIVED", index=True)
    preselection_reason: Mapped[str | None] = mapped_column(Text)
    preselected_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    manager_opinion: Mapped[str | None] = mapped_column(Text)
    manager_stance: Mapped[E.ManagerStance | None] = mapped_column(pg_enum(E.ManagerStance, "manager_stance"))
    manager_opinion_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    transmitted_at: Mapped[datetime | None]
    drh_vote: Mapped[E.FinalVote] = mapped_column(pg_enum(E.FinalVote, "final_vote"), server_default="PENDING")
    drh_comment: Mapped[str | None] = mapped_column(Text)
    drh_voted_at: Mapped[datetime | None]
    manager_vote: Mapped[E.FinalVote] = mapped_column(pg_enum(E.FinalVote, "final_vote"), server_default="PENDING")
    manager_comment: Mapped[str | None] = mapped_column(Text)
    manager_voted_at: Mapped[datetime | None]
    final_outcome: Mapped[E.FinalOutcome] = mapped_column(
        pg_enum(E.FinalOutcome, "final_outcome"), server_default="PENDING")
    decision_recorded_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    decision_recorded_at: Mapped[datetime | None]
    evaluated_at: Mapped[datetime | None]
    retention_expires_at: Mapped[datetime | None]
    is_purged: Mapped[bool] = mapped_column(server_default=FALSE)


class Document(UUIDPk, Base):
    """After a purge the row stays as an empty marker so downloads answer 410."""
    __tablename__ = "documents"
    __table_args__ = (
        CK("is_purged OR (filename IS NOT NULL AND storage_path IS NOT NULL AND mime_type IS NOT NULL)",
           name="live_has_file"),
        CK("NOT is_purged OR (filename IS NULL AND storage_path IS NULL AND extracted_text IS NULL)",
           name="purged_is_empty"),
    )
    application_id: Mapped[UUID] = fk("applications.id", ondelete="CASCADE")
    doc_type: Mapped[E.DocumentType] = mapped_column(pg_enum(E.DocumentType, "document_type"))
    filename: Mapped[str | None] = mapped_column(String(255))
    storage_path: Mapped[str | None] = mapped_column(Text)
    mime_type: Mapped[str | None] = mapped_column(String(100))
    extracted_text: Mapped[str | None] = mapped_column(Text)
    uploaded_at: Mapped[datetime] = mapped_column(server_default=text("now()"))
    is_purged: Mapped[bool] = mapped_column(server_default=FALSE)
    purged_at: Mapped[datetime | None]


class DocumentChunk(UUIDPk, Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        Index("ix_document_chunks_embedding_hnsw", "embedding", postgresql_using="hnsw",
              postgresql_ops={"embedding": "vector_cosine_ops"}),
    )
    document_id: Mapped[UUID] = fk("documents.id", ondelete="CASCADE")
    section: Mapped[str | None] = mapped_column(String(255))
    page: Mapped[int | None]
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(get_settings().embedding_dim))


class AvailabilitySlot(UUIDPk, Base):
    __tablename__ = "availability_slots"
    __table_args__ = (CK("end_at > start_at", name="time_order"), Index(None, "user_id", "start_at"))
    user_id: Mapped[UUID] = fk("users.id", index=False)
    start_at: Mapped[datetime]
    end_at: Mapped[datetime]
    is_available: Mapped[bool]
    reason: Mapped[str | None] = mapped_column(Text)


class Interview(UUIDPk, Updated, Base):
    __tablename__ = "interviews"
    __table_args__ = (
        CK("(start_at IS NULL) = (end_at IS NULL) AND (end_at IS NULL OR end_at > start_at)",
           name="time_order"),
        Index(None, "provider_event_uri"),
        Index(None, "provider_invitee_uri"),
    )
    application_id: Mapped[UUID] = fk("applications.id")
    offer_version_id: Mapped[UUID] = fk("job_offer_versions.id")
    interview_type: Mapped[E.InterviewType] = mapped_column(pg_enum(E.InterviewType, "interview_type"))
    start_at: Mapped[datetime | None]
    end_at: Mapped[datetime | None]
    proposed_slots: Mapped[list[dict]] = mapped_column(JSONB, server_default=text("'[]'"))
    candidate_constraint_text: Mapped[str | None] = mapped_column(Text)
    location_or_link: Mapped[str] = mapped_column(Text)
    candidate_instructions: Mapped[str] = mapped_column(Text)
    status: Mapped[E.InterviewStatus] = mapped_column(
        pg_enum(E.InterviewStatus, "interview_status"), server_default="PROPOSED", index=True)
    scheduled_by: Mapped[UUID] = fk("users.id", index=False)
    rescheduled_from_id: Mapped[UUID | None] = mapped_column(ForeignKey("interviews.id"))
    calendar_provider: Mapped[E.CalendarProvider | None] = mapped_column(
        pg_enum(E.CalendarProvider, "calendar_provider"))
    provider_event_uri: Mapped[str | None] = mapped_column(Text)
    provider_invitee_uri: Mapped[str | None] = mapped_column(Text)
    provider_cancel_url: Mapped[str | None] = mapped_column(Text)
    provider_reschedule_url: Mapped[str | None] = mapped_column(Text)
    provider_booking_status: Mapped[str | None] = mapped_column(String(64))


class Evaluation(UUIDPk, Base):
    __tablename__ = "evaluations"
    __table_args__ = (UQ("interview_id", "evaluator_id"),)
    interview_id: Mapped[UUID] = fk("interviews.id", index=False)
    evaluator_id: Mapped[UUID] = fk("users.id")
    offer_version_id: Mapped[UUID] = fk("job_offer_versions.id")
    assigned_skills: Mapped[list[str]] = strings(default=True)
    status: Mapped[E.EvaluationStatus] = mapped_column(
        pg_enum(E.EvaluationStatus, "evaluation_status"), server_default="ASSIGNED")
    ai_suggested_questions: Mapped[list[dict]] = mapped_column(JSONB, server_default=text("'[]'"))
    overall_comment: Mapped[str | None] = mapped_column(Text)
    recommendation: Mapped[E.Recommendation | None] = mapped_column(pg_enum(E.Recommendation, "recommendation"))
    submitted_at: Mapped[datetime | None]


class EvaluationScore(UUIDPk, Base):
    __tablename__ = "evaluation_scores"
    __table_args__ = (UQ("evaluation_id", "criterion_id"), CK("score >= 0", name="score_positive"))
    evaluation_id: Mapped[UUID] = fk("evaluations.id", ondelete="CASCADE", index=False)
    criterion_id: Mapped[UUID] = fk("evaluation_criteria.id")
    score: Mapped[float] = mapped_column(Numeric(5, 2))
    comment: Mapped[str | None] = mapped_column(Text)


class Notification(UUIDPk, Created, Base):
    __tablename__ = "notifications"
    user_id: Mapped[UUID] = fk("users.id")
    type: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str | None] = mapped_column(String(64))
    entity_id: Mapped[UUID | None]
    is_read: Mapped[bool] = mapped_column(server_default=FALSE)


class AuditLog(UUIDPk, Created, Base):
    """Append-only (database triggers). No foreign keys, so history outlives its subjects."""
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index(None, "entity_type", "entity_id"),
        Index(None, "offer_id", "created_at"),
        Index(None, "application_id", "created_at"),
        Index("uq_audit_logs_confirmation_jti", text("(metadata ->> 'confirmation_jti')"), unique=True,
              postgresql_where=text("action = 'AI_SCHEDULING_COMMIT'")),
    )
    actor_id: Mapped[UUID | None] = mapped_column(index=True)
    actor_role: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[UUID]
    offer_id: Mapped[UUID | None]
    application_id: Mapped[UUID | None]
    offer_version: Mapped[str | None] = mapped_column(String(20))
    reason: Mapped[str | None] = mapped_column(Text)
    meta: Mapped[dict] = mapped_column("metadata", JSONB, server_default=text("'{}'"))


class CalendarIntegration(UUIDPk, Updated, Base):
    __tablename__ = "calendar_integrations"
    __table_args__ = (UQ("user_id", "provider"),)
    user_id: Mapped[UUID] = fk("users.id")
    provider: Mapped[E.CalendarProvider] = mapped_column(
        pg_enum(E.CalendarProvider, "calendar_provider"), server_default="CALENDLY")
    provider_user_uri: Mapped[str] = mapped_column(Text)
    provider_organization_uri: Mapped[str | None] = mapped_column(Text)
    access_token_encrypted: Mapped[str] = mapped_column(Text)
    refresh_token_encrypted: Mapped[str] = mapped_column(Text)
    token_expires_at: Mapped[datetime] = mapped_column(index=True)
    scopes: Mapped[list[str]] = strings(default=True)
    status: Mapped[E.CalendarIntegrationStatus] = mapped_column(
        pg_enum(E.CalendarIntegrationStatus, "calendar_integration_status"),
        server_default="CONNECTED", index=True)
