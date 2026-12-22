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

Tests unitaires (mock, sans réseau) : `.\ai\run-tests.ps1` depuis la racine ou `pytest -q tests` depuis `ai/`.

Tests E2E réels (stack Docker démarrée, LLM configuré et données de démonstration) :
```powershell
$env:DOXA_E2E_PASSWORD = "<mot_de_passe_des_comptes_de_demo>"
.\ai\run-tests.ps1 -RealBackend
```
La suite `tests_e2e/test_real_backend.py` vérifie `/ai/health`, la planification sans écriture (proposition puis annulation), les questions d'entretien et le RAG contre le Backend réel. Elle est ignorée sans `RUN_REAL_BACKEND_TESTS=1` et n'est pas exécutée en CI.

## HITL et persistance

Les propositions en attente de confirmation sont stockées dans
`ai/.cache/hitl_actions.json` par défaut (`HITL_STATE_PATH` pour changer de
chemin, `HITL_ACTION_TTL_SECONDS` pour le TTL, 3600 s par défaut). Le fichier
est ignoré par Git et survit à un redémarrage du service ; les actions
expirées ou déjà traitées sont écartées au rechargement. Le cache d'embeddings
SQLite reste dans `ai/.cache/embeddings.sqlite3` (`EMBEDDING_CACHE_PATH`).

## Docker

`ai/Dockerfile` construit l'image du microservice (port `8001`) ; le
`docker-compose.yml` racine lance PostgreSQL, Mailpit, Backend, AI et Frontend.
