"""Convertit les noms cités par l'utilisateur en identifiants, par lectures Backend."""
import re
import unicodedata
import uuid

from .schemas import Intent

_STOPWORDS = {"de", "des", "du", "la", "le", "les", "et", "en", "un", "une", "offre", "poste", "pour"}


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return " ".join(re.findall(r"[a-z0-9+#]+", text))


def valid_uuid(value) -> str | None:
    try:
        return str(uuid.UUID(str(value)))
    except ValueError:
        return None


def match(name: str, items: list[dict], label) -> list[dict]:
    """Correspondance exacte d'abord, sinon tous les mots significatifs du nom."""
    wanted = norm(name)
    exact = [item for item in items if norm(label(item)) == wanted]
    if exact:
        return exact
    words = set(wanted.split()) - _STOPWORDS
    return [item for item in items if words and words <= set(norm(label(item)).split())]


def offer_title(offer: dict) -> str:
    return (offer.get("current_version") or {}).get("title") or "Offre sans titre"


def candidate_name(application: dict) -> str:
    return (application.get("candidate") or {}).get("full_name") or "Candidat"


def _choices(labels: list[str]) -> str:
    unique = list(dict.fromkeys(labels))
    return ", ".join(unique[:6]) + (", …" if len(unique) > 6 else "")


class Clarification(Exception):
    """Il manque une information : le message est la question à poser."""


async def _offer(api, user, name: str) -> dict:
    offers = (await api.get(user, "/offers", size=100))["items"]
    found = match(name, offers, offer_title)
    if not found:
        raise Clarification(
            f"Je ne trouve pas l'offre « {name} » parmi celles auxquelles vous avez accès. "
            "Quel est son intitulé exact ?"
        )
    if len(found) > 1:
        raise Clarification(
            f"Plusieurs offres correspondent à « {name} » : {_choices([offer_title(o) for o in found])}. "
            "Laquelle ?"
        )
    return found[0]


async def _application(api, user, name: str, offer_id: str | None) -> dict:
    # Le Backend cherche une sous-chaîne : on repart du mot le plus long, sans titre de civilité.
    longest = max(re.findall(r"\w+", name) or [name], key=len)
    found: list[dict] = []
    for query in dict.fromkeys((name.strip(), longest)):
        page = await api.get(user, "/applications", q=query, size=100)
        found = match(name, page["items"], candidate_name)
        if found:
            break
    if offer_id:
        found = [a for a in found if str(a["offer_id"]) == offer_id] or found
    if not found:
        raise Clarification(
            f"Je ne trouve pas de candidature au nom de « {name} » dans les dossiers "
            "auxquels vous avez accès. Pouvez-vous vérifier le nom ?"
        )
    if len({candidate_name(a) for a in found}) > 1:
        raise Clarification(
            f"Plusieurs candidats correspondent à « {name} » : "
            f"{_choices([candidate_name(a) for a in found])}. Lequel ?"
        )
    if len(found) > 1:
        titles = [offer_title(await api.get(user, f"/offers/{a['offer_id']}")) for a in found]
        raise Clarification(
            f"{candidate_name(found[0])} a plusieurs candidatures : {_choices(titles)}. "
            "Pour quelle offre ?"
        )
    return found[0]


async def evaluators(api, user) -> list[dict]:
    return await api.get(user, "/users", role="OPERATIONAL_EVALUATOR")


async def _evaluator(api, user, name: str) -> str:
    people = await evaluators(api, user)
    found = match(name, people, lambda p: p["full_name"])
    if len(found) == 1:
        return str(found[0]["id"])
    listing = _choices([p["full_name"] for p in (found or people)])
    problem = "Plusieurs évaluateurs correspondent à" if found else "Je ne trouve pas l'évaluateur"
    raise Clarification(f"{problem} « {name} ». Évaluateurs : {listing}. Lequel ?")


async def _interview(api, user, intent: Intent) -> str:
    interviews = [
        iv for iv in await api.get(user, "/interviews")
        if iv["status"] in ("PROPOSED", "CONFIRMED", "RESCHEDULE_REQUESTED")
    ]
    if intent.application_ids:
        interviews = [iv for iv in interviews if str(iv["application_id"]) in intent.application_ids]
        if not interviews:
            raise Clarification("Ce candidat n'a pas d'entretien à venir. Faut-il d'abord en planifier un ?")
    if not interviews:
        raise Clarification("Aucun entretien à venir ne vous est accessible.")
    # Un même candidat peut garder d'anciens entretiens : la liste est triée du plus récent au plus ancien.
    latest = list({str(iv["application_id"]): iv for iv in reversed(interviews)}.values())
    if len(latest) > 1:
        names = [
            candidate_name(await api.get(user, f"/applications/{iv['application_id']}"))
            for iv in latest[:6]
        ]
        raise Clarification(f"Pour quel candidat faut-il préparer les questions : {_choices(names)} ?")
    return str(latest[0]["id"])


async def resolve(api, user, intent: Intent, open_offer_id: str | None = None) -> Intent:
    """Complète l'intention avec des identifiants réels, ou lève Clarification."""
    kind = intent.intent
    for field in ("offer_id", "interview_id", "evaluator_id"):
        value = getattr(intent, field)
        if value and not valid_uuid(value):
            if field == "offer_id" and not intent.offer_name:
                intent.offer_name = value
            if field == "evaluator_id" and not intent.evaluator_name:
                intent.evaluator_name = value
            setattr(intent, field, None)
    intent.application_ids = [i for i in map(valid_uuid, intent.application_ids or []) if i]

    if kind == "UNAVAILABLE":
        intent.evaluator_id = user.id
        return intent

    if intent.offer_name and not intent.offer_id:
        intent.offer_id = str((await _offer(api, user, intent.offer_name))["id"])
    context_offer = intent.offer_id or valid_uuid(open_offer_id)
    if intent.candidate_names and not intent.application_ids:
        intent.application_ids = [
            str((await _application(api, user, name, context_offer))["id"])
            for name in intent.candidate_names
        ]
    if intent.evaluator_name and not intent.evaluator_id:
        intent.evaluator_id = await _evaluator(api, user, intent.evaluator_name)

    targeted = intent.application_ids or intent.interview_id or intent.evaluator_id
    if not intent.offer_id and not targeted:
        intent.offer_id = context_offer

    if kind == "PLAN" and not (intent.offer_id or intent.application_ids):
        offers = (await api.get(user, "/offers", status="OPEN", size=100))["items"]
        raise Clarification(
            "Pour quelle offre faut-il planifier les entretiens ? "
            f"Offres ouvertes : {_choices([offer_title(o) for o in offers]) or 'aucune'}."
        )
    if kind == "RESCHEDULE" and not (targeted or intent.offer_id):
        raise Clarification("Quels entretiens faut-il déplacer ? Indiquez un candidat, un évaluateur ou une offre.")
    if kind == "QUESTIONS" and not intent.interview_id:
        intent.interview_id = await _interview(api, user, intent)
    return intent


async def chosen_evaluators(api, user, names: list[str]) -> list[str]:
    return [await _evaluator(api, user, name) for name in names]
