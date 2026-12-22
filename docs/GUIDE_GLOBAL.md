# Doxa TC XIII — guide global

Ce document explique l'ensemble du projet tel qu'il est implémenté dans ce dépôt. Il sert de point d'entrée ; les détails techniques sont dans [GUIDE_BACKEND.md](GUIDE_BACKEND.md), [GUIDE_IA.md](GUIDE_IA.md) et [GUIDE_FRONTEND.md](GUIDE_FRONTEND.md). Les PRD et l'analyse initiale restent la référence fonctionnelle (voir le [README](../README.md#documentation-de-référence)).

## 1. Le problème et la promesse

Doxa recrute des profils techniques et veut digitaliser un processus aujourd'hui dispersé entre emails, tableurs et échanges informels. Le projet couvre **9 étapes**, de l'expression du besoin par un Manager jusqu'à la décision finale prise conjointement par la DRH et le Manager, en passant par le sourcing, la présélection de CV, les entretiens et leur évaluation.

La promesse n'est pas de laisser une IA recruter à la place des humains, mais de :

- **cadrer** le besoin et les critères d'évaluation de façon versionnée et vérifiable ;
- **centraliser** les CV, les entretiens, les évaluations et les décisions dans un dossier unique ;
- **assister** les acteurs avec un assistant IA qui recherche des preuves dans les CV et prépare des actions ;
- **garantir** que toute décision ou modification reste humaine, traçable et réversible tant qu'elle n'est pas confirmée.

Trois principes structurent l'implémentation :

1. **Le Backend est la source de vérité.** Il porte les règles métier, les droits, les scores et les écritures.
2. **L'IA propose, l'humain dispose.** Une action IA n'est jamais exécutée sans confirmation explicite (Human-In-The-Loop, HITL).
3. **Le score est déterministe.** Le classement officiel est calculé par le Backend à partir de la grille figée et des notes des évaluateurs ; le LLM ne calcule ni ne modifie aucun score.

## 2. Les acteurs et les 9 étapes

| # | Étape | Acteur principal | Ce que fait le système |
|---|---|---|---|
| 1 | Expression du besoin | Manager | Crée une demande (missions, compétences, lieux, effectif, critères proposés dont les poids totalisent 100). |
| 2 | Revue de la demande | DRH | Approuve, demande des précisions ou refuse avec motif. L'approbation crée l'offre et fige la grille v1.0. |
| 3 | Rédaction de l'offre | Recruteur | Complète l'offre ; chaque modification crée une version (`v1.0`, `v1.1`, ...). |
| 4 | Stratégie de sourcing | Recruteur puis DRH | Propose les canaux (interne, plateformes, réseau, cabinet), la DRH valide ou rejette. |
| 5 | Réception des CV | Recruteur | Les candidatures et documents sont rattachés à l'offre et indexés pour la recherche. |
| 6 | Présélection | Recruteur | Présélectionne ou rejette avec un motif obligatoire ; le Manager peut donner un avis. |
| 7 | Entretiens | Évaluateur interne | Planifie ou reprogramme exclusivement ; assigne des évaluateurs aux compétences ; le candidat choisit un créneau via un lien magique. |
| 8 | Évaluation et synthèse | Évaluateurs, Manager, DRH | Les évaluateurs notent la grille figée ; le Backend calcule le score officiel et détecte les divergences ; l'IA peut résumer les désaccords. |
| 9 | Décision finale | DRH + Manager | Votent (`APPROVE`, `REJECT`, `REQUEST_COMPLEMENT`) ; le Backend détermine l'issue finale et notifie le candidat. |

### Rôles

| Rôle | Accès principal | Points de vigilance |
|---|---|---|
| `MANAGER` | Ses demandes, ses offres (par département), avis et vote final | Ne peut pas planifier d'entretien ni noter un candidat. |
| `DRH` | Revue des demandes, stratégies, audit, synthèse, vote final, purge de rétention | Peut lire l'ensemble du périmètre recrutement. |
| `RECRUITER` | Ses offres, candidatures, présélection, clôture | Seul rôle à pouvoir clôturer une offre. |
| `INTERNAL_EVALUATOR` | Calendrier global, planification et reprogrammation, questions d'entretien | Seul rôle autorisé à planifier/reprogrammer via l'IA. |
| `OPERATIONAL_EVALUATOR` | Ses entretiens, notation, indisponibilités | Perd l'accès aux CV dès que l'offre est clôturée. |
| `CANDIDATE` | Page `/c/:token`, sans compte | Ne voit ni les autres candidats ni les détails internes. |
| `ADMIN` | Existe côté Backend pour l'exploitation | Non exposé dans l'interface. |

## 3. Architecture

```text
Navigateur
  │  React + TypeScript + Vite
  │  JWT en sessionStorage, sauf /c/:token
  ▼
Frontend (Nginx, :5173)
  ├──────────────► Backend FastAPI (:8000) ──────► PostgreSQL 16 + pgvector
  │                  règles, RBAC, scores, audit          fichiers CV
  │                  SMTP ──► Mailpit (:8025)
  │
  └──────────────► Service IA FastAPI (:8001)
                     LangGraph, prompts, RAG, HITL
                     │  propage le JWT utilisateur
                     ├──────────────► Backend /api/v1/ai-tools/*
                     └──────────────► Gateway LLM compatible OpenAI
```

- **Backend** : unique propriétaire des données et des décisions. Il expose 52 opérations sous `/api/v1` (46 métier + 6 Calendly, hors `/health`), applique les contrôles de rôle et de ressource, écrit l'audit et envoie les emails.
- **Service IA** : sans base de données et sans clé d'administration. Il reçoit le JWT de l'utilisateur, appelle le Backend avec ce même JWT et ne peut donc lire que ce que l'utilisateur peut déjà lire.
- **Frontend** : cinq espaces internes protégés par JWT et une page candidat mobile-first. Il consomme l'API Backend et, pour l'assistant, l'API IA.
- **Infrastructure locale** : Docker Compose démarre PostgreSQL/pgvector, Mailpit, Backend, IA et Frontend. La CI GitHub Actions rejoue les tests des trois composants.

## 4. Parcours d'une candidature

1. Le Manager soumet une demande. La DRH l'approuve : une offre `DRAFT` est créée avec sa version `v1.0`, sa grille figée et un recruteur assigné.
2. Le Recruteur complète l'offre, propose une stratégie. Une fois la stratégie validée, l'offre passe `OPEN`.
3. Les candidatures arrivent avec leurs documents. Le Backend extrait le texte, le découpe par sections et stocke les morceaux pour la recherche.
4. Le Recruteur présélectionne ou rejette chaque candidature avec un motif. Un rejet est toujours motivé et audité.
5. L'Évaluateur interne planifie les entretiens (manuellement ou via l'assistant IA avec confirmation), choisit les évaluateurs et envoie un lien au candidat. Celui-ci choisit un créneau ; le Backend revérifie les conflits de manière atomique.
6. Les évaluateurs notent chaque critère de la grille. Le Backend calcule pour chaque évaluation une note ramenée sur 20, puis le score officiel de la candidature (moyenne des évaluations) et un indicateur de divergence.
7. La candidature est transmise à la DRH. DRH et Manager votent ; le Backend calcule l'issue finale (`SELECTED`, `NOT_SELECTED`, `COMPLEMENT`) et envoie un email au candidat avec son lien.
8. À échéance de rétention, la purge anonymise les données et supprime les contenus des documents et des chunks. Les accès ultérieurs renvoient `410 RESOURCE_PURGED`.

En parallèle, à tout moment dans les espaces internes, l'assistant IA peut rechercher des preuves dans les CV autorisés, préparer une planification, générer des questions d'entretien ou structurer un brouillon de besoin/offre.

## 5. La place de l'IA

Le service IA regroupe plusieurs usages :

- **Planification / reprogrammation / indisponibilité** : l'IA comprend l'intention, interroge le Backend pour obtenir des propositions de créneaux, affiche un récapitulatif et attend la confirmation. Le Backend délivre aussi un jeton de confirmation à courte durée qui protège le commit.
- **Questions d'entretien** : génération de 5 à 7 questions à partir du CV anonymisé, des compétences assignées et de la grille.
- **RAG sur les CV** : recherche vectorielle dans le périmètre autorisé par le JWT, avec citations et niveau de preuve (`STRONG`, `MEDIUM`, `WEAK`).
- **Brouillons de besoin et d'offre** : structuration d'un texte libre en champs métier ; les pondérations sont normalisées par du code pour totaliser exactement 100.
- **Synthèse de divergences** : aide à la lecture des désaccords, sans jamais modifier le score officiel.
- **Grill me** : mode d'entraînement où l'IA challenge une idée question par question.

Le fonctionnement détaillé, les garde-fous et les limites sont décrits dans [GUIDE_IA.md](GUIDE_IA.md).

## 6. Sécurité, confidentialité et traçabilité

- **Authentification** : JWT HS256 signé par le Backend et vérifié par le service IA avec le même secret ; mots de passe hachés en bcrypt.
- **Autorisations** : contrôle par rôle au niveau des routes, puis contrôle par ressource (offre du recruteur, département du manager, affectation de l'évaluateur).
- **Lien candidat** : jeton HMAC révocable par expiration, sans compte ; l'identifiant du candidat et de la candidature est signé et vérifié à chaque appel.
- **Clôture d'offre** : la clôture par le Recruteur révoque immédiatement l'accès des évaluateurs opérationnels aux CV et à l'offre (`OFFER_CLOSED_ACCESS_REVOKED`).
- **HITL** : les propositions IA sont stockées avec un propriétaire, un statut et une expiration ; elles ne s'exécutent qu'après confirmation du même utilisateur.
- **Audit** : les actions sensibles (revue de demande, versions, stratégie, présélection, évaluation, décision, purge) sont journalisées avec acteur, rôle, entité, motif et version d'offre le cas échéant.
- **Rétention** : les candidatures évaluées portent une échéance d'un an ; la purge est déclenchée par un endpoint DRH/ADMIN et laisse une trace d'audit.
- **Secrets** : les clés LLM, JWT et SMTP vivent dans des variables d'environnement non commitées ; les jetons OAuth Calendly sont chiffrés (Fernet).

## 7. Lancer et vérifier le projet

```powershell
# Infrastructure complète
docker compose up -d --build

# Tests IA unitaires (mock, suites racine + ai + legacy)
.\ai\run-tests.ps1

# Tests IA réels (stack Docker démarrée + données de démonstration)
$env:DOXA_E2E_PASSWORD = "<mot_de_passe_des_comptes_de_demo>"
.\ai\run-tests.ps1 -RealBackend

# Tests backend (Windows)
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

Points de contrôle après démarrage :

- Backend : `http://localhost:8000/health` et `http://localhost:8000/docs`.
- IA : `http://localhost:8001/ai/health` (le champ `ready` indique si LLM et embeddings sont configurés).
- Frontend : `http://localhost:5173`.
- Emails : `http://localhost:8025`.

## 8. État réel et limites connues

Le Backend et le service IA sont couverts par des tests automatisés et implémentent le parcours complet. Le Frontend couvre les mêmes parcours en mode démonstration, mais son branchement sur l'API réelle reste partiel. À connaître avant une exploitation ou une démonstration connectée :

- **Frontend partiellement branché.** Les pages Manager (demandes), DRH (revue, audit), Recruteur (offres, candidatures), Évaluateur interne (liste des entretiens) et Candidat appellent réellement l'API. Plusieurs écrans conservent cependant des données locales ou des identifiants fixes : stratégies DRH, classement `off-1`, finalistes Manager, matrice d'évaluateurs, critères figés et `app-1` côté évaluateur opérationnel. Surtout, certains contrats réels divergent encore du Backend : forme de la réponse candidat, création/reprogrammation d'entretien, indisponibilité de l'évaluateur opérationnel et soumission de sa grille. Le détail et la liste des alignements sont dans [GUIDE_FRONTEND.md](GUIDE_FRONTEND.md#9-limites-et-travaux-dalignement-prioritaires).
- **Assistant IA.** Le drawer appelle `/ai/chat`. Les routes IA-A (RAG cité, brouillons, synthèse de divergences) existent et sont testées côté IA, mais ne sont pas encore routées depuis le chat ni consommées par le Frontend. Voir [GUIDE_IA.md](GUIDE_IA.md#12-tests-et-limites).
- **Mode démo.** `VITE_USE_MOCKS=true` ou un jeton `mock:<ROLE>` bascule le client vers des réponses locales pour permettre une démonstration sans Backend. Ce mode ne vérifie aucune règle métier.
- **Persistance HITL locale.** Les actions IA en attente sont stockées dans un fichier JSON (`ai/.cache/hitl_actions.json` par défaut). Cela survit à un redémarrage du service, mais reste adapté à une instance unique, pas à un cluster sans stockage partagé.
- **Sessions IA en mémoire.** L'historique court de conversation est conservé dans le processus ; il est perdu au redémarrage.
- **Embeddings locaux.** La configuration actuelle utilise `local-hash`, un embedding lexical déterministe de 1536 dimensions. Il fonctionne sans service externe mais a une sémantique limitée par rapport à un vrai modèle vectoriel.
- **Calendly optionnel.** L'intégration est présente (OAuth, tokens chiffrés, webhooks, disponibilités) et se replie sur les disponibilités Doxa si Calendly est absent ou indisponible. Elle nécessite une application Calendly configurée pour être utilisée en conditions réelles.
- **Exploitation.** La purge de rétention est un endpoint à déclencher, pas un cron intégré ; il n'y a pas encore d'observabilité centralisée (métriques/traces).
- **Stockage objet optionnel en local.** Les uploads de documents candidats passent par un stockage S3-compatible privé (`AWS_*`, `DOCUMENTS_BUCKET`) ; sans credentials configurés, l'upload répond `503 STORAGE_UNAVAILABLE`. Les imports de CV par script et le seed utilisent le volume local `STORAGE_DIR` (`/data/documents` en Docker).
- **Ancien secret dans l'historique Git.** Une clé ancienne subsiste dans l'historique ; sa rotation externe reste nécessaire et ne se règle pas par un simple commit.

## 9. Carte de la documentation

| Document | Ce qu'il explique |
|---|---|
| [GUIDE_GLOBAL.md](GUIDE_GLOBAL.md) | Vue d'ensemble, acteurs, architecture, parcours, sécurité, limites. |
| [GUIDE_BACKEND.md](GUIDE_BACKEND.md) | Modèle de données, règles métier, API, RBAC, scoring, Calendly, rétention, tests. |
| [GUIDE_IA.md](GUIDE_IA.md) | Orchestration LangGraph, agents, HITL, RAG, preuves, prompts, configuration. |
| [GUIDE_FRONTEND.md](GUIDE_FRONTEND.md) | Routes, authentification, couches API, espaces, assistant IA, mocks et limites. |
| [PRD_BACKEND.md](PRD_BACKEND.md), [PRD_AGENTIC_AI.md](PRD_AGENTIC_AI.md), [PRD_FRONTEND.md](PRD_FRONTEND.md), [PRD_UI_UX.md](PRD_UI_UX.md) | Contrats et spécifications d'origine. |
| [analyse_projet_doxa_tc13.md](analyse_projet_doxa_tc13.md) | Analyse du cahier des charges et planning initial. |
