"""Applications, documents and the candidate space (steps 5-7)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.core.enums import (ApplicationStatus, DocumentType, InterviewStatus, InterviewType,
                            ManagerStance)
from app.schemas.common import Request, Response, Slot
from app.schemas.decision import EvaluationOut, FinalDecisionOut
from app.schemas.interview import InterviewOut


class PreselectIn(Request):
    decision: Literal["PRESELECTED", "REJECTED"]
    reason: str = Field(min_length=1)
    # To consult the manager BEFORE deciding, use request-manager-opinion.
    ask_manager: bool = False


class ManagerOpinionIn(Request):
    opinion: str = Field(min_length=1)
    stance: ManagerStance


class CandidateOut(Response):
    id: UUID
    full_name: str
    email: str
    phone: str | None


class DocumentOut(Response):
    id: UUID
    doc_type: DocumentType
    filename: str | None
    mime_type: str | None
    uploaded_at: datetime
    is_purged: bool


class DocumentTextOut(Response):
    document_id: UUID
    filename: str
    doc_type: DocumentType
    extracted_text: str | None


class ApplicationOut(Response):
    id: UUID
    offer_id: UUID
    candidate: CandidateOut
    status: ApplicationStatus
    created_at: datetime
    evaluated_at: datetime | None
    retention_expires_at: datetime | None
    transmitted_at: datetime | None = None
    final_outcome: str | None = None


class ApplicationDetailOut(ApplicationOut):
    preselection_reason: str | None
    manager_opinion: str | None
    manager_stance: ManagerStance | None
    documents: list[DocumentOut]
    interviews: list[InterviewOut]
    evaluations: list[EvaluationOut]  # operational evaluators only receive their own
    final_decision: FinalDecisionOut | None


# Candidate space: simplified statuses, never internal states or unrecorded outcomes.
CandidateStatus = Literal["RECEIVED", "IN_PROGRESS", "NOT_RETAINED", "SELECTED"]


class CandidateInterviewOut(Response):
    id: UUID
    interview_type: InterviewType
    location_or_link: str
    candidate_instructions: str
    status: InterviewStatus
    start_at: datetime | None
    end_at: datetime | None
    proposed_slots: list[Slot]


class CandidateApplicationOut(Response):
    application_id: UUID
    offer_title: str
    status: CandidateStatus
    interviews: list[CandidateInterviewOut]
    documents: list[DocumentOut]


class CandidateSpaceOut(Response):
    full_name: str
    applications: list[CandidateApplicationOut]


class SelectSlotIn(Request):
    interview_id: UUID
    slot_id: str


class RescheduleRequestIn(Request):
    interview_id: UUID
    constraint_text: str = Field(min_length=1, max_length=2000)
