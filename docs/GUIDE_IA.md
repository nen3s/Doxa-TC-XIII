# Guide du service IA

Le service IA est un microservice FastAPI distinct du Backend. Il comprend le langage naturel, orchestre des agents et prépare des actions, mais **ne possède aucune base de données et n'écrit jamais directement**. Toute lecture ou écriture passe par l'API Backend avec le JWT de l'utilisateur.

- Code actif : `ai/app`
- Implémentation/tests historiques : `ai/doxa-ai-b` (conservés pour la CI, non utilisés par le service Docker)
- Spécification : [docs/PRD_AGENTIC_AI.md](PRD_AGENTIC_AI.md)
- Démarrage et configuration : [ai/README.md](../ai/README.md)

## 1. Ce que fait — et ne fait pas — l'IA

| L'IA fait | L'IA ne fait pas |
|---|---|
| Comprendre une demande en français et choisir une intention | Décider d'un recrutement ou d'un classement |
| Proposer jusqu'à 5 créneaux à partir des disponibilités du Backend | Écrire un entretien sans confirmation humaine |
| Générer 5 à 7 questions d'entretien à partir du CV et de la grille | Modifier une note ou un score officiel |
| Rechercher des passages de CV et les citer avec un niveau de preuve | Lire un CV hors du périmètre autorisé par le JWT |
| Structurer un besoin ou une offre | Fixer lui-même les pondérations (elles sont normalisées par code) |
| Résumer des divergences déjà calculées par le Backend | Recalculer ou trancher une divergence |
| Challenger une idée en mode « Grill me » | Conserver un historique long ou inter-utilisateurs |

Trois garanties structurent le service :

1. **JWT propagé, zéro privilège.** Le service vérifie le JWT entrant avec `JWT_SECRET`, puis transmet le même jeton au Backend. Le Backend applique son propre RBAC.
2. **HITL systématique.** Les actions qui modifient des données sont d'abord des propositions stockées côté IA, puis confirmées par le même utilisateur. Le Backend ajoute un jeton de confirmation à courte durée et un anti-rejeu.
3. **Déterminisme là où il compte.** Scores, disponibilités, normalisation des poids, niveaux de preuve et secteur autorisé sont calculés par du code, pas par le LLM.

## 2. Configuration et lancement

`ai/app/config.py` lit d'abord `.env` à la racine puis `ai/.env` (ce dernier prioritaire en local). Les variables d'environnement du conteneur priment sur les fichiers.

| Variable | Rôle | Défaut |
|---|---|---|
| `BACKEND_URL` | URL du Backend | `http://localhost:8000` |
| `JWT_SECRET` | Vérification du JWT, **identique au Backend** | vide |
| `JWT_ALGORITHM` | Algorithme JWT | `HS256` |
| `CORS_ORIGINS` | Origines autorisées | `["http://localhost:5173"]` |
| `AI_TIMEOUT_SECONDS` | Timeout des appels Backend/LLM | 20 |
| `MOCK_BACKEND` | Mode de test sans Backend HTTP | `false` |
| `LLM_API_KEY` | Clé de la gateway | vide |
| `LLM_BASE_URL` | Endpoint compatible OpenAI | gateway ETIC |
| `LLM_MODEL` | Modèle de chat | vide |
| `EMBEDDING_MODEL` | Modèle d'embedding ou `local-hash` | vide |
| `EMBEDDING_DIM` | Dimension des vecteurs | 1536 |
| `EMBEDDING_CACHE_PATH` | Cache SQLite des embeddings | `ai/.cache/embeddings.sqlite3` |
| `HITL_STATE_PATH` | Fichier des actions en attente | `ai/.cache/hitl_actions.json` |
| `HITL_ACTION_TTL_SECONDS` | Durée de vie d'une proposition | 3600 |

Le fichier `ai/.env.example` et le `docker-compose.yml` montrent une configuration réelle. La gateway actuelle n'exposant pas d'endpoint d'embeddings pour la clé du modèle de chat, le dépôt utilise `EMBEDDING_MODEL=local-hash`.

```powershell
cd ai
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\uvicorn app.main:app --reload --port 8001

# Tests (sans réseau)
.\run-tests.ps1
```

En Docker : service `ai` sur `:8001`, volume `ai_state:/data` pour le fichier HITL et le cache d'embeddings, dépendance au service `backend`.

## 3. Architecture interne

