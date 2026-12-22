import re
import uuid
import logging
import httpx
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .agents import scheduling
from .backend_client import BackendForbidden, BackendRejected, BackendUnavailable
from .config import settings
from .graph import graph
from .guard import current_user, User
from .llm import LLMConfigError, LLMError
from .routes_ai_a import router as ai_a_router
from .schemas import ChatRequest, AIResponse

logger = logging.getLogger(__name__)
if not (settings.llm_api_key and settings.llm_model):
    logger.error("LLM_API_KEY et LLM_MODEL sont obligatoires : l'assistant IA ne répondra pas")
app = FastAPI(title="Doxa AI-B")

# Déclaré avant CORS pour que l'erreur garde ses en-têtes : sans eux, le navigateur n'affiche que « Failed to fetch ».
@app.middleware("http")
async def unexpected_errors(request: Request, call_next):
    try:
        return await call_next(request)
    except Exception:
        logger.exception("Unexpected error on %s", request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Erreur inattendue de l'assistant. Réessayez ou reformulez."},
        )


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(ai_a_router)
SESSIONS: dict[tuple[str, str], list[str]] = {}
SESSION_SKILLS: dict[tuple[str, str], str] = {}
HISTORY_SIZE = 8  # quatre échanges

SKILL_ON = re.compile(
    r"^(?:/skill\s+grill-me|active\s+(?:le\s+mode\s+)?grill\s*me)"
    r"(?:\s*:\s*(.*))?$",
    re.IGNORECASE,
)
SKILL_OFF = re.compile(
    r"^(?:/skill\s+off|stop\s+grill\s*me|désactive\s+(?:le\s+mode\s+)?grill\s*me)$",
    re.IGNORECASE,
)


@app.exception_handler(LLMError)
async def llm_error_handler(request: Request, exc: LLMError) -> JSONResponse:
    logger.error("LLM request failed: %s", exc)
    detail = (
        f"Assistant IA non configuré : {exc}"
        if isinstance(exc, LLMConfigError)
        else "Service LLM temporairement indisponible"
    )
    return JSONResponse(status_code=503, content={"detail": detail})


@app.exception_handler(BackendForbidden)
async def forbidden_handler(request: Request, exc: BackendForbidden) -> JSONResponse:
    logger.warning("Backend denied AI request: %s", exc)
    return JSONResponse(status_code=403, content={"detail": "Vous n'avez pas accès à ces dossiers."})


@app.exception_handler(BackendUnavailable)
async def unavailable_handler(request: Request, exc: BackendUnavailable) -> JSONResponse:
    logger.error("Backend unavailable: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "Le Backend est temporairement indisponible"})


@app.exception_handler(httpx.HTTPError)
async def http_error_handler(request: Request, exc: httpx.HTTPError) -> JSONResponse:
    logger.error("HTTP call failed: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "Le Backend est temporairement indisponible"})


@app.exception_handler(BackendRejected)
async def rejected_handler(request: Request, exc: BackendRejected) -> JSONResponse:
    logger.warning("Backend rejected AI request: %s", exc)
    detail = {
        404: "Élément introuvable dans le Backend.",
        409: "Le Backend a refusé : la situation a changé. Refaites la demande.",
        410: "Ces données ont été supprimées (conservation d'un an dépassée).",
    }.get(exc.status, "Le Backend a refusé la demande : informations invalides.")
    status = exc.status if exc.status in (404, 409, 410) else 422
    return JSONResponse(status_code=status, content={"detail": detail})


@app.get("/ai/health")
def health():
    llm_configured = bool(settings.llm_api_key and settings.llm_model)
    embeddings_configured = bool(settings.llm_api_key and settings.embedding_model)
    return {
        "status": "ok",
        "ready": llm_configured and embeddings_configured,
        "llm_configured": llm_configured,
        "embeddings_configured": embeddings_configured,
        "scheduling_backend_mode": "mock" if settings.mock_backend else "http",
        "rag_backend_mode": "http",
    }

@app.post("/ai/chat", response_model=AIResponse)
async def chat(req: ChatRequest, user: User = Depends(current_user)):
    sid = req.session_id or f"sess-{uuid.uuid4().hex[:8]}"
    session_key = (user.id, sid)
    history = SESSIONS.setdefault(session_key, [])
    message = req.message.strip()

    if SKILL_OFF.fullmatch(message):
        SESSION_SKILLS.pop(session_key, None)
        return AIResponse(session_id=sid, message="Mode « Grill me » désactivé.")

    activation = SKILL_ON.fullmatch(message)
    if activation:
        SESSION_SKILLS[session_key] = "grill_me"
        message = (activation.group(1) or "").strip()
        if not message:
            return AIResponse(
                session_id=sid,
                message=(
                    "Mode « Grill me » activé. Présente ton idée ou ton plan ; "
                    "je vais le challenger avec une question à la fois."
                ),
            )

    # L'historique n'est mis à jour qu'après une réponse : une erreur ne laisse pas de message orphelin.
    turn = [*history, f"Utilisateur : {message}"]
    out = await graph.ainvoke(
        {
            "user": user,
            "history": turn,
            "offer_id": req.offer_id,
            "skill": SESSION_SKILLS.get(session_key),
        }
    )
    if out.get("action"):
        history.clear()
    else:
        history[:] = [*turn, f"Assistant : {out['message'][:500]}"][-HISTORY_SIZE:]
    return AIResponse(
        session_id=sid,
        message=out["message"],
        citations=out.get("citations") or [],
        proposed_action=out.get("action"),
        divergence_summary=out.get("divergence_summary"),
    )

@app.post("/ai/actions/{action_id}/confirm")
async def confirm(action_id: str, user: User = Depends(current_user)):
    try:
        return {"message": await scheduling.confirm(user, action_id)}
    except scheduling.ActionInProgress:
        raise HTTPException(409, "Cette action est déjà en cours de confirmation")
    except KeyError:
        raise HTTPException(404, "Proposition expirée ou déjà traitée. Refaites la demande.")
    except (BackendForbidden, BackendRejected):
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Le Backend n'a pas confirmé : vérifiez le planning avant de réessayer") from exc

@app.post("/ai/actions/{action_id}/cancel")
def cancel(action_id: str, user: User = Depends(current_user)):
    try:
        scheduling.take(user, action_id)
    except scheduling.ActionInProgress:
        raise HTTPException(409, "Cette action est déjà en cours de confirmation")
    except KeyError:
        raise HTTPException(404, "Proposition expirée ou déjà traitée.")
    return {"message": "Proposition annulée. Aucune modification."}
