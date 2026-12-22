from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Role(str, Enum):
    MANAGER = "MANAGER"
    DRH = "DRH"
    RECRUITER = "RECRUITER"
    INTERNAL_EVAL = "INTERNAL_EVALUATOR"
    OP_EVAL = "OPERATIONAL_EVALUATOR"
    CANDIDATE = "CANDIDATE"


class Citation(BaseModel):
    document_id: str
    application_id: str | None = None
    filename: str
    section: str
    page: int | None = None
    excerpt: str
    warning: str | None = None  # ex. "Mention Power BI uniquement dans une formation de 2 jours"


class DiffRow(BaseModel):
    label: str
    before: str
    after: str


class ProposedAction(BaseModel):
    action_id: str
    type: Literal[
        "PLANIFIER",
        "REPROGRAMMER",
        "SIGNALER_INDISPONIBILITE",
        "RESCHEDULE_INTERVIEWS",
        "PLAN_INTERVIEWS",
        "REPORT_UNAVAILABILITY",
    ]
    summary: str
    diff_rows: list[DiffRow] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)
    requires_confirmation: bool = True  # HITL : toujours True

class AIResponse(BaseModel):
    session_id: str
    message: str
    citations: list[Citation] = Field(default_factory=list)
    proposed_action: ProposedAction | None = None
    divergence_summary: dict[str, Any] | None = None


class ChatRequest(BaseModel):
    session_id: str | None = None
    offer_id: str | None = None
    message: str = Field(min_length=1, max_length=4000)

class Intent(BaseModel):
    intent: Literal[
        "PLAN", "RESCHEDULE", "UNAVAILABLE", "QUESTIONS",
        "SEARCH_CV", "DRAFT", "DIVERGENCE", "CLARIFY", "OTHER",
    ]
    # Noms cités par l'utilisateur ; le code les convertit en identifiants.
    offer_name: str | None = None
    candidate_names: list[str] | None = None
    evaluator_name: str | None = None
    with_evaluator_names: list[str] | None = None
    # Identifiants, seulement si l'utilisateur les a écrits.
    offer_id: str | None = None
    interview_id: str | None = None
    application_ids: list[str] | None = None
    evaluator_id: str | None = None
    # Période visée, puis période d'origine des entretiens à déplacer.
    date_range: str | None = None
    date_from: str | None = None
    date_to: str | None = None
    source_from: str | None = None
    source_to: str | None = None
    duration_min: int | None = None
    candidate_constraint: str | None = None
    required_skills: list[str] | None = None
    interview_type: str | None = None
    location_or_link: str | None = None
    candidate_instructions: str | None = None
    reason: str | None = None
    need_text: str | None = None
    search_query: str | None = None
    clarification: str | None = None


class Question(BaseModel):
    competence: str
    question: str
    a_observer: str


class Questions(BaseModel):
    questions: list[Question] = Field(min_length=5, max_length=7)


class ConsensusPoint(BaseModel):
    text: str
    authors: list[str] = Field(default_factory=list)


class DivergencePoint(BaseModel):
    text: str
    parties: list[str] = Field(default_factory=list)


class VerificationPoint(BaseModel):
    text: str
    action_needed: str = ""


class DivergenceSummary(BaseModel):
    consensus_points: list[ConsensusPoint] = Field(default_factory=list)
    divergence_points: list[DivergencePoint] = Field(default_factory=list)
    verification_points: list[VerificationPoint] = Field(default_factory=list)
    summary_text: str = ""