```text
POST /ai/chat
   │  JWT -> User(id, role, token)
   ▼
LangGraph (graph.py)
   ├─ mode « grill me » ? ───────────────► grill_me.respond(history)
   └─ sinon understand (LLM → Intent)
          ├─ OTHER ─────────────────────► message de repli
          ├─ rôle interdit ─────────────► message « rôle non autorisé »
          ├─ QUESTIONS ─────────────────► questions.generate(interview_id)
          └─ PLAN / RESCHEDULE / UNAVAILABLE
                                           └─ scheduling.propose(user, intent)
                                                 │  Backend au nom de l'utilisateur
                                                 │  (validations, créneaux)
                                                 ▼
                                        ProposedAction stockée (pending)
                                                 │
                 POST /ai/actions/{id}/confirm ──┴─► scheduling.confirm → Backend commit
                 POST /ai/actions/{id}/cancel  ────► retrait sans écriture
```

Autour de ce graphe :

- `routes_ai_a.py` expose les routes RAG, brouillons et divergences.
- `backend.py` et `backend_client.py` concentrent les appels HTTP au Backend (toujours avec le JWT utilisateur).
- `llm.py` gère les appels LLM, l'extraction JSON, les retries et les embeddings.
- `ingestion/` contient l'extraction/chunking et le cache d'embeddings.
- `prompt_registry.py` charge les prompts versionnés.
- `agents/action_store.py` persiste les propositions HITL.

## 4. API du service IA

| Méthode et route | Rôles | Rôle fonctionnel |
|---|---|---|
| `GET /ai/health` | Public | État du service, présence clé/modèle, modes Backend et RAG |
| `POST /ai/chat` | Utilisateur interne authentifié | Point d'entrée conversationnel : planification, reprogrammation, indisponibilité, questions, Grill me |
| `POST /ai/actions/{id}/confirm` | Propriétaire de l'action | Exécute l'action proposée via le Backend |
| `POST /ai/actions/{id}/cancel` | Propriétaire de l'action | Annule la proposition, sans écriture |
| `POST /ai/draft-request` | MANAGER | Structure un besoin en JSON (missions, compétences, critères) |
| `POST /ai/draft-offer` | RECRUITER | Rédige un brouillon de fiche d'offre structuré |
| `POST /ai/rag/search` | DRH, RECRUITER, OPERATIONAL_EVALUATOR | Recherche citée dans les CV autorisés |
| `POST /ai/divergence-summary/{application_id}` | DRH, RECRUITER | Synthèse consensus / divergences / points à vérifier |

Le endpoint `/ai/health` renvoie `ready: true` si une clé LLM et un modèle de chat sont configurés. `scheduling_backend_mode` distingue le mode HTTP réel du mode mock de test ; `rag_backend_mode` vaut `http`.

Les réponses conversationnelles suivent `AIResponse` : `session_id`, `message`, `citations[]`, `proposed_action` éventuelle, `divergence_summary` éventuelle.

## 5. Garde-fous d'accès

`guard.py` :

- exige un JWT, le décode avec `JWT_SECRET` (ou sans vérifier la signature uniquement si `MOCK_BACKEND` et aucun secret, pour les tests) ;
- refuse tout rôle hors des cinq rôles internes et tout JWT sans `sub` ;
- normalise les alias historiques `INTERNAL_EVAL` → `INTERNAL_EVALUATOR`, `OP_EVAL` → `OPERATIONAL_EVALUATOR` ;
- applique la matrice d'intentions :

| Intention | Rôles autorisés |
|---|---|
| `PLAN` | `INTERNAL_EVALUATOR` |
| `RESCHEDULE` | `INTERNAL_EVALUATOR` |
| `UNAVAILABLE` | `OPERATIONAL_EVALUATOR` |
| `QUESTIONS` | `INTERNAL_EVALUATOR`, `OPERATIONAL_EVALUATOR` |

La matrice IA est une première barrière ergonomique ; le Backend reste l'autorité finale et peut refuser un appel (`403`). Les routes IA-A ajoutent leurs propres contrôles de rôle (`require_roles`). Le rôle `CANDIDATE` n'a jamais accès au service IA.

## 6. Le chat et l'orchestrateur

### Entrée

`POST /ai/chat` reçoit `{session_id?, offer_id?, message}` (message de 1 à 4000 caractères). Un identifiant de session est généré si absent. Les sessions sont indexées par `(user.id, session_id)` : deux utilisateurs ne partagent jamais l'historique.

