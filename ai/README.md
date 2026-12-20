# Agentic AI (`AI-A` & `AI-B`)

Voir le contrat complet : [PRD_AGENTIC_AI.md](../docs/PRD_AGENTIC_AI.md).

## Démarrage prévu
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

Rappel sécurité : propager le JWT utilisateur vers le Backend, aucune clé admin, aucun SQL direct, HITL obligatoire avant toute écriture.
