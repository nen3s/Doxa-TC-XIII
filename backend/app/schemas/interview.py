"""Scheduling and availability (step 7)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.core.enums import (
    CalendarProvider,
    EvaluationStatus,
    InterviewType,
    InterviewStatus,
)
from app.schemas.common import Request, Response, Slot, TimeRange


class AssignmentIn(Request):
    evaluator_id: UUID
    assigned_skills: list[str] = []


class SlotsPayload(Request):
    proposed_slots: list[TimeRange] = Field(min_length=3, max_length=5)
    location_or_link: str = Field(min_length=1)
    candidate_instructions: str = Field(min_length=1)


class InterviewIn(SlotsPayload):
    application_id: UUID
    interview_type: InterviewType
    evaluator_assignments: list[AssignmentIn] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_evaluators(self):
        ids = [a.evaluator_id for a in self.evaluator_assignments]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate evaluator")
        return self


class RescheduleIn(SlotsPayload):
    reason: str = Field(min_length=1)


class DeclineIn(Request):
    reason: str = Field(min_length=1)


class AssignmentOut(Response):
    evaluator_id: UUID
    assigned_skills: list[str]
    status: EvaluationStatus


class SuggestedQuestion(Request):
    skill: str
    question: str
    rationale: str


class InterviewOut(Response):
    id: UUID
    application_id: UUID
    offer_version_id: UUID
    interview_type: InterviewType
    status: InterviewStatus
    start_at: datetime | None
    end_at: datetime | None
    proposed_slots: list[Slot]
    candidate_constraint_text: str | None
    location_or_link: str
    candidate_instructions: str
    rescheduled_from_id: UUID | None
    evaluators: list[AssignmentOut] = []
    calendar_provider: CalendarProvider | None = None
    provider_event_uri: str | None = None
    provider_invitee_uri: str | None = None
    provider_cancel_url: str | None = None
    provider_reschedule_url: str | None = None
    provider_booking_status: str | None = None


class AvailabilityIn(TimeRange):
    evaluator_id: UUID


class UnavailabilityIn(AvailabilityIn):
    reason: str = Field(min_length=1)


class AvailabilityOut(Response):
    id: UUID
    user_id: UUID
    start_at: datetime
    end_at: datetime
    is_available: bool


class UnavailabilityOut(Response):
    slot: AvailabilityOut
    cancelled_interview_ids: list[UUID]


class FreeSlot(Response):
    start_at: datetime
    end_at: datetime
    source: Literal["CALENDLY", "DOXA"] = "DOXA"
