"""Evaluations, ranking and final decision (steps 7-9)."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.core.enums import (
    ApplicationStatus,
    EvaluationStatus,
    FinalOutcome,
    FinalVote,
    Recommendation,
)
from app.schemas.common import Request, Response
from app.schemas.interview import SuggestedQuestion


class ScoreIn(Request):
    criterion_id: UUID
    score: float = Field(ge=0)
    comment: str | None = None


class EvaluationPutIn(Request):
    scores: list[ScoreIn] = Field(min_length=1)
    overall_comment: str | None = None
    recommendation: Recommendation | None = None
    submit: bool = False

    @model_validator(mode="after")
    def validate_submission(self):
        ids = [s.criterion_id for s in self.scores]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate criterion")
        if self.submit and (not self.overall_comment or self.recommendation is None):
            raise ValueError("overall_comment and recommendation are required when submitting")
        return self


class ScoreOut(Response):
    criterion_id: UUID
    score: float
    comment: str | None


class EvaluationOut(Response):
    id: UUID
    interview_id: UUID
    evaluator_id: UUID
    offer_version_id: UUID
    assigned_skills: list[str]
    status: EvaluationStatus
    ai_suggested_questions: list[SuggestedQuestion] = []
    overall_comment: str | None
    recommendation: Recommendation | None
    submitted_at: datetime | None
    scores: list[ScoreOut] = []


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
    candidates: list[RankedCandidate]


class VoteIn(Request):
    vote: Literal["APPROVE", "REJECT", "REQUEST_COMPLEMENT"]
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
    decision_recorded_by: UUID | None
    decision_recorded_at: datetime | None