L'historique est volontairement court : les quatre derniers messages sont conservés. Lorsqu'une action est proposée, l'historique est vidé pour éviter de rejouer un contexte obsolète. Il est stocké en mémoire du processus et disparaît au redémarrage.

### Mode Grill me

Deux commandes textuelles activent/désactivent un mode persistant pour la session :

- activation : `/skill grill-me` ou `active le mode grill me` (avec texte éventuel après `:`) ;
- désactivation : `/skill off`, `stop grill me`, `désactive le mode grill me`.

En mode actif, le message n'est pas routé vers l'orchestrateur : `grill_me.respond` produit un `challenge` et une `question` (une question à la fois) à partir de l'historique. Le mode reste actif jusqu'à désactivation ou redémarrage.

### Orchestration LangGraph

- `understand` appelle le LLM en sortie structurée (`Intent`) avec les quatre derniers messages et la date/heure UTC. Le prompt actif est `orchestrator` (version `v2` dans `active.json`).
- `route` envoie `OTHER` vers un message de repli, les intentions non autorisées vers un refus, `QUESTIONS` vers l'agent de questions, le reste vers l'agent de planification.
- Une intention `RESCHEDULE` ou `UNAVAILABLE` sans période déclenche une question de clarification avant tout appel Backend. Pour `PLAN` sans offre ni candidature, l'IA demande également une précision.

## 7. Planification et HITL

### Proposition

`scheduling.propose` :

1. valide les préconditions (période pour reprogrammer/signaler, offre ou candidatures pour planifier) ;
2. appelle le Backend avec les paramètres de l'intention (`HttpBackend.propose`) ;
3. le Backend résout les candidatures et les compétences, choisit les évaluateurs, calcule les créneaux (Calendly ou Doxa) et renvoie un `confirmation_token` ;
4. si l'utilisateur a exprimé une contrainte de candidat (ex. « mardi après-midi »), un appel LLM structuré filtre les créneaux en choisissant des identifiants dans la liste fournie ;
5. si des créneaux restent, l'IA construit une `ProposedAction` (`PLAN_INTERVIEWS`, `RESCHEDULE_INTERVIEWS`, `REPORT_UNAVAILABILITY`) avec un résumé et des lignes avant/après, et la stocke avec le propriétaire, l'horodatage et l'expiration.

Le message retourné indique explicitement qu'aucune modification n'a eu lieu. L'interface affiche la carte de confirmation.

### Stockage

`ActionStore` persiste les propositions dans un JSON :

```json
{
  "version": 1,
  "entries": {
    "act-1a2b3c4d": {
      "owner": "<uuid>",
      "status": "pending",
      "created_at": 1700000000,
      "expires_at": 1700003600,
      "action": { "...": "ProposedAction sérialisée" }
    }
  }
}
```

- Écriture atomique via fichier temporaire puis `os.replace`, avec verrou intra-processus.
- Au chargement, les entrées expirées ou invalides sont ignorées et toute action restée `processing` est réinitialisée en `pending` (récupération après arrêt brutal).
- Toute action est rattachée à son propriétaire : un autre utilisateur obtient `404` s'il tente de la confirmer ou de l'annuler.
- Le TTL par défaut est d'une heure.

### Confirmation et annulation

- `take(user, action_id)` retire une action `pending` et la retourne au script appelant ; le serveur l'utilise pour annuler sans toucher au Backend.
- `confirm` passe l'action en `processing`, appelle le Backend `commit` avec le payload (incluant le jeton de confirmation), puis supprime l'entrée. En cas d'échec, l'état est restauré en `pending` pour permettre une nouvelle tentative.
- Un appel concurrent sur une action non `pending` renvoie `ActionInProgress` (`409`).
- Deux mécanismes anti-rejeu se superposent :
  - côté IA, l'action est consommée après succès ;
  - côté Backend, le jeton de confirmation est à usage unique et son `jti` est contrôlé dans l'audit.
- Après un commit de planification, l'IA tente de générer les questions d'entretien pour les nouveaux entretiens. Un échec de génération n'annule pas la planification : le message indique simplement que les questions restent à régénérer.

### Indisponibilité

Pour `UNAVAILABLE`, l'IA ne planifie pas d'entretien : elle prépare une plage d'indisponibilité pour l'évaluateur opérationnel (par défaut l'utilisateur courant), avec une période résolue depuis le texte (jours de la semaine, « demain », « aujourd'hui », sinon maintenant + 7 jours). La confirmation appelle l'endpoint Backend des indisponibilités.

## 8. Questions d'entretien

