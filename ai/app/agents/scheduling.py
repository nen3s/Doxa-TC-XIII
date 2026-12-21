"""Agent 3 : propose (dry_run), puis exécute seulement après confirmation."""
import time
import uuid
import logging
import httpx
from pydantic import BaseModel
from .. import llm
from ..backend import backend
from ..config import settings
from ..llm import LLMError
from ..prompt_registry import load_prompt
from ..schemas import ProposedAction
from . import questions
from .action_store import ActionStore

_store = ActionStore(settings.hitl_state_path, settings.hitl_action_ttl_seconds)
PENDING: dict[str, dict] = _store.load()
logger = logging.getLogger(__name__)


def _purge_expired() -> None:
    now = time.time()
    expired = [key for key, entry in PENDING.items() if float(entry.get("expires_at") or 0) <= now]
    for key in expired:
        PENDING.pop(key, None)
    if expired:
        _store.save(PENDING)


class ActionInProgress(Exception):
    pass

class Choice(BaseModel):
    slot_ids: list[str]

def _has_period(intent) -> bool:
    return bool(intent.date_range or (intent.date_from and intent.date_to))

async def propose(user, intent) -> tuple[str, ProposedAction | None]:
    if intent.intent in ("RESCHEDULE", "UNAVAILABLE") and not _has_period(intent):
        return "Sur quelle période porte la demande ?", None
    if intent.intent == "PLAN" and not (intent.offer_id or intent.application_ids):
        return "Pour quelle offre faut-il planifier les entretiens ?", None
    params = intent.model_dump(exclude_none=True)
    if intent.intent == "UNAVAILABLE" and not params.get("evaluator_id"):
        params["evaluator_id"] = user.id
    proposal = await backend.propose(user, params)
    if proposal.get("clarification"):
        return proposal["clarification"], None
    slots = proposal.get("slots", [])
    if slots and intent.candidate_constraint:
        choice = await llm.structured(
            load_prompt("scheduling_slot_filter"),
            f"Contrainte : {intent.candidate_constraint}\nCréneaux : {slots}", Choice)
        slots = [s for s in slots if s["id"] in choice.slot_ids]
    if not slots:
        return "Aucun créneau compatible n'a été trouvé.", None
    payload = {"request": params, "slots": slots}
    commit = proposal.get("commit")
    if commit:
        selected_ids = {s["id"] for s in slots}
        kept = [p for p in commit.get("proposals", []) if p.get("application_id") in selected_ids]
        if kept:
            payload["commit"] = {**commit, "proposals": kept}
    if proposal.get("unavailability"):
        payload["unavailability"] = proposal["unavailability"]
    action = ProposedAction(
        action_id=f"act-{uuid.uuid4().hex[:8]}",
        type={"PLAN": "PLAN_INTERVIEWS", "RESCHEDULE": "RESCHEDULE_INTERVIEWS",
              "UNAVAILABLE": "REPORT_UNAVAILABILITY"}[intent.intent],
        summary=f"{len(slots)} créneau(x) proposé(s)",
        diff_rows=[{k: s.get(k) for k in ("label", "before", "after")} for s in slots],
        payload=payload)
    now = time.time()
    PENDING[action.action_id] = {
        "owner": user.id,
        "status": "pending",
        "created_at": now,
        "expires_at": now + _store.ttl_seconds,
        "action": action,
    }
    _store.save(PENDING)
    return "Voici la proposition. Rien n'est modifié tant que vous n'avez pas confirmé.", action

def take(user, action_id: str) -> ProposedAction:
    """Retire l'action (anti double-clic) si elle appartient à l'utilisateur."""
    _purge_expired()
    entry = PENDING.get(action_id)
    if not entry or entry["owner"] != user.id:
        raise KeyError(action_id)
    if entry.get("status", "pending") != "pending":
        raise ActionInProgress(action_id)
    PENDING.pop(action_id, None)
    _store.save(PENDING)
    return entry["action"]

async def confirm(user, action_id: str) -> str:
    _purge_expired()
    entry = PENDING.get(action_id)
    if not entry or entry["owner"] != user.id:
        raise KeyError(action_id)
    if entry.get("status", "pending") != "pending":
        raise ActionInProgress(action_id)
    entry["status"] = "processing"
    _store.save(PENDING)
    committed = False
    try:
        result = await backend.commit(user, action_id, entry["action"].payload)
        committed = True
    finally:
        if not committed and PENDING.get(action_id) is entry:
            entry["status"] = "pending"
            _store.save(PENDING)
    PENDING.pop(action_id, None)
    _store.save(PENDING)
    action = entry["action"]
    msg = "Action exécutée."
    if action.type != "REPORT_UNAVAILABILITY":
        for interview_id in result.get("interview_ids", []):
            try:
                await questions.generate(user, interview_id)
                msg += f" Questions préparées ({interview_id})."
            except (httpx.HTTPError, LLMError, OSError, ValueError, KeyError):
                logger.exception("Impossible de générer les questions pour %s", interview_id)
                msg += f" Questions à régénérer ({interview_id})."
    return msg
