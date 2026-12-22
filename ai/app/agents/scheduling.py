"""Agent 3 : propose (dry_run), puis exécute seulement après confirmation."""
import asyncio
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


async def _choose(constraint: str, slots: list[dict]) -> set[str]:
    """Le LLM choisit parmi des créneaux réels ; tout identifiant inconnu est ignoré."""
    choice = await llm.structured(
        load_prompt("scheduling_slot_filter"),
        f"Contrainte : {constraint}\nCréneaux : {slots}", Choice)
    return set(choice.slot_ids) & {s["id"] for s in slots}


def _missing_period(intent) -> str | None:
    if intent.date_range or (intent.date_from and intent.date_to) or intent.candidate_constraint:
        return None
    if intent.intent == "UNAVAILABLE":
        return "Sur quelle période êtes-vous indisponible ?"
    # Après un désistement, on cherche les prochains créneaux libres ; sinon la période visée est nécessaire.
    if intent.intent == "RESCHEDULE" and not intent.evaluator_id:
        return "Vers quelle période faut-il reprogrammer ?"
    return None


SUMMARIES = {
    "PLAN": "{n} entretien(s) à planifier",
    "RESCHEDULE": "{n} entretien(s) à reprogrammer",
    "UNAVAILABLE": "Indisponibilité à enregistrer",
}


async def propose(user, intent) -> tuple[str, ProposedAction | None]:
    question = _missing_period(intent)
    if question:
        return question, None
    params = intent.model_dump(exclude_none=True)
    proposal = await backend.propose(user, params, _choose)
    if proposal.get("clarification"):
        return proposal["clarification"], None
    rows = proposal.get("slots", [])
    if not rows:
        return "Aucun créneau compatible n'a été trouvé.", None
    action = ProposedAction(
        action_id=f"act-{uuid.uuid4().hex[:8]}",
        type={"PLAN": "PLAN_INTERVIEWS", "RESCHEDULE": "RESCHEDULE_INTERVIEWS",
              "UNAVAILABLE": "REPORT_UNAVAILABILITY"}[intent.intent],
        summary=SUMMARIES[intent.intent].format(n=len(rows)),
        diff_rows=[{k: r.get(k) for k in ("label", "before", "after")} for r in rows],
        payload={k: proposal[k] for k in ("commit", "reschedules", "unavailability") if proposal.get(k)})
    now = time.time()
    PENDING[action.action_id] = {
        "owner": user.id,
        "status": "pending",
        "created_at": now,
        # Le jeton du Backend expire avant la proposition : c'est lui qui fixe la limite.
        "expires_at": min(now + _store.ttl_seconds, proposal.get("expires_at") or float("inf")),
        "action": action,
    }
    _store.save(PENDING)
    message = "Voici la proposition. Rien n'est modifié tant que vous n'avez pas confirmé."
    notes = proposal.get("notes") or []
    if notes:
        message += "\nÀ noter :\n" + "\n".join(f"- {note}" for note in notes)
    return message, action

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
    if action.type == "REPORT_UNAVAILABILITY":
        cancelled = len(result.get("cancelled_interview_ids", []))
        return f"Indisponibilité enregistrée. {cancelled} entretien(s) annulé(s)."
    interview_ids = result.get("interview_ids", [])
    outcomes = await asyncio.gather(*(_prepare_questions(user, i) for i in interview_ids))
    msg = f"{len(interview_ids)} entretien(s) enregistré(s). Les candidats sont prévenus par email."
    if any(outcomes):
        msg += f" Questions préparées pour {sum(outcomes)} entretien(s)."
    if not all(outcomes):
        msg += f" Questions à régénérer pour {len(outcomes) - sum(outcomes)} entretien(s)."
    if result.get("failed"):
        msg += f" Non enregistré : {', '.join(result['failed'])}. Vérifiez le planning puis refaites la demande."
    return msg


async def _prepare_questions(user, interview_id: str) -> bool:
    try:
        await questions.generate(user, interview_id)
        return True
    except (httpx.HTTPError, LLMError, OSError, ValueError, KeyError):
        logger.exception("Impossible de générer les questions pour %s", interview_id)
        return False
