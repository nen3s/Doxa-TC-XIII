"""Routes IA-A pour FastAPI.
"""
import sys
import os

# Chemin racine IA pour les imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from fastapi import APIRouter, Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ai.app.config import settings
from ai.app.schemas import AIResponse
from ai.app.agents.need_agent import draft_request, draft_offer
from ai.app.agents.divergence_agent import divergence_summary
from ai.app.agents.rag_agent import answer_rag
from ai.app.backend_client import BackendClient, BackendForbidden, BackendUnavailable

router = APIRouter(prefix="/ai", tags=["IA-A"])
bearer_scheme = HTTPBearer(auto_error=False)


def _get_token(credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme)) -> str:
    """Extrait le token de l'en-tête Authorization.
    
    Lève 401 seulement si le token est totalement manquant.
    """
    if credentials is None or credentials.credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token d'authentification manquant",
        )
    return credentials.credentials


@router.post("/draft-request", response_model=AIResponse, description="Agent 1 : structuration besoin")
async def api_draft_request(
    text: str,
    token: str = Depends(_get_token),
):
    """Endpoint POST /ai/draft-request."""
    try:
        need = draft_request(text)
        return AIResponse(
            session_id="sess-draft-request",
            message="Besoin structuré avec succès",
            citations=[],
            proposed_action=None,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la structuration du besoin : {str(e)}",
        )


@router.post("/draft-offer", response_model=AIResponse, description="Agent 1 : fiche d'offre")
async def api_draft_offer(
    # In un scénario complet, on recevrait DraftRequestOut, mais pour l'instant on accepte du texte
    text: str,
    token: str = Depends(_get_token),
):
    """Endpoint POST /ai/draft-offer."""
    try:
        need = draft_request(text)
        offer = need  # simplification : on réutilise la structuration
        return AIResponse(
            session_id="sess-draft-offer",
            message="Fiche d'offre générée avec succès",
            citations=[],
            proposed_action=None,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de la génération de l'offre : {str(e)}",
        )


@router.post(
    "/divergence-summary/{application_id}",
    response_model=AIResponse,
    description="Agent 4 : synthèse des divergences",
)
async def api_divergence_summary(
    application_id: str,
    token: str = Depends(_get_token),
):
    """Endpoint POST /ai/divergence-summary/{application_id}."""
    try:
        ranking_data = {
            "scores": {"Évaluateur1": 85, "Manager": 78},
            "has_divergence": True,
        }
        evaluator_comments = "L'évaluateur note de solides compétences techniques."
        manager_comments = "Le manager soulève des préoccupations concernant l'adéquation métier."
        
        summary = divergence_summary(ranking_data, evaluator_comments, manager_comments)
        
        return AIResponse(
            session_id=f"sess-divergence-{application_id}",
            message=summary.summary_text,
            citations=[],
            proposed_action=None,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur : {str(e)}",
        )


@router.get("/health", response_model=dict, description="Santé du service IA-A")
async def api_health():
    """Endpoint GET /ai/health."""
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "embedding_dim": settings.embedding_dim,
    }