`agents/questions.generate(user, interview_id)` :

1. demande au Backend le contexte de l'entretien : compétences assignées, grille et texte du CV extrait ;
2. si le CV est vide, lève une erreur explicite (PDF scanné) ;
3. anonymise les emails et numéros de téléphone dans le texte avant de l'envoyer au LLM ;
4. limite le CV à 8000 caractères ;
5. demande au LLM une liste structurée de 5 à 7 questions (`competence`, `question`, `a_observer`) ;
6. tente de persister les questions sur l'évaluation via le Backend ; un refus `403` est ignoré, car seul l'évaluateur assigné peut écrire.

Un entretien sans identifiant donne lieu à une question de clarification dans le chat.

## 9. RAG sur les CV

Le RAG est exposé par `POST /ai/rag/search` (et non par `/ai/chat`). Il s'appuie sur le Backend pour la recherche vectorielle et la portée des données.

### Indexation hors ligne

`ai/app/ingestion/chunker.py` et `embeddings.py` préparent les chunks, utilisés par les scripts de `seed/` (par exemple `ingest_chunks.py`) ou par un outil d'ingestion :

- **Extraction** : PDF (PyMuPDF), DOCX (paragraphes et tableaux), TXT.
- **Découpage** : détection des sections par alias français/anglais (expérience, formation, projets, certifications, compétences, langues, centres d'intérêt, résumé), langue détectée, indices de durée, découpage en entrées pour les sections à dates, taille maximale de 900 caractères par défaut.
- **Sections sans valeur** : l'en-tête (nom, ville) est ignoré ; les sections trop courtes (< 20 caractères) aussi.
- **Embeddings** : `local-hash` est un embedding lexical déterministe (mots, bigrammes, n-grammes de caractères, hash signé sur 1536 dimensions). Pour un modèle distant, un cache SQLite évite de recalculer un texte déjà vu. La dimension est contrôlée.

Il n'y a pas d'indexation automatique déclenchée à l'upload d'un document : les chunks sont poussés par les scripts ou par `POST /ai-tools/chunks/upsert` côté Backend.

### Recherche et citations

`agents/rag_agent.answer_rag` :

1. reformule la question en requête de recherche via le LLM (`rag_query_rewrite`), avec repli sur la question brute ;
2. calcule l'embedding de la requête ;
3. appelle `POST /ai-tools/rag/search` avec le JWT utilisateur, `top_k=8` et l'offre éventuelle ;
4. le Backend limite la recherche aux offres `OPEN`, aux documents non purgés, et selon le rôle (ses offres, son département, ses candidatures affectées, ou accès large) ;
5. construit les citations triées par force de preuve et rédige un message qui distingue les preuves fortes des avertissements.

### Niveaux de preuve

`agents/evidence.py` applique des règles déterministes :

| Section | Force | Avertissement |
|---|---|---|
| `EXPERIENCE` | `STRONG` | aucun |
| `PROJECTS` | `MEDIUM` | « Preuve issue d'un projet, pas d'un poste professionnel » |
| `ACTIVITIES` | `MEDIUM` | « Preuve issue d'une activité associative... » |
| `EDUCATION_TRAINING` | `WEAK` | mention dans une formation |
| `CERTIFICATION` | `WEAK` | mention dans une certification |
| `SKILLS`, `LANGUAGES`, `INTERESTS`, `SUMMARY` | `WEAK` | mention isolée ou déclarative |
| section inconnue | `WEAK` | section non reconnue |

Une mention liée à une durée courte (jours/semaines, bootcamp) dans une section a priori forte est rétrogradée en `WEAK`, avec un avertissement explicite. C'est ce mécanisme qui permet de distinguer une vraie expérience Power BI d'une formation de deux jours. Les citations contiennent `document_id`, `application_id` éventuel, `filename`, `section`, `page`, un extrait d'environ 300 caractères centré sur le terme recherché et le `warning`.

## 10. Brouillons, divergences et prompts

### Brouillons

- `POST /ai/draft-request` (Manager) appelle le LLM une fois (`need_request`) pour produire missions, compétences indispensables, compétences apprenables et critères suggérés. Les poids sont **normalisés par du code** (conversion en entiers positifs de somme exactement 100 ; répartition équitable si tous les poids sont nuls).
- `POST /ai/draft-offer` (Recruteur) produit un brouillon de fiche d'offre via `need_offer`.

Dans les deux cas, la sortie est validée par Pydantic ; un échec de validation ou de LLM remonte en erreur de service.

### Synthèse de divergences

`POST /ai/divergence-summary/{application_id}` (DRH/Recruteur) reçoit le classement Backend et les commentaires. L'agent produit `consensus_points`, `divergence_points`, `verification_points` et un texte.

Le code impose deux invariants :

- si `has_divergence` est faux, aucune divergence n'est inventée et une phrase le précise ;
- le texte se termine toujours par « Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains. »

Aucun score reçu n'est modifié.

### Registre de prompts

Les prompts sont des fichiers Markdown versionnés dans `ai/app/prompt_versions/<nom>/vN.md`. Le manifeste `active.json` choisit la version active. `load_prompt(name)` valide le nom et la version et échoue proprement si le fichier manque ou est vide. Prompts présents : `orchestrator` (v2 active), `need_request`, `need_offer`, `rag_query_rewrite`, `scheduling_slot_filter`, `questions`, `divergence_summary`, `grill_me`.

## 11. Appels LLM et fiabilité

`llm.py` :

- appelle une API compatible OpenAI (`/chat/completions`, `/embeddings`) avec la clé de la gateway ;
- gère les timeouts ; `chat_json` retente une fois en cas de JSON invalide, de `5xx` ou d'erreur réseau ; `embed` retente jusqu'à trois fois sur `429`/`5xx`/erreur réseau avec un délai exponentiel ;
- extrait un objet JSON même si le modèle l'entoure de texte, et supprime les blocs `…` éventuels ;
- valide les sorties par Pydantic (`structured`, avec une seconde tentative corrective en cas de JSON non conforme) ou par extraction JSON (`chat_json`) ;
- vérifie la dimension des embeddings et le nombre de vecteurs renvoyés ;
- lève `LLMError` en cas d'échec, traduit en `503` par l'application (ou erreur de route).

Les erreurs Backend sont traduites : `401/403` → erreur d'accès (souvent `403`), `5xx`/timeout → `503` ou `502` avec message « Backend temporairement indisponible ». Un échec de confirmation Backend renvoie un message invitant à vérifier le planning avant de réessayer.

## 12. Tests et limites

```powershell
.\ai\run-tests.ps1   # suites unitaires racine, ai/tests et ai/doxa-ai-b/tests (mock)
$env:DOXA_E2E_PASSWORD = "<mot_de_passe_des_comptes_de_demo>"
.\ai\run-tests.ps1 -RealBackend   # ajoute tests_e2e contre les services Docker réels
```

Les suites unitaires couvrent le graphe et le HITL, la persistance des actions, le garde-fous des rôles, les clients Backend HTTP/mock, les embeddings et leur cache, le chunking, les preuves, les questions, le RAG, les brouillons, les divergences et le mode Grill me. La CI exécute les trois périmètres avec `MOCK_BACKEND=true`.

La suite `tests_e2e/test_real_backend.py` vérifie en conditions réelles la santé du service et des modes HTTP, la planification et l'annulation sans écriture, les questions d'entretien et le RAG. Elle exige la stack Docker démarrée, un LLM configuré et des données de démonstration (offre `OPEN`, candidature `PRESELECTED`, entretien affecté) ; elle est ignorée par défaut et n'est pas lancée en CI.

Limites à connaître :

- **`/ai/chat` ne route pas encore vers le RAG.** Les questions documentaires passent par `/ai/rag/search` ; le drawer du Frontend n'appelle aujourd'hui que `/ai/chat`. Les prompts rapides de type « Quels candidats... » ne déclenchent donc pas de recherche citée tant que le routage n'est pas ajouté.
- **Certaines routes IA-A ne sont pas encore consommées par le Frontend** : brouillons, synthèse de divergences et RAG.
- **Historique en mémoire** : non partagé entre instances, limité à quatre messages.
- **HITL sur fichier JSON** : adapté à une instance unique ou à un volume partagé, sans coordination multi-processus robuste.
- **Embedding lexical** : `local-hash` rapproche des mots et des n-grams, pas des concepts ; la qualité de recherche sémantique serait meilleure avec un modèle d'embedding dédié.
- **Indexation manuelle** : les scripts de `seed/` ne sont pas exécutés automatiquement par le service.
- **Sessions sans persistance** : un redémarrage vide l'historique et le mode Grill me.
- **Coût et disponibilité LLM** : toute fonction conversationnelle dépend de la gateway ; le RAG et les embeddings locaux peuvent fonctionner sans LLM de chat, mais la reformulation retombe alors sur la question brute.
