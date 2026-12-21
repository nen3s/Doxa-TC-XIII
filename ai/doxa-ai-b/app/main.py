import uuid
import re
import httpx
from fastapi import FastAPI, Depends, HTTPException
from .agents import scheduling
from .graph import graph
from .guard import current_user, User
from .llm import LLMError
from .schemas import ChatRequest, AIResponse

app = FastAPI(title="Doxa AI-B")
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

@app.get("/ai/health")
def health():
    return {"status": "ok"}

@app.post("/ai/chat", response_model=AIResponse)
async def chat(req: ChatRequest, user: User = Depends(current_user)):
    sid = req.session_id or f"sess-{uuid.uuid4().hex[:8]}"
    session_key = (user.id, sid)
    history = SESSIONS.setdefault(session_key, [])
    message = req.message.strip()

    if SKILL_OFF.fullmatch(message):
        SESSION_SKILLS.pop(session_key, None)
        return AIResponse(
            session_id=sid,
            message="Mode « Grill me » désactivé.",
        )

    activation = SKILL_ON.fullmatch(message)
    if activation:
        SESSION_SKILLS[session_key] = "grill_me"
        message = (activation.group(1) or "").strip()
        if not message:
            return AIResponse(
                session_id=sid,
                message="Mode « Grill me » activé. Présente ton idée ou ton plan ; je vais le challenger avec une question à la fois.",
            )

    history.append(message)
    del history[:-4]
    try:
        out = await graph.ainvoke({
            "user": user,
            "history": history,
            "offer_id": req.offer_id,
            "skill": SESSION_SKILLS.get(session_key),
        })
    except LLMError as e:
        print("LLM:", e)
        return AIResponse(session_id=sid, message="Le service IA est momentanément indisponible. Réessayez.")
    except (httpx.HTTPError, ValueError) as e:
        print("Backend:", e)
        return AIResponse(session_id=sid, message="Impossible de récupérer les données nécessaires.")
    if out.get("action"):
        history.clear()
    return AIResponse(session_id=sid, message=out["message"], proposed_action=out.get("action"))

@app.post("/ai/actions/{action_id}/confirm")
async def confirm(action_id: str, user: User = Depends(current_user)):
    try:
        return {"message": await scheduling.confirm(user, action_id)}
    except KeyError:
        raise HTTPException(404, "Action inconnue ou déjà traitée")
    except scheduling.ActionInProgress:
        raise HTTPException(409, "Cette action est déjà en cours de confirmation")
    except httpx.HTTPError:
        raise HTTPException(502, "Le Backend n'a pas confirmé : vérifiez le planning avant de réessayer")

@app.post("/ai/actions/{action_id}/cancel")
def cancel(action_id: str, user: User = Depends(current_user)):
    try:
        scheduling.take(user, action_id)
    except KeyError:
        raise HTTPException(404, "Action inconnue ou déjà traitée")
    except scheduling.ActionInProgress:
        raise HTTPException(409, "Cette action est déjà en cours de confirmation")
    return {"message": "Proposition annulée. Aucune modification."}
