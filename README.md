# Doxa — Plateforme de recrutement intelligente (TC XIII · 30 h)

Monorepo de l'équipe (8 personnes · 4 binômes : **UI/UX**, **Backend**, **Frontend**, **Agentic AI**) pour digitaliser et automatiser le processus de recrutement de Doxa (Training Camp XIII).

## Documentation de référence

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
├── docs/                # Analyse globale + 4 PRD par binôme
├── backend/             # API FastAPI, migrations, RBAC, audit, emails, tools IA
├── frontend/            # App React/TS/Vite (5 espaces internes + /c/:token)
├── ai/                  # Microservice LangGraph (orchestrateur + 4 agents)
└── seed/                # Mapping & scripts d'import du dataset existant
```

## Démarrage rapide (H0)

```bash
cp .env.example .env
docker compose up -d
```

Services locaux :
- **PostgreSQL + `pgvector`** : `localhost:5432`
- **Mailpit (UI emails live)** : `http://localhost:8025` (SMTP `localhost:1025`)
- **Backend API (à lancer dans `backend/`)** : `http://localhost:8000/docs`
- **AI Service (à lancer dans `ai/`)** : `http://localhost:8001/ai/health`
- **Frontend (à lancer dans `frontend/`)** : `http://localhost:5173`

## Tests du service IA

Depuis la racine du dépôt, dans PowerShell :

```powershell
.\ai\run-tests.ps1
```

Le script exécute les suites IA dans leurs contextes isolés pour éviter les collisions entre les packages Python nommés `app`.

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
