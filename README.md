# Doxa — Plateforme de recrutement intelligente (TC XIII · 30 h)

Monorepo de l'équipe (8 personnes · 4 binômes : **UI/UX**, **Backend**, **Frontend**, **Agentic AI**) pour digitaliser et automatiser le processus de recrutement de Doxa (Training Camp XIII).

## Documentation de référence

### Guides explicatifs (état réel du dépôt)

| Document | Public | Contenu |
|---|---|---|
| [GUIDE_GLOBAL.md](docs/GUIDE_GLOBAL.md) | Tous | Vue d'ensemble : problème, acteurs, architecture, parcours, sécurité, limites, carte documentaire |
| [GUIDE_BACKEND.md](docs/GUIDE_BACKEND.md) | Backend, intégrateurs | Modèle de données, règles métier, API, RBAC, scoring déterministe, Calendly, rétention |
| [GUIDE_IA.md](docs/GUIDE_IA.md) | IA, Backend | Orchestrateur LangGraph, garde-fous, HITL persistant, RAG et preuves, prompts, configuration |
| [GUIDE_FRONTEND.md](docs/GUIDE_FRONTEND.md) | Frontend, QA | Routes, authentification, couche API, mode démo, espaces, assistant IA, contrats à aligner |

### PRD et analyse d'origine

| Document | Public | Contenu |
|---|---|---|
| [analyse_projet_doxa_tc13.md](docs/analyse_projet_doxa_tc13.md) | Tous | Analyse complète du CDC & Annexe, architecture globale, planning 30 h |
| [PRD_UI_UX.md](docs/PRD_UI_UX.md) | `UX-A`, `UX-B` | Design System Figma, 6 espaces, emails + magic link, états limites, HITL |
| [PRD_BACKEND.md](docs/PRD_BACKEND.md) | `BE-A`, `BE-B` | Modèle PostgreSQL/`pgvector`, RBAC, clôture recruteur, rétention 1 an, API v1 |
| [PRD_FRONTEND.md](docs/PRD_FRONTEND.md) | `FE-A`, `FE-B` | React/TS modulaire, 5 espaces JWT + `/c/:token`, widget IA HITL |
| [PRD_AGENTIC_AI.md](docs/PRD_AGENTIC_AI.md) | `AI-A`, `AI-B` | Orchestrateur LangGraph + 4 agents, RAG cité, HITL, 7 tests pièges |

## Structure du monorepo

```text
doxa-tc13/
├── docker-compose.yml   # PostgreSQL (pgvector) + Mailpit (SMTP + Web UI)
├── .env.example         # Variables d'environnement partagées
├── docs/                # Guides explicatifs + analyse globale + 4 PRD
├── backend/             # API FastAPI, migrations, RBAC, audit, emails, tools IA
├── frontend/            # App React/TS/Vite (5 espaces internes + /c/:token)
├── ai/                  # Microservice LangGraph (chat, RAG, HITL, planification)
└── seed/                # Mapping & scripts d'import/indexation du dataset existant
```

## Démarrage rapide (H0)

```bash
cp .env.example .env
docker compose up -d --build
```

Services locaux :
- **PostgreSQL + `pgvector`** : `localhost:5432`
- **Mailpit (UI emails live)** : `http://localhost:8025` (SMTP `localhost:1025`)
- **Backend API** : `http://localhost:8000/docs`
- **AI Service** : `http://localhost:8001/ai/health`
- **Frontend** : `http://localhost:5173`

Pour lancer uniquement l'infrastructure locale : `docker compose up -d postgres mailpit`,
puis démarrer chaque service dans son dossier (`backend/`, `ai/`, `frontend/`).

## Tests

Depuis la racine du dépôt, dans PowerShell :

```powershell
# IA : suites unitaires (mock, sans réseau ; nécessite ai\.venv)
.\ai\run-tests.ps1

# IA : suites unitaires + E2E contre les services Docker réels
# (stack démarrée, données de démo présentes, mot de passe des comptes de démo)
$env:DOXA_E2E_PASSWORD = "<mot_de_passe_des_comptes_de_demo>"
.\ai\run-tests.ps1 -RealBackend

# Backend : base de test pgvector + event loop Selector sous Windows
cd backend
$env:TEST_DATABASE_URL = "postgresql+psycopg://doxa:doxa_dev_password@localhost:5432/doxa_test"
.\.venv\Scripts\python.exe -c "import asyncio, pytest, sys; asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); sys.exit(pytest.main(['-q']))"

# Frontend
cd ..\frontend
npm ci
npm run lint
npm run build
npm test
```

La CI GitHub Actions (`.github/workflows/ci.yml`) exécute les suites unitaires
en mode mock sur Ubuntu avec PostgreSQL/pgvector et Node 22. Les tests E2E réels
(`ai/tests_e2e`) ne sont pas lancés en CI car ils nécessitent la stack et les
données de démonstration.

## Déploiement Docker

Le `docker-compose.yml` racine construit les trois services applicatifs :
- `backend/Dockerfile` : migrations Alembic puis Uvicorn (`:8000`)
- `ai/Dockerfile` : microservice FastAPI/LangGraph (`:8001`)
- `frontend/Dockerfile` : build Vite servi par Nginx avec fallback SPA (`:5173`)

Renseigner au minimum `JWT_SECRET` (identique Backend/AI), `MAGIC_LINK_SECRET`,
`LLM_API_KEY`, `LLM_MODEL` dans `.env` avant un déploiement partagé.
Pour activer l'upload de documents candidats via l'API, renseigner aussi
`AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
`AWS_REGION` et `DOCUMENTS_BUCKET` (bucket S3-compatible privé, par exemple
Neon Object Storage). Sans ces variables, le reste fonctionne mais l'upload
candidat répond `503 STORAGE_UNAVAILABLE`.

## Règles métier figées (à ne pas casser)

- **Grille d'évaluation** : le **Manager** propose les critères → la **DRH** valide et fige par version (`PROPOSED → FROZEN`).
- **Planification / reprogrammation** : **exclusivement l'Évaluateur interne** (`CDC p. 4–6, 11` ; la mention « recruteur » en `CDC p. 8` est un erratum des auteurs). L'évaluateur opérationnel signale son indisponibilité ; le Recruteur est notifié et suit l'état en lecture seule.
- **Clôture de l'offre** : réservée au **Recruteur** (`OPEN → CLOSED`) → révocation immédiate des accès `OPERATIONAL_EVALUATOR` aux CV de l'offre.
- **Rétention** : candidatures évaluées conservées **1 an max** (`retention_expires_at`).
- **Candidat** : **emails transactionnels (`Mailpit`) + mini-page `/c/:token`** (sans compte, 3–5 créneaux anonymisés, zéro LLM exposé).
- **Sécurité IA** : propagation JWT obligatoire (zéro clé admin, zéro SQL direct), **HITL obligatoire** avant toute écriture, **calcul des scores 100 % Backend déterministe**.

## Workflow Git (équipe de 8 — sprint 30 h)

- **`main`** : toujours fonctionnelle et démontrable (PR obligatoire ou merge validé aux jalons `H2`, `H12`, `H22`, `H27`).
- Branches recommandées :
  - `feat/backend-*` (`BE-A`, `BE-B`)
  - `feat/frontend-*` (`FE-A`, `FE-B`)
  - `feat/ai-*` (`AI-A`, `AI-B`)
  - `docs/ux-*` (`UX-A`, `UX-B`)
- **Code Freeze strict à `H27`**.
- **Ne jamais commiter `.env`, clés API ni CV bruts (`seed/raw/`).**
