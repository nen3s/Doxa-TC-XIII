from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config

bearer = HTTPBearer(auto_error=False)

INTERNAL = {
    "MANAGER",
    "DRH",
    "RECRUITER",
    "INTERNAL_EVALUATOR",
    "OPERATIONAL_EVALUATOR",
}
ROLE_ALIASES = {
    "INTERNAL_EVAL": "INTERNAL_EVALUATOR",
    "OP_EVAL": "OPERATIONAL_EVALUATOR",
}
PERMISSIONS = {
    "PLAN": {"INTERNAL_EVALUATOR"},
    "RESCHEDULE": {"INTERNAL_EVALUATOR"},
    "UNAVAILABLE": {"OPERATIONAL_EVALUATOR"},
    "QUESTIONS": {"INTERNAL_EVALUATOR", "OPERATIONAL_EVALUATOR"},
    "SEARCH_CV": {"RECRUITER", "INTERNAL_EVALUATOR", "OPERATIONAL_EVALUATOR", "DRH"},
    "DRAFT": {"MANAGER", "RECRUITER"},
    "DIVERGENCE": {"DRH", "RECRUITER"},
}
ACTION_LABELS = {
    "PLAN": "planifier des entretiens",
    "RESCHEDULE": "reprogrammer des entretiens",
    "UNAVAILABLE": "signaler votre indisponibilité",
    "QUESTIONS": "préparer des questions d'entretien",
    "SEARCH_CV": "rechercher une expérience dans les CV autorisés",
    "DRAFT": "rédiger un brouillon de besoin ou d'offre",
    "DIVERGENCE": "résumer les avis divergents sur un candidat",
}
ROLE_LABELS = {
    "MANAGER": "le manager",
    "DRH": "la DRH",
    "RECRUITER": "le recruteur",
    "INTERNAL_EVALUATOR": "l'évaluateur interne",
    "OPERATIONAL_EVALUATOR": "l'évaluateur opérationnel",
}


def canonical_role(role: str | None) -> str | None:
    if role is None:
        return None
    return ROLE_ALIASES.get(role, role)


@dataclass
class User:
    id: str
    role: str
    token: str


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User:
    token = creds.credentials if creds else ""
    if not token:
        raise HTTPException(401, "JWT manquant")
    try:
        if config.JWT_SECRET:
            claims = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])
        elif config.MOCK:  # démo locale seulement : signature non vérifiée
            claims = jwt.decode(token, options={"verify_signature": False})
        else:
            raise HTTPException(500, "JWT_SECRET non configuré")
    except jwt.PyJWTError:
        raise HTTPException(401, "JWT invalide")
    raw_role = claims.get("role")
    role = canonical_role(raw_role) if isinstance(raw_role, str) else None
    if role not in INTERNAL or not claims.get("sub"):
        raise HTTPException(403, "Accès refusé")
    return User(str(claims["sub"]), role, token)


def allowed(intent: str, role: str) -> bool:
    return role in PERMISSIONS.get(intent, set())


def capabilities(role: str) -> str:
    return ", ".join(label for intent, label in ACTION_LABELS.items() if allowed(intent, role))


def denied_message(intent: str, role: str) -> str:
    owners = " ou ".join(ROLE_LABELS[r] for r in ROLE_LABELS if r in PERMISSIONS[intent])
    return (
        f"Votre rôle ne permet pas de {ACTION_LABELS[intent]} : c'est réservé à {owners}. "
        f"Je peux vous aider à {capabilities(role)}."
    )
