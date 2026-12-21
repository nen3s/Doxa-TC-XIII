from typing import Literal, Optional
from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: Optional[str] = None
    offer_id: Optional[str] = None

class ProposedAction(BaseModel):
    action_id: str
    type: str
    summary: str
    diff_rows: list[dict] = []
    payload: dict = {}
    requires_confirmation: bool = True

class AIResponse(BaseModel):
    session_id: str
    message: str
    citations: list[dict] = []
    proposed_action: Optional[ProposedAction] = None

class Intent(BaseModel):
    intent: Literal["RESCHEDULE", "PLAN", "UNAVAILABLE", "QUESTIONS", "OTHER"]
    evaluator_id: Optional[str] = None
    date_range: Optional[str] = None
    candidate_constraint: Optional[str] = None
    interview_id: Optional[str] = None
    offer_id: Optional[str] = None

class Question(BaseModel):
    competence: str
    question: str
    a_observer: str

class Questions(BaseModel):
    questions: list[Question] = Field(min_length=5, max_length=7)
