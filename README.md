
<div align="center">

# Doxa — Plateforme de recrutement intelligente

**Du besoin du manager à la décision finale : un seul dossier, traçable, assisté par l'IA.**

[![CI](https://github.com/nen3s/doxa-tc-xiii/actions/workflows/ci.yml/badge.svg)](https://github.com/nen3s/doxa-tc-xiii/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16-pgvector-4169E1?logo=postgresql&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-HITL-1C3C3C)

Projet réalisé pour le Training Camp XIII

[Démarrage](#démarrage-rapide) · [Architecture](#architecture) · [Parcours](#le-parcours-en-9-étapes) · [Tests](#tests) · [Documentation](#documentation-de-référence)

</div>

---

## En bref

Doxa digitalise un recrutement aujourd'hui dispersé entre emails et tableurs. Trois principes guident la plateforme :

| Principe | Concrètement |
|---|---|
| **Le Backend est la source de vérité** | Règles métier, droits, scores et écritures sont gérés côté serveur. |
| **L'IA propose, l'humain dispose** | Aucune écriture déclenchée par l'IA sans confirmation explicite (HITL). |
| **Le score est déterministe** | Calculé par le Backend depuis la grille figée ; le LLM ne le touche jamais. |

## Fonctionnalités

- **Offres et grilles versionnées**, avec critères pondérés figés par la DRH
- **Présélection motivée** des candidatures et journal d'audit
- **Planification d'entretiens** et choix de créneau par le candidat via lien magique, sans compte
- **Évaluation** sur grille figée, score officiel et détection des divergences
- **Assistant IA** : recherche dans les CV avec citations, planification, questions d'entretien, brouillons, synthèse des désaccords
- **RGPD / rétention** : conservation d'un an maximum, puis purge
- **Calendly** en option, avec repli sur les disponibilités Doxa

## Architecture

```mermaid
flowchart LR
    U([Navigateur]) --> F["Frontend<br/>React + Vite · :5173"]
    F --> B["Backend<br/>FastAPI · :8000"]
    F --> A["Service IA<br/>LangGraph · :8001"]
    A -- "JWT de l'utilisateur" --> B
    A --> L["Gateway LLM<br/>compatible OpenAI"]
    B --> D[("PostgreSQL 16<br/>pgvector")]
    B --> M["Mailpit<br/>:8025"]
```

Le service IA n'a ni base de données ni clé d'administration : il appelle le Backend avec le JWT de l'utilisateur et ne voit que ce que celui-ci peut déjà voir.

## Le parcours en 9 étapes

| # | Étape | Acteur |
|---|---|---|
| 1 | Expression du besoin | Manager |
| 2 | Approbation, précisions ou refus | DRH |
| 3 | Rédaction de l'offre versionnée | Recruteur |
| 4 | Stratégie de sourcing | Recruteur → DRH |
| 5 | Réception des CV | Recruteur |
| 6 | Présélection motivée | Recruteur (avis du Manager) |
| 7 | Planification des entretiens | Évaluateur interne |
| 8 | Évaluation et synthèse | Évaluateurs, Manager, DRH |
| 9 | Décision finale | DRH + Manager |

### Les six espaces

| Espace | Route |
|---|---|
| Manager | `/manager` |
| DRH | `/drh` |
| Recruteur | `/recruiter` |
| Évaluateur interne | `/coordinator` |
| Évaluateur opérationnel | `/evaluator` |
| Candidat (sans compte) | `/c/:token` |

## Démarrage rapide

**Prérequis :** Docker avec Docker Compose.

```bash
git clone https://github.com/nen3s/doxa-tc-xiii.git
cd doxa-tc-xiii
cp .env.example .env
docker compose up -d --build
```

Avant tout déploiement partagé, renseigner dans `.env` :

| Variable | Rôle |
|---|---|
| `JWT_SECRET` | Signature des sessions, identique Backend et IA (`openssl rand -hex 32`) |
| `MAGIC_LINK_SECRET` | Signature des liens candidats, différent du précédent |
| `LLM_API_KEY`, `LLM_MODEL` | Nécessaires à l'assistant IA |
| `AWS_*`, `DOCUMENTS_BUCKET` | Stockage S3 privé pour l'upload de documents candidats (sinon `503`) |

### Données de démonstration

```bash
docker compose exec -u root backend python -m app.scripts.seed
docker compose cp backend:/app/seed_output.json backend/seed_output.json
```

`seed_output.json` (ignoré par Git) contient les comptes, le mot de passe de démo, les JWT et les liens candidats. Les vecteurs du seed sont factices : pour la recherche dans les CV, réindexer avec [`seed/reindex_backend.py`](seed/README.md).

### Services locaux

| Service | Adresse |
|---|---|
| Application | http://localhost:5173 |
| API (Swagger) | http://localhost:8000/docs |
| Santé du service IA | http://localhost:8001/ai/health |
| Emails (Mailpit) | http://localhost:8025 |
| PostgreSQL | `localhost:5432` |

Pour développer service par service : `docker compose up -d postgres mailpit`, puis suivre le README de [`backend/`](backend/README.md), [`ai/`](ai/README.md) ou [`frontend/`](frontend/README.md).

## Structure du monorepo

```text
doxa-tc-xiii/
├── backend/             # API FastAPI, migrations, RBAC, audit, emails
├── ai/                  # Service LangGraph : agents, RAG, HITL, prompts
├── frontend/            # React / TypeScript / Vite
├── seed/                # Ingestion et indexation du dataset
├── tests/               # Tests unitaires IA (racine)
├── docs/                # Guides, PRD et analyse
├── docker-compose.yml   # Stack complète
└── .env.example         # Variables partagées
```

## Tests

```powershell
# IA (mock, sans réseau ; nécessite ai\.venv)
.\ai\run-tests.ps1

# IA : E2E contre la stack Docker (démarrée, avec données de démo)
$env:DOXA_E2E_PASSWORD = "<mot_de_passe_des_comptes_de_demo>"
.\ai\run-tests.ps1 -RealBackend

# Backend (Windows : event loop Selector)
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

La [CI](.github/workflows/ci.yml) exécute les tests Backend, IA (mode mock) et Frontend. Les E2E réels n'y sont pas lancés.

## Règles métier figées

> [!IMPORTANT]
> À ne pas casser.

- **Grille d'évaluation** : le Manager propose les critères, la DRH valide et fige par version (`PROPOSED → FROZEN`).
- **Planification et reprogrammation** : **exclusivement l'Évaluateur interne** (`CDC p. 4–6, 11` ; la mention « recruteur » en `CDC p. 8` est un erratum des auteurs). L'évaluateur opérationnel signale son indisponibilité ; le Recruteur est notifié et suit l'état en lecture seule.
- **Clôture de l'offre** : réservée au Recruteur (`OPEN → CLOSED`), avec révocation immédiate de l'accès des évaluateurs opérationnels aux CV.
- **Rétention** : candidatures évaluées conservées **1 an maximum**.
- **Candidat** : emails transactionnels et page `/c/:token`, sans compte, 3 à 5 créneaux anonymisés, aucun LLM exposé.
- **Sécurité IA** : JWT propagé (zéro clé admin, zéro SQL direct), HITL avant toute écriture, scores calculés par le Backend.

## État du projet et limites

Le Backend et le service IA implémentent le parcours complet et sont couverts par des tests automatisés. Le branchement du Frontend sur l'API réelle reste **partiel** :

- certains écrans utilisent encore des données locales ou des identifiants fixes ;
- certains contrats (réponse candidat, création d'entretien, indisponibilité, soumission de grille) divergent du Backend ;
- le mode démo (`VITE_USE_MOCKS=true`) ne vérifie aucune règle métier ;
- les embeddings `local-hash` ont une sémantique limitée ;
- la purge de rétention se déclenche manuellement, et les sessions IA sont en mémoire.

Détails : [guide global](docs/GUIDE_GLOBAL.md#8-état-réel-et-limites-connues) et [limites du Frontend](docs/GUIDE_FRONTEND.md#9-limites-et-travaux-dalignement-prioritaires).

## Documentation de référence

| Guide (tel qu'implémenté) | Contenu |
|---|---|
| [GUIDE_GLOBAL](docs/GUIDE_GLOBAL.md) | Vue d'ensemble, acteurs, sécurité, limites |
| [GUIDE_BACKEND](docs/GUIDE_BACKEND.md) | Modèle de données, API, RBAC, scoring |
| [GUIDE_IA](docs/GUIDE_IA.md) | Agents, HITL, RAG, prompts |
| [GUIDE_FRONTEND](docs/GUIDE_FRONTEND.md) | Routes, espaces, couches API, mocks |

| Spécification d'origine |
|---|
| [Analyse du CDC et de l'Annexe](docs/analyse_projet_doxa_tc13.md) |
| [PRD UI/UX](docs/PRD_UI_UX.md) |
| [PRD Backend](docs/PRD_BACKEND.md) |
| [PRD Frontend](docs/PRD_FRONTEND.md) |
| [PRD Agentic AI](docs/PRD_AGENTIC_AI.md) |

## Contribuer

- `main` reste toujours fonctionnelle et démontrable : les changements passent par PR.
- Branches : `feat/backend-*`, `feat/frontend-*`, `feat/ai-*`, `docs/ux-*`.
- **Ne jamais commiter** `.env`, clés API ni CV bruts (`seed/raw/`).
