"""Evaluations, ranking and final decision (steps 7-9)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.core.enums import ApplicationStatus, FinalOutcome, FinalVote, Recommendation
from app.schemas.common import Request, Response


class ScoreIn(Request):
    criterion_id: UUID
    score: float = Field(ge=0)
    comment: str | None = None


class EvaluationIn(Request):
    scores: list[ScoreIn] = Field(min_length=1)
    overall_comment: str = Field(min_length=1)
    recommendation: Recommendation

    @model_validator(mode="after")
    def unique_criteria(self):
        ids = [s.criterion_id for s in self.scores]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate criterion")
        return self


class ScoreOut(Response):
    criterion_id: UUID
    score: float
    comment: str | None


class EvaluationOut(Response):
    id: UUID
    interview_id: UUID
    evaluator_id: UUID
    grid_id: UUID
    overall_comment: str
    recommendation: Recommendation
    submitted_at: datetime
    scores: list[ScoreOut]


class RankedEvaluation(Response):
    evaluator_name: str
    score: float
    recommendation: Recommendation
    overall_comment: str


class RankedCandidate(Response):
    application_id: UUID
    candidate_name: str
    status: ApplicationStatus
    official_score: float
    score_spread: float
    has_divergence: bool
    divergence_reasons: list[str]
    evaluations: list[RankedEvaluation]
    manager_vote: FinalVote
    drh_vote: FinalVote


class RankingOut(Response):
    offer_id: UUID
    grid_id: UUID
    candidates: list[RankedCandidate]


class VoteIn(Request):
    vote: Literal["APPROVE", "REJECT", "REQUEST_COMPLEMENT"]
    comment: str = Field(min_length=1)


class RecordDecisionIn(Request):
    outcome: Literal["SELECTED", "NOT_SELECTED"]
    comment: str = Field(min_length=1)


class FinalDecisionOut(Response):
    application_id: UUID
    drh_vote: FinalVote
    drh_comment: str | None
    drh_voted_at: datetime | None
    manager_vote: FinalVote
    manager_comment: str | None
    manager_voted_at: datetime | None
    final_outcome: FinalOutcome
    record_comment: str | None
    recorded_by: UUID | None
    recorded_at: datetime | None
