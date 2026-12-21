"""Routes IA-A : clarification du besoin, RAG et divergences."""
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .agents.divergence_agent import divergence_summary
from .agents.need_agent import draft_offer, draft_request
from .agents.rag_agent import answer_rag
from .guard import User, current_user
from .schemas import AIResponse

router = APIRouter(prefix="/ai", tags=["IA-A"])


class DraftRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class RagRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: str = "rag"
    offer_id: str | None = None


class DivergenceRequest(BaseModel):
    ranking_data: dict[str, Any]
    evaluator_comments: str = ""
    manager_comments: str = ""


def require_roles(*roles: str):
    def check_role(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Accès refusé")
        return user

    return check_role


@router.post(
    "/draft-request",
    response_model=AIResponse,
    description="Agent 1 : structuration du besoin (Manager uniquement)",
)
def api_draft_request(
    payload: DraftRequest,
    user: User = Depends(require_roles("MANAGER")),
):
    result = draft_request(payload.text)
    return AIResponse(
        session_id="sess-draft-request",
        message=result.model_dump_json(indent=2),
    )


@router.post(
    "/draft-offer",
    response_model=AIResponse,
    description="Agent 1 : fiche d'offre (Recruteur uniquement)",
)
def api_draft_offer(
    payload: DraftRequest,
    user: User = Depends(require_roles("RECRUITER")),
):
    need = draft_request(payload.text)
    offer = draft_offer(need)
    return AIResponse(
        session_id="sess-draft-offer",
        message=offer.model_dump_json(indent=2),
    )


@router.post(
    "/rag/search",
    response_model=AIResponse,
    description="Agent 2 : recherche RAG sur le périmètre autorisé",
)
async def api_rag_search(
    payload: RagRequest,
    user: User = Depends(
        require_roles("DRH", "RECRUITER", "OPERATIONAL_EVALUATOR")
    ),
):
    return await answer_rag(
        payload.question,
        offer_id=payload.offer_id,
        token=user.token,
        session_id=payload.session_id,
    )


@router.post(
    "/divergence-summary/{application_id}",
    response_model=AIResponse,
    description="Agent 4 : synthèse d'aide à la décision",
)
def api_divergence_summary(
    application_id: str,
    payload: DivergenceRequest,
    user: User = Depends(require_roles("DRH", "RECRUITER")),
):
    summary = divergence_summary(
        payload.ranking_data,
        payload.evaluator_comments,
        payload.manager_comments,
    )
    return AIResponse(
        session_id=f"sess-divergence-{application_id}",
        message=summary.summary_text,
    )