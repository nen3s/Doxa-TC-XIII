"""Agent 3 : propose (dry_run), puis exécute seulement après confirmation."""
import uuid
import logging
import httpx
from pydantic import BaseModel
from .. import llm
from ..backend import backend
from ..llm import LLMError
from ..prompt_registry import load_prompt
from ..schemas import ProposedAction
from . import questions

PENDING: dict[str, dict] = {}  # en mémoire : 1 seul processus uvicorn
logger = logging.getLogger(__name__)


class ActionInProgress(Exception):
    pass

class Choice(BaseModel):
    slot_ids: list[str]

async def propose(user, intent) -> tuple[str, ProposedAction | None]:
    if intent.intent in ("RESCHEDULE", "UNAVAILABLE") and not (intent.evaluator_id and intent.date_range):
        return "Quel évaluateur est concerné, et sur quelle période ?", None
    if intent.intent == "PLAN" and not intent.offer_id:
        return "Pour quelle offre faut-il planifier les entretiens ?", None
    params = intent.model_dump(exclude_none=True)
    slots = (await backend.propose(user, params)).get("slots", [])
    if slots and intent.candidate_constraint:
        choice = await llm.structured(
            load_prompt("scheduling_slot_filter"),
            f"Contrainte : {intent.candidate_constraint}\nCréneaux : {slots}", Choice)
        slots = [s for s in slots if s["id"] in choice.slot_ids]
    if not slots:
        return "Aucun créneau compatible n'a été trouvé.", None
    action = ProposedAction(
        action_id=f"act-{uuid.uuid4().hex[:8]}",
        type={"PLAN": "PLAN_INTERVIEWS", "RESCHEDULE": "RESCHEDULE_INTERVIEWS",
              "UNAVAILABLE": "REPORT_UNAVAILABILITY"}[intent.intent],
        summary=f"{len(slots)} créneau(x) proposé(s)",
        diff_rows=[{k: s.get(k) for k in ("label", "before", "after")} for s in slots],
        payload={"request": params, "slots": slots})
    PENDING[action.action_id] = {"owner": user.id, "action": action}
    return "Voici la proposition. Rien n'est modifié tant que vous n'avez pas confirmé.", action

def take(user, action_id: str) -> ProposedAction:
    """Retire l'action (anti double-clic) si elle appartient à l'utilisateur."""
    entry = PENDING.get(action_id)
    if not entry or entry["owner"] != user.id:
        raise KeyError(action_id)
    if entry.get("status", "pending") != "pending":
        raise ActionInProgress(action_id)
    return PENDING.pop(action_id)["action"]

async def confirm(user, action_id: str) -> str:
    entry = PENDING.get(action_id)
    if not entry or entry["owner"] != user.id:
        raise KeyError(action_id)
    if entry.get("status", "pending") != "pending":
        raise ActionInProgress(action_id)
    entry["status"] = "processing"
    committed = False
    try:
        result = await backend.commit(user, action_id, entry["action"].payload)
        committed = True
    finally:
        if not committed and PENDING.get(action_id) is entry:
            entry["status"] = "pending"
    PENDING.pop(action_id, None)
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
