"""Génère un JWT de démo (mode mock) : python make_token.py INTERNAL_EVAL"""
import sys, jwt
from app import config
role = sys.argv[1] if len(sys.argv) > 1 else "INTERNAL_EVAL"
print(jwt.encode({"sub": "demo", "role": role}, config.JWT_SECRET or "cle-de-demo-locale-de-32-octets!!", algorithm="HS256"))
