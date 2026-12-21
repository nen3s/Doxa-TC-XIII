# PRD — Binôme Agentic AI (Doxa · TC XIII · 30 h)

> **Références** : [analyse_projet_doxa_tc13.md](analyse_projet_doxa_tc13.md) · `CDC p. 8, 11` · `Annexe p. 3–6`  
> **Binôme** : `AI-A` (Pipeline ingestion/chunking dataset, Agent 2 RAG/Présélection, Agent 1 Besoin/Fiche, Agent 4 Synthèse divergences) & `AI-B` (Orchestrateur LangGraph, Chatbot HITL, Agent 3 Planification/Reprogrammation, Agent 4 Questions d'entretien, Tests pièges)  
> **Stack recommandée** `[Recommandation]` : **Python · FastAPI (microservice `/ai`) · LangGraph · LLM avec Structured Outputs (JSON Schema) · Embeddings (API ou modèle léger local)**  
> **Objectif 30 h** : Livrer un **assistant multi-agents fiable, auditable et sûr** couvrant les **3 exigences obligatoires `CDC p. 11`** (*RAG cité, Chatbot d'actions avec confirmation, Orchestration multi-étapes*) + les versions légères des pistes `CDC p. 8 #1` et `#4`.

---

## 1. Principes & garde-fous non négociables

1. **Conformité RBAC & sécurité zéro fuite** :
   - Le service IA **reçoit le JWT de l'utilisateur** à chaque requête et le **propage** à tous ses appels vers le Backend.
   - **Aucun accès direct à PostgreSQL en écriture** et **aucune clé admin** : la recherche vectorielle passe obligatoirement par `POST /api/v1/ai-tools/rag/search` (filtré côté SQL sur rôle, offre ouverte pour `OPERATIONAL_EVALUATOR`, `is_purged = false` < 1 an).
   - **Le rôle `CANDIDATE` est refusé (`403`)** sur toutes les routes IA internes.
2. **Human-in-the-Loop obligatoire (`CDC p. 11 #2`)** : toute opération modifiant des données (`PLANIFIER`, `REPROGRAMMER`, `SIGNALER_INDISPONIBILITÉ`) s'arrête obligatoirement en renvoyant `proposed_action` (`requires_confirmation: true`) obtenu via `dry_run`. L'exécution ne se fait **qu'après validation explicite de l'utilisateur**.
3. **Zéro IA artificielle** :
   - L'IA **ne calcule jamais** la note officielle ni le classement chiffré (fournis par Backend `/ranking`).
   - L'IA **ne rejette jamais** un candidat automatiquement et **n'approuve jamais** un recrutement.
4. **Citations vérifiables** : toute affirmation tirée d'un CV doit inclure `document_id`, `filename`, `section`, `excerpt`. Si aucun passage pertinent n'est trouvé → répondre honnêtement *« Aucune preuve trouvée dans les dossiers autorisés »*.

---

## 2. Architecture multi-agents cible (1 Orchestrateur + 4 Agents)

```mermaid
flowchart TD
    REQ["POST /ai/chat (JWT + role + offer_id + message)"] --> GATE["Guard RBAC<br/>(bloque CANDIDATE, extrait rôle & scope)"]
    GATE --> ORCH["Orchestrateur (LangGraph Supervisor)<br/>Route selon intention + rôle autorisé"]

    ORCH --> A1["Agent 1 : Besoin & Fiche [P1 léger]<br/>(MANAGER / RECRUITER)"]
    ORCH --> A2["Agent 2 : RAG & Présélection [P0]<br/>(RECRUITER / OPERATIONAL_EVALUATOR assigné)"]
    ORCH --> A3["Agent 3 : Planification & Reprog. [P0]<br/>(INTERNAL_EVALUATOR uniquement ;<br/>OPERATIONAL_EVALUATOR signalement)"]
    ORCH --> A4["Agent 4 : Questions [P0] & Divergences [P1]<br/>(OPERATIONAL_EVALUATOR / DRH / RECRUITER)"]

    A2 --> RAG_API["Backend /ai-tools/rag/search"]
    A3 --> SCH_DRY["Backend /ai-tools/scheduling/propose (dry_run)"]
    A3 --> HITL["Interrupt HITL -> proposed_action JSON"]
    HITL -. "Après clic Confirmer FE" .-> SCH_COM["Backend /ai-tools/scheduling/commit"]
    A4 --> Q_API["Backend /ai-tools/interviews/{id}/suggested-questions"]
```

### Matrice d'accès strict par rôle

| Agent | `MANAGER` | `DRH` | `RECRUITER` | `INTERNAL_EVALUATOR` | `OPERATIONAL_EVALUATOR` | `CANDIDATE` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Agent 1** (Besoin & Fiche) | ✓ (Besoin) | Lecture | ✓ (Offre) | ✗ | ✗ | ✗ |
| **Agent 2** (RAG CV) | ✗ | ✓ (synthèse) | ✓ (ses offres) | ✗ | ✓ *(ses candidats & offre `OPEN`)* | ✗ |
| **Agent 3** (Planif. / Reprog.) | ✗ | ✗ | Lecture (notifié) | **✓ (exclusif)** | Signalement seul | ✗ |
| **Agent 4** (Questions / Divergences) | ✗ | ✓ (Divergences) | ✓ (Divergences) | ✓ (Questions) | ✓ (Questions) | ✗ |

---

## 3. Spécifications détaillées de chaque composant

### 3.1 Pipeline d'ingestion & chunking du dataset existant (`AI-A` · P0)
- **Entrée** : dataset de test déjà disponible (CV PDF/DOCX + lettres + métadonnées offres).
- **Extraction propre** : parsing texte par page (`pymupdf` / `pdfplumber`) avec détection de langue (FR/EN).
- **Chunking sémantique structuré** (CRITIQUE pour `Inès p. 4` — éviter les faux positifs mots-clés !) :
  - Découper par **section détectée** : `EXPERIENCE`, `EDUCATION_TRAINING`, `CERTIFICATION`, `SKILLS`, `PROJECTS`, `SUMMARY`.
  - Conserver métadonnées : `document_id`, `application_id`, `offer_id`, `section`, `page`, `duration_hint` (ex. détecter « 2 jours », « bootcamp », « 3 ans » si présent).
- **Indexation** : calcul des embeddings en batch (avec **cache disque JSON/SQLite** pour éviter de re-payer/re-calculer lors des redémarrages démo !) → envoi via `POST /api/v1/ai-tools/chunks/upsert`.

### 3.2 Agent 2 — RAG & Présélection (`AI-A` · P0 · `F15, F19`)
- **Besoin** : `CDC p. 11 #1` & `CDC p. 8 #2` & `Inès p. 4` (ex. *« candidats ayant travaillé sur des projets d'analyse de données dans le secteur bancaire avec Power BI »*).
- **Workflow** :
  1. Réécrit/normalise la requête métier et génère son embedding.
  2. Appelle `POST /api/v1/ai-tools/rag/search` (avec JWT utilisateur + `offer_id`).
  3. Analyse chaque groupe de chunks **par candidat** : distingue **expérience professionnelle réelle** vs **formation courte / certification / mention isolée**.
  4. Retourne une liste structurée avec **extrait littéral**, `section`, `page`, et champ **`warning`** si preuve faible (ex. *« Mention Power BI uniquement dans une formation de 2 jours »*).
- **Extension P1 (`F19`)** : mode batch pré-classement sur les CV de l'offre (résultat mis en cache pour ouverture instantanée côté Recruteur).

### 3.3 Agent 3 — Planification & Reprogrammation (`AI-B` · P0 · `F16, F17`)
- **Besoins** : `CDC p. 11 #2–3` & `CDC p. 8 #3` & `Mehdi p. 6` & `Sarah p. 7`.
- **Outils (*tools*) Backend consommés** :
  - `list_preselected_candidates(offer_id)`
  - `list_evaluators(skill)`
  - `get_evaluator_interviews(evaluator_id, date_range)`
  - `propose_schedule(params)` → `/ai-tools/scheduling/propose` (`dry_run=true`)
  - `commit_schedule(action_id, payload)` → `/ai-tools/scheduling/commit` *(uniquement après confirmation utilisateur !)*
- **Scénario A — Chatbot de reprogrammation suite à désistement ou contrainte candidat (`F16`)** :
  1. Détecte l'intention (`RESCHEDULE_INTERVIEWS`), extrait `evaluateur`, `plage` et/ou la **contrainte libre du candidat** (`candidate_constraint_text`, ex. *« examen mardi, je préfère jeudi matin »*). S'il manque une info → **pose une question de clarification** (`CDC p. 11 #2`).
  2. Appelle `propose_schedule` (**algorithme déterministe Backend**) et **trie/filtre les 3–5 créneaux anonymisés compatibles** selon la préférence exprimée.
  3. Retourne `proposed_action` avec `diff_rows` (`Avant → Après` par candidat).
  4. **Après clic `Confirmer`**, exécute `commit_schedule` → **envoie l'email magic link `Mailpit`** (mention *« annule le créneau précédent »* + boutons choix de créneau) et notifie évaluateur interne & recruteur.
  5. **Important** : lorsque le candidat choisit son créneau sur `/c/:token`, **aucun LLM n'est appelé côté candidat** (réservation atomique directe côté Backend, qui déclenche ensuite **Agent 4 Questions** côté interne !).
- **Scénario B — Orchestration complète multi-opérations (`F17`)** :
  1. Identifie les candidats présélectionnés & les **compétences de la grille figée** à évaluer.
  2. Recherche les évaluateurs opérationnels compétents.
  3. Consulte leurs disponibilités via `propose_schedule`.
  4. **Adaptation dynamique** : si un évaluateur est indisponible, recherche automatiquement une alternative (autre créneau ou autre évaluateur compétent) et l'explique.
  5. Soumet le planning complet via `proposed_action` (HITL).
  6. **Une fois validé**, déclenche automatiquement **Agent 4 (Questions)** pour chaque entretien créé et sauvegarde via `/suggested-questions`.

### 3.4 Agent 4 — Questions d'entretien (`AI-B` · P0) & Synthèse des divergences (`AI-A` · P1)
- **Volet Questions (`F17` — P0, déclenché post-validation planning)** :
  - Entrée : CV du candidat + **compétences assignées précisément à cet évaluateur** + exigences version figée (`v1.0`).
  - Sortie : 5–7 questions ciblées (ex. architecture logicielle pour Mehdi, **pas** bases de données !) + *ce qu'il faut observer* dans la réponse (aligné avec la grille figée).
- **Volet Synthèse des divergences (`F20` — P1, piste `CDC p. 8 #4`)** :
  - Entrée : résultat déterministe `/ranking` (scores officiels + `has_divergence`) + commentaires libres des évaluateurs & du Manager.
  - Sortie JSON : `consensus_points[]`, `divergence_points[]` (*ex. Mehdi valorise le raisonnement technique, Manager critique l'inadéquation métier*), `verification_points[]` (*questions à trancher avant décision DRH*).
  - **Rappel systématique** dans le texte : *« Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains. »*

### 3.5 Agent 1 — Clarification de besoin & Fiche de poste (`AI-A` · P1 léger · `F18`)
- **En 30 h : 1 seul appel LLM avec *structured output* JSON** (pas de multi-tours complexe).
- **Entrée** : texte libre court du Manager (ex. *« développeur polyvalent »*) ou besoin validé (pour le Recruteur).
- **Sortie JSON** : `missions[]`, `must_have_skills[]`, `learnable_skills[]`, `suggested_criteria[]` (somme poids = 100), ou brouillon structuré d'annonce (intitulé, missions, lieu, qualifications, conditions).

---

## 4. API exposée au Frontend (`/ai/*`)

| Endpoint | Méthode | Rôle | Description |
|---|---|---|---|
| `/ai/chat` | `POST` | Internes | Requête conversationnelle orchestrée (`{ session_id?, offer_id?, message }`) → `AIResponse` |
| `/ai/actions/{action_id}/confirm` | `POST` | Internes | Exécute une `proposed_action` stockée en mémoire/état après clic `Confirmer` FE |
| `/ai/actions/{action_id}/cancel` | `POST` | Internes | Annule proprement une proposition HITL |
| `/ai/draft-request` | `POST` | `MANAGER` | Agent 1 (`F18`) : structuration besoin + critères grille |
| `/ai/draft-offer` | `POST` | `RECRUITER` | Agent 1 (`F18`) : brouillon fiche depuis besoin validé |
| `/ai/divergence-summary/{application_id}` | `POST` | `DRH`, `RECRUITER` | Agent 4 (`F20`) : synthèse comparative commentaires libres |
| `/ai/health` | `GET` | Tous | Vérification statut service & fournisseur LLM |

**Contrat de sortie unique `AIResponse`** (identique à `PRD_FRONTEND.md §2`) :
```json
{
  "session_id": "sess-123",
  "message": "J'ai trouvé 2 profils correspondant à une vraie expérience projet...",
  "citations": [
    {
      "document_id": "doc-42",
      "application_id": "app-18",
      "filename": "CV_Amine.pdf",
      "section": "EXPERIENCE",
      "excerpt": "2023-2025 : Analyste BI — Banque X, dashboards Power BI...",
      "warning": null
    }
  ],
  "proposed_action": {
    "action_id": "act-99",
    "type": "RESCHEDULE_INTERVIEWS",
    "summary": "Reprogrammer 3 entretiens de Mehdi",
    "diff_rows": [{ "label": "Sarah B.", "before": "Mar 14h (Mehdi)", "after": "Mer 10h (Karim)" }],
    "payload": {},
    "requires_confirmation": true
  }
}
```

---

## 5. Jeu de tests pièges obligatoire (sanity check avant H27)

1. **Test faux positif RAG** : requête sur *« Power BI + banque »* → doit remonter les vraies expériences en tête et **flagger** tout CV contenant uniquement une formation courte.
2. **Test RBAC cross-offre** : un `OPERATIONAL_EVALUATOR` interroge le RAG sur un candidat d'une autre offre → **0 fuite**.
3. **Test offre clôturée** : le recruteur clôt l'offre → même requête RAG par `OPERATIONAL_EVALUATOR` → **0 chunk retourné / accès refusé**.
4. **Test rétention 1 an** : candidature marquée expirée/purgée → **jamais** citée par le RAG.
5. **Test HITL refusé** : l'utilisateur clique `Annuler` sur une reprogrammation → **aucune écriture** côté Backend.
6. **Test orchestration complète** : planifier plusieurs candidats présélectionnés avec 1 évaluateur indisponible → proposition alternative + validation → questions ciblées créées automatiquement pour l'évaluateur assigné.
7. **Test divergence DRH** : avis opposés (Mehdi vs Manager) → alerte claire + points à vérifier, **sans modifier le score officiel**.

---

## 6. Répartition `AI-A` vs `AI-B` & planning 30 h

| Créneau | `AI-A` | `AI-B` | Jalon |
|---|---|---|---|
| **H0 – H2** | Inspection du **dataset existant** + choix modèle LLM/embeddings + clés `.env` | Setup repo FastAPI `/ai` + squelette graphe LangGraph + schéma `AIResponse` | **J1 (H2)** : Contrats validés avec BE/FE |
| **H2 – H12** | Parsing/chunking structuré par section + cache embeddings + upsert Backend + **Agent 2 (RAG cité)** | Guard RBAC (JWT propagé), Orchestrateur routeur + mémoire session + tools *dry_run* Backend | **J2 (H12)** : **1 requête RAG citée** fonctionnelle de bout en bout |
| **H12 – H22** | **Agent 1** (`draft-request`/`draft-offer` 1 appel JSON) + **Agent 4 Divergences** (`F20`) | **Agent 3** (`F16` désistement HITL + `F17` orchestration planning) → **Agent 4 Questions** | **J3 (H22)** : Tous scénarios live *(freeze P1 à H20 !)* |
| **H22 – H27** | Réglage prompts/warnings faux positifs + pré-cache requêtes démo | Exécution des **7 tests pièges §5** + gestion timeouts/retries propres | **J4 (H27)** : **Code Freeze** |
| **H27 – H30** | Contrôle quotas/API keys + backup réponses JSON | Répétition pitch (scénarios RAG, désistement, orchestration) | **Livraison H30** |

---

## 7. Definition of Done (DoD)
- [ ] Tous les appels Backend propagent le JWT de l'utilisateur (zéro clé admin, zéro SQL direct).
- [ ] Les **3 briques `CDC p. 11`** (*RAG cité, Chatbot d'actions avec confirmation, Orchestration multi-étapes → questions d'entretien*) fonctionnent en live.
- [ ] Les **7 tests pièges §5** passent au vert (dont RBAC offre close et rétention 1 an).
- [ ] Timeouts (15–20 s) et messages de repli propres si l'API LLM ralentit ou échoue pendant le pitch.
- [ ] Aucun calcul de score officiel ni décision finale automatisée par un LLM.
