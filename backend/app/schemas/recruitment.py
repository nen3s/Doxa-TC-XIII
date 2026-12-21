"""Requests, offers, versions, strategy and grids (steps 1-4)."""
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.core.enums import (CriterionCategory, GridStatus, OfferStatus, RequestReason,
                            RequestStatus, SearchChannel, StrategyStatus)
from app.schemas.common import Request, Response


class RequestIn(Request):
    title: str = Field(min_length=1, max_length=255)
    reason: RequestReason
    locations: list[str] = Field(min_length=1)
    headcount: int = Field(ge=1)
    target_date: date | None = None
    missions: str = Field(min_length=1)
    must_have_skills: list[str] = Field(min_length=1)
    learnable_skills: list[str] = []
    submit: bool = False


class RequestPatch(Request):
    title: str | None = Field(None, min_length=1, max_length=255)
    reason: RequestReason | None = None
    locations: list[str] | None = Field(None, min_length=1)
    headcount: int | None = Field(None, ge=1)
    target_date: date | None = None
    missions: str | None = Field(None, min_length=1)
    must_have_skills: list[str] | None = Field(None, min_length=1)
    learnable_skills: list[str] | None = None
    submit: bool = False


class RequestReviewIn(Request):
    decision: Literal["APPROVED", "NEEDS_CLARIFICATION", "REFUSED"]
    comment: str | None = None

    @model_validator(mode="after")
    def comment_required(self):
        if self.decision != "APPROVED" and not self.comment:
            raise ValueError("comment is mandatory for NEEDS_CLARIFICATION and REFUSED")
        return self


class RequestOut(Response):
    id: UUID
    requester_id: UUID
    department_id: UUID
    title: str
    reason: RequestReason
    locations: list[str]
    headcount: int
    target_date: date | None
    missions: str
    must_have_skills: list[str]
    learnable_skills: list[str]
    status: RequestStatus
    drh_comment: str | None
    created_at: datetime
    updated_at: datetime


class VersionIn(Request):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    locations: list[str] = Field(min_length=1)
    qualifications: str = Field(min_length=1)
    conditions: str = Field(min_length=1)


class OfferIn(VersionIn):
    request_id: UUID


class NewVersionIn(VersionIn):
    # False is only accepted while no evaluation and no active interview exists.
    carry_over_grid: bool = True


class VersionOut(Response):
    id: UUID
    offer_id: UUID
    version_number: str
    title: str
    description: str
    locations: list[str]
    qualifications: str
    conditions: str
    is_frozen: bool
    created_by: UUID
    created_at: datetime


class StrategyIn(Request):
    channels: list[SearchChannel] = Field(min_length=1)
    notes: str | None = None


class StrategyReviewIn(Request):
    decision: Literal["APPROVED", "REJECTED"]
    comment: str | None = None

    @model_validator(mode="after")
    def comment_required(self):
        if self.decision == "REJECTED" and not self.comment:
            raise ValueError("comment is mandatory when rejecting")
        return self


class StrategyOut(Response):
    id: UUID
    offer_id: UUID
    channels: list[SearchChannel]
    notes: str | None
    status: StrategyStatus
    validated_by: UUID | None
    drh_comment: str | None


class CriterionIn(Request):
    label: str = Field(min_length=1, max_length=255)
    category: CriterionCategory
    weight: int = Field(gt=0, le=100)
    max_score: int = Field(20, gt=0)


class GridProposeIn(Request):
    criteria: list[CriterionIn] = Field(min_length=1)


class GridRejectIn(Request):
    comment: str = Field(min_length=1)


class CriterionOut(Response):
    id: UUID
    label: str
    category: CriterionCategory
    weight: int
    max_score: int


class GridOut(Response):
    id: UUID
    offer_version_id: UUID
    status: GridStatus
    proposed_by: UUID
    validated_by: UUID | None
    frozen_at: datetime | None
    rejected_at: datetime | None
    drh_comment: str | None
    criteria: list[CriterionOut]


class CloseOfferIn(Request):
    reason: str = Field(min_length=1)


class OfferOut(Response):
    id: UUID
    request_id: UUID
    recruiter_id: UUID
    status: OfferStatus
    current_version: VersionOut | None
    closed_by: UUID | None
    closed_at: datetime | None
    created_at: datetime
    warnings: list[str] = []  # e.g. headcount exceeded (warning only)


class OfferDetailOut(OfferOut):
    versions: list[VersionOut]
    strategy: StrategyOut | None
    grid: GridOut | None
