"""Génère un JWT de démo (mode mock), avec rôles officiels ou anciens alias."""
import sys, jwt
from app import config
from app.guard import canonical_role

role = canonical_role(sys.argv[1] if len(sys.argv) > 1 else "INTERNAL_EVALUATOR")
print(jwt.encode({"sub": "demo", "role": role}, config.JWT_SECRET or "cle-de-demo-locale-de-32-octets!!", algorithm="HS256"))
