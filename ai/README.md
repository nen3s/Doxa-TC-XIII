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

## Mode réel (Backend FastAPI)
Créer `ai/.env` (ignoré par Git, prioritaire sur la racine) avec les valeurs partagées :
```dotenv
MOCK_BACKEND=false
BACKEND_URL=http://localhost:8000
JWT_SECRET=<même secret HS256 que backend/.env>
LLM_API_KEY=<clé fournisseur LLM>
LLM_BASE_URL=https://ai-gateway.etic-club.com/v1
LLM_MODEL=ai-grid/Qwen/Qwen4-35B-A3B
EMBEDDING_MODEL=local-hash
EMBEDDING_DIM=1536
```
Le gateway actuel n'expose pas d'endpoint d'embeddings pour la clé Qwen. `EMBEDDING_MODEL=local-hash` active un embedding lexical déterministe local (1536 dimensions), sans appel externe ; pour repasser sur un fournisseur d'embeddings distant, renseigner un modèle autorisé par la Gateway.
Les routes planification/questions utilisent le contrat `/api/v1/ai-tools/scheduling/{propose,commit}`
(token de confirmation HITL), `/api/v1/interviews/...` et `/api/v1/evaluators/unavailability`.
RAG et ingestion utilisent `/api/v1/ai-tools/rag/search` et `/api/v1/ai-tools/chunks/upsert`.

Tests (mock, sans réseau) : `.\ai\run-tests.ps1` ou `pytest` depuis `ai/`.
