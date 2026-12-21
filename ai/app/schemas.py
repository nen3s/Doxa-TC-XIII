from enum import Enum
from typing import Any, Literal, List

from pydantic import BaseModel, Field


class Role(str, Enum):
    MANAGER = "MANAGER"
    DRH = "DRH"
    RECRUITER = "RECRUITER"
    INTERNAL_EVAL = "INTERNAL_EVAL"
    OP_EVAL = "OP_EVAL"
    CANDIDATE = "CANDIDATE"


class Citation(BaseModel):
    document_id: str
    application_id: str | None = None
    filename: str
    section: str
    excerpt: str
    warning: str | None = None  # ex. "Mention Power BI uniquement dans une formation de 2 jours"


class DiffRow(BaseModel):
    label: str
    before: str
    after: str


class ProposedAction(BaseModel):
    action_id: str
    type: Literal[
        "PLANIFIER", "REPROGRAMMER", "SIGNALER_INDISPONIBILITE", "RESCHEDULE_INTERVIEWS"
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


class ChatRequest(BaseModel):
    session_id: str | None = None
    offer_id: str | None = None
    message: str = Field(min_length=1, max_length=4000)


# --- Modèles pour la synthèse des divergences (Agent 4 - F20) ---


class ConsensusPoint(BaseModel):
    """Point de consensus identifié par les évaluateurs."""
    text: str
    authors: List[str] = Field(default_factory=list)


class DivergencePoint(BaseModel):
    """Point de divergence entre les évaluateurs."""
    text: str
    parties: List[str] = Field(default_factory=list)


class VerificationPoint(BaseModel):
    """Point à vérifier avant décision."""
    text: str
    action_needed: str = ""


class DivergenceSummary(BaseModel):
    """Sortie JSON de synthèse des divergences."""
    consensus_points: List[ConsensusPoint] = Field(default_factory=list)
    divergence_points: List[DivergencePoint] = Field(default_factory=list)
    verification_points: List[VerificationPoint] = Field(default_factory=list)
    summary_text: str = ""