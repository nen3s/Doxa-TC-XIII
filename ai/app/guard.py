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
    "UNAVAILABLE": {"INTERNAL_EVALUATOR", "RECRUITER", "OPERATIONAL_EVALUATOR"},
    "QUESTIONS": {"INTERNAL_EVALUATOR", "OPERATIONAL_EVALUATOR"},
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