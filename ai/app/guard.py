from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import config

bearer = HTTPBearer(auto_error=False)

INTERNAL = {"MANAGER", "DRH", "RECRUITER", "INTERNAL_EVAL", "OP_EVAL"}
PERMISSIONS = {
    "PLAN": {"INTERNAL_EVAL"},
    "RESCHEDULE": {"INTERNAL_EVAL"},
    "UNAVAILABLE": {"INTERNAL_EVAL", "RECRUITER", "OP_EVAL"},
    "QUESTIONS": {"INTERNAL_EVAL", "OP_EVAL"},
}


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
    role = claims.get("role")
    if role not in INTERNAL or not claims.get("sub"):
        raise HTTPException(403, "Accès refusé")
    return User(str(claims["sub"]), role, token)


def allowed(intent: str, role: str) -> bool:
    return role in PERMISSIONS.get(intent, set())