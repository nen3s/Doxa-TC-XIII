# Backend (`BE-A` & `BE-B`)

Voir le contrat complet : [PRD_BACKEND.md](../docs/PRD_BACKEND.md).

## Démarrage prévu
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Documentation Swagger auto : `http://localhost:8000/docs`.
