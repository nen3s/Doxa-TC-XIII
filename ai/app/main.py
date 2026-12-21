import re
import uuid
import logging
import httpx
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from .agents import scheduling
from .backend_client import BackendForbidden, BackendUnavailable
from .config import settings
from .graph import graph
from .guard import current_user, User
from .llm import LLMError
from .routes_ai_a import router as ai_a_router
from .schemas import ChatRequest, AIResponse

logger = logging.getLogger(__name__)
app = FastAPI(title="Doxa AI-B")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(ai_a_router)
SESSIONS: dict[tuple[str, str], list[str]] = {}
SESSION_SKILLS: dict[tuple[str, str], str] = {}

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
    return JSONResponse(
        status_code=503,
        content={"detail": "Service LLM temporairement indisponible"},
    )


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

    history.append(message)
    del history[:-4]
    try:
        out = await graph.ainvoke(
            {
                "user": user,
                "history": history,
                "offer_id": req.offer_id,
                "skill": SESSION_SKILLS.get(session_key),
            }
        )
    except BackendForbidden as exc:
        logger.warning("Backend denied AI chat request: %s", exc)
        raise HTTPException(
            status_code=403,
            detail="Accès refusé par le Backend",
        ) from exc
    except BackendUnavailable as exc:
        logger.exception("Backend unavailable during AI chat")
        raise HTTPException(
            status_code=503,
            detail="Le Backend est temporairement indisponible",
        ) from exc
    except httpx.HTTPError as exc:
        logger.exception("Backend request failed")
        raise HTTPException(
            status_code=502,
            detail="Le Backend est temporairement indisponible",
        ) from exc
    if out.get("action"):
        history.clear()
    return AIResponse(session_id=sid, message=out["message"], proposed_action=out.get("action"))

@app.post("/ai/actions/{action_id}/confirm")
async def confirm(action_id: str, user: User = Depends(current_user)):
    try:
        return {"message": await scheduling.confirm(user, action_id)}
    except scheduling.ActionInProgress:
        raise HTTPException(409, "Cette action est déjà en cours de confirmation")
    except KeyError:
        raise HTTPException(404, "Action inconnue ou déjà traitée")
    except BackendForbidden:
        raise HTTPException(403, "Le Backend a refusé cette action")
    except BackendUnavailable:
        raise HTTPException(503, "Le Backend est temporairement indisponible")
    except httpx.HTTPError:
        raise HTTPException(502, "Le Backend n'a pas confirmé : vérifiez le planning avant de réessayer")

@app.post("/ai/actions/{action_id}/cancel")
def cancel(action_id: str, user: User = Depends(current_user)):
    try:
        scheduling.take(user, action_id)
    except scheduling.ActionInProgress:
        raise HTTPException(409, "Cette action est déjà en cours de confirmation")
    except KeyError:
        raise HTTPException(404, "Action inconnue ou déjà traitée")
    return {"message": "Proposition annulée. Aucune modification."}
