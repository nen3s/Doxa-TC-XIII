# PRD — Binôme Backend Development (Doxa · TC XIII · 30 h)

> **Références** : [analyse_projet_doxa_tc13.md](analyse_projet_doxa_tc13.md) · `CDC p. 2–10` · `Annexe p. 2–7`  
> **Binôme** : `BE-A` (Socle, Auth/RBAC, Workflow 9 étapes, Versioning, Clôture, Rétention 1 an, Audit) & `BE-B` (Métier CRUD, Import dataset, Stockage/pgvector, Planning/Conflits, Scores déterministes, Endpoints Tools IA)  
> **Stack recommandée** `[Recommandation]` : **Python · FastAPI · SQLAlchemy · Alembic · PostgreSQL + `pgvector` · JWT · `Mailpit` (SMTP local démo) · Docker Compose**  
> **Objectif 30 h** : Livrer une API unique, documentée (OpenAPI/Swagger auto), sécurisée (RBAC strict + clôture + rétention 1 an), auditable et consommée proprement par **Frontend** et **Agentic AI**.

---

## 1. Principes d'architecture non négociables

1. **Source unique de vérité** : aucune donnée critique dupliquée ; statuts, versions de fiche/grille et dates d'entretiens gérés transactionnellement.
2. **Zéro logique métier critique déléguée à l'IA** : RBAC, machine à états, détection de conflits horaires, **calcul des scores pondérés & classement chiffré**, clôture d'offre, rétention 1 an et journal d'audit sont **100 % déterministes**.
3. **Zero-trust pour les agents IA** : le binôme Agentic AI **n'a jamais** d'accès SQL admin direct ; il appelle l'API Backend avec le **JWT de l'utilisateur connecté**, et toute mutation passe par un mode **`dry_run=true`** puis confirmation humaine.
4. **Sécurité temporelle** :
   - **Clôture d'offre par le recruteur** (`OPEN → CLOSED`) → coupure immédiate des accès `OPERATIONAL_EVALUATOR` aux CV/dossiers de cette offre (`Mehdi p. 6`).
   - **Rétention 1 an max des candidatures évaluées** (`retention_expires_at = evaluated_at + 365 days`) → invisibles/purgées après 1 an, tout en couvrant l'audit à 6 mois (`Samira p. 5`).

---

## 2. Enums officiels (contrat gelé à H2 avec FE, UX & AI)

```text
Role:
  MANAGER | DRH | RECRUITER | INTERNAL_EVALUATOR | OPERATIONAL_EVALUATOR | CANDIDATE

RequestStatus:
  DRAFT | SUBMITTED | NEEDS_CLARIFICATION | APPROVED | REFUSED

OfferStatus:
  DRAFT | STRATEGY_PENDING | OPEN | CLOSED

ApplicationStatus:
  RECEIVED | PRESELECTED | REJECTED | INTERVIEW_SCHEDULED | EVALUATED
  | COMPLEMENT_REQUESTED | FINAL_SELECTED | FINAL_NOT_SELECTED

InterviewStatus:
  PROPOSED | CONFIRMED | RESCHEDULE_REQUESTED | CANCELLED_EVALUATOR
  | RESCHEDULED | COMPLETED

InterviewType:
  HR | TECHNICAL | PRACTICAL_TEST | MANAGER

FinalVote:
  PENDING | APPROVE | REJECT | REQUEST_COMPLEMENT
```

---

## 3. Modèle de données PostgreSQL + `pgvector` (`BE-A`)

| Table | Champs clés | Règles / Contraintes |
|---|---|---|
| `departments` | `id`, `name` | Référentiel des structures |
| `users` | `id`, `email` (unique), `password_hash`, `full_name`, `role`, `department_id`, `skills[]` (pour évaluateurs) | Comptes de démo des 6 rôles |
| `recruitment_requests` | `id`, `requester_id`, `department_id`, `title`, `reason` (`DEPARTURE`\|`CREATION`\|`WORKLOAD`), `locations[]`, `headcount`, `target_date`, `missions`, `must_have_skills[]`, `learnable_skills[]`, `status`, `drh_comment`, `created_at`, `updated_at` | `NEEDS_CLARIFICATION ≠ REFUSED` |
| `job_offers` | `id`, `request_id`, `recruiter_id`, `status`, `current_version_id`, `closed_by`, `closed_at`, `created_at` | **`closed_by` = `RECRUITER` uniquement** |
| `job_offer_versions` | `id`, `offer_id`, `version_number` (`v1.0`, `v1.1`), `title`, `description`, `locations[]`, `qualifications`, `conditions`, `is_frozen`, `created_by`, `created_at` | **Immuable** dès `is_frozen=true` (à la 1re éval.) |
| `evaluation_grids` | `id`, `offer_version_id`, `status` (`PROPOSED`\|`FROZEN`), `proposed_by` (`MANAGER`), `validated_by` (`DRH`), `frozen_at` | **Manager propose → DRH valide & fige** |
| `evaluation_criteria` | `id`, `grid_id`, `label`, `category` (`TECH`\|`REASONING`\|`SOFT`\|`MUST_HAVE`), `weight` (somme = 100), `max_score` (ex. 20) | Échelle uniforme obligatoire |
| `recruitment_strategies` | `id`, `offer_id`, `channels[]` (`INTERNAL`, `JOBBOARD`, `NETWORK`, `AGENCY`), `notes`, `status` (`PROPOSED`\|`APPROVED`\|`REJECTED`), `validated_by` | Interne uniquement (`CDC p. 7`) |
| `candidates` | `id`, `email` (unique), `full_name`, `phone`, `access_token_hash` (magic link) | 1 candidat → N candidatures (**pas de mot de passe requis**) |
| `applications` | `id`, `offer_id`, `candidate_id`, `status`, `preselection_reason`, `preselected_by`, `manager_opinion`, `evaluated_at`, **`retention_expires_at`**, `is_purged`, `created_at` | `UNIQUE(offer_id, candidate_id)` (`Sarah p. 7`) ; purge si `NOW() > retention_expires_at` |
| `documents` | `id`, `application_id`, `doc_type` (`CV`\|`COVER_LETTER`\|`DIPLOMA`\|`OTHER`), `filename`, `storage_path`, `mime_type`, `extracted_text`, `uploaded_at` | Lié à **application** (CV adapté par offre) |
| `document_chunks` | `id`, `document_id`, `offer_id`, `application_id`, `section`, `page`, `content`, `embedding vector(1536)` `[dim selon modèle]` | Index vectoriel + **filtrage SQL RBAC obligatoire avant cosine search** |
| `availability_slots` | `id`, `user_id`, `start_at`, `end_at`, `is_available`, `reason` | Dispos évaluateurs & exceptions |
| `interviews` | `id`, `application_id`, `interview_type`, `start_at`, `end_at`, `proposed_slots jsonb` (3–5 créneaux anonymisés), `candidate_constraint_text`, `location_or_link`, `candidate_instructions`, `status`, `scheduled_by`, `rescheduled_from_id`, `ai_suggested_questions jsonb` | Statut unique anti-doublon (`Sarah p. 7`) + sélection atomique |
| `interview_evaluators` | `id`, `interview_id`, `evaluator_id`, `assigned_skills[]`, `status` (`ASSIGNED`\|`DECLINED`\|`COMPLETED`) | Lie l'évaluateur à ses compétences |
| `evaluations` | `id`, `interview_id`, `evaluator_id`, `grid_id` (figée !), `overall_comment`, `recommendation` (`STRONG_YES`\|`YES`\|`MAYBE`\|`NO`), `submitted_at` | Référence la **version exacte de grille** |
| `evaluation_scores` | `id`, `evaluation_id`, `criterion_id`, `score`, `comment` | Scores structurés pour calcul déterministe |
| `final_decisions` | `id`, `application_id`, `drh_vote`, `drh_comment`, `drh_voted_at`, `manager_vote`, `manager_comment`, `manager_voted_at`, `final_outcome` (`PENDING`\|`SELECTED`\|`NOT_SELECTED`\|`COMPLEMENT`), `recorded_by`, `recorded_at` | **Clôture uniquement si `drh_vote` et `manager_vote` alignés** |
| `notifications` | `id`, `user_id`, `type`, `title`, `body`, `entity_type`, `entity_id`, `is_read`, `created_at` | In-app (polling/refetch) |
| `audit_logs` | `id`, `actor_id`, `actor_role`, `action`, `entity_type`, `entity_id`, `offer_version`, `reason`, `metadata jsonb`, `created_at` | **Append-only** (aucun UPDATE/DELETE) |

---

## 4. Règles RBAC & sécurité critiques (`BE-A`)

| Ressource / Action | `MANAGER` | `DRH` | `RECRUITER` | `INTERNAL_EVALUATOR` | `OPERATIONAL_EVALUATOR` | `CANDIDATE` |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Créer / éditer besoin (son dept.) | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Approuver / `NEEDS_CLARIFICATION` / Refuser besoin | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Proposer critères grille d'évaluation | ✓ | ✗ | ✗ | ✗ | ✗ | ✗ |
| Valider & figer grille d'évaluation | ✗ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Rédiger offre / versionner / stratégie | ✗ | Valide stratégie | ✓ | ✗ | ✗ | ✗ |
| **Clôturer l'offre (`OPEN → CLOSED`)** | ✗ | ✗ | **✓** | ✗ | ✗ | ✗ |
| Lire CV / Dossiers | Son dept. (présél.+) | Tous (< 1 an) | Offres gérées (< 1 an) | Offres actives | **Assignés uniquement & offre `OPEN` & `< 1 an`** | **Ses propres pièces** |
| Présélectionner / écarter + motif | Avis optionnel | Lecture | ✓ | ✗ | ✗ | ✗ |
| Planifier / reprogrammer entretien | ✗ | Lecture | Lecture (notifié) | **✓** | Signalement seul | Confirme / choisit créneau / demande report |
| Soumettre grille évaluation | ✗ | Lecture | Lecture | Lecture | **✓ (assignés)** | ✗ |
| Double validation finale | **✓ (vote)** | **✓ (vote + enregistre)** | Lecture | ✗ | ✗ | Voit résultat final |
| Lire `audit_logs` | Ses demandes | **Tous** | Ses offres | Ses plannings | ✗ | ✗ |

**Règle de purge 1 an (`F14`)** :
- À chaque passage d'une candidature à `EVALUATED` ou enregistrement de décision finale : fixer `retention_expires_at = NOW() + 365 days`.
- Endpoint admin/tâche `POST /api/v1/admin/retention/purge` (idempotent + script cron/CLI) : anonymise/supprime `documents`, `document_chunks`, données personnelles des `applications` où `retention_expires_at < NOW()`, positionne `is_purged = true` et écrit une entrée `audit_logs` (`RETENTION_PURGE`).

---

## 5. Catalogue des endpoints REST (API v1 — contrat gelé à H2)

### Auth & utilisateurs (`BE-A`)
- `POST /api/v1/auth/login` → JWT (`user_id`, `role`, `department_id`, `exp`)
- `GET /api/v1/auth/me`
- `GET /api/v1/users?role=&skill=` (pour désigner les évaluateurs compétents)

### Besoins, offres, versions, grilles & stratégie (`BE-A` + `BE-B`)
- `GET/POST /api/v1/requests` · `GET/PATCH /api/v1/requests/{id}`
- `POST /api/v1/requests/{id}/review` (`APPROVE` | `NEEDS_CLARIFICATION` | `REFUSE` + comment)
- `GET/POST /api/v1/offers` · `GET /api/v1/offers/{id}`
- `POST /api/v1/offers/{id}/versions` (crée `v1.x` tant que non figée ou nouvelle version tracée)
- `POST /api/v1/offers/{id}/strategy` · `POST /api/v1/offers/{id}/strategy/review` (`DRH`)
- `POST /api/v1/offers/{id}/close` (**`RECRUITER` uniquement** → `CLOSED`, `closed_by`, `closed_at`, révocation immédiate des accès `OPERATIONAL_EVALUATOR` + entrée `audit_logs`)
- `POST /api/v1/offers/{offer_id}/grid/propose` (`MANAGER`) · `POST /api/v1/offers/{offer_id}/grid/freeze` (`DRH`) · `GET /api/v1/offers/{offer_id}/grid`

### Candidatures & documents (`BE-B`)
- `GET /api/v1/candidate/magic/{token}` (**sans login** — retourne l'avancement des candidatures liées à l'email du token + type/lieu/consignes + **3–5 créneaux anonymisés**, jamais le calendrier complet des évaluateurs !)
- `POST /api/v1/candidate/magic/{token}/select-slot` (**transaction SQL atomique** : vérifie disponibilité du créneau → `409 Conflict` si déjà pris, sinon annule l'ancien créneau, met à jour `interviews`, notifie `INTERNAL_EVALUATOR` / `RECRUITER` / `OPERATIONAL_EVALUATOR` + **email de confirmation** + déclenche génération questions IA)
- `POST /api/v1/candidate/magic/{token}/request-reschedule` (enregistre `candidate_constraint_text` ex. *« examen mardi, je préfère jeudi matin »* → `RESCHEDULE_REQUESTED` + alerte `INTERNAL_EVALUATOR` & `Agent 3`)
- `GET /api/v1/offers/{offer_id}/applications?status=&q=&sort=&page=&size=` (tri/filtre/pagination)
- `GET /api/v1/applications/{id}` (RBAC + vérification offre `OPEN` pour `OPERATIONAL_EVALUATOR` + `!is_purged`)
- `POST /api/v1/applications/{id}/preselect` (`PRESELECTED` | `REJECTED` + `reason` obligatoire + option `ask_manager` ; **envoie email `Mailpit` si statut communiqué**)
- `POST /api/v1/applications/{id}/manager-opinion`
- `GET /api/v1/documents/{id}/download` (RBAC + headers sécurisés ; `403` si offre close pour `OPERATIONAL_EVALUATOR` ou `410` si purgée > 1 an)
- `GET /api/v1/documents/{id}/text` (texte extrait pour inspection/UI)

### Entretiens, planning & indisponibilités (`BE-B`)
- `GET /api/v1/interviews?offer_id=&evaluator_id=&status=&from=&to=`
- `POST /api/v1/interviews` (`INTERNAL_EVALUATOR` — vérifie conflits SQL, peut attacher **3–5 `proposed_slots` anonymisés** et **envoie l'email magic link via `Mailpit`**)
- `PATCH /api/v1/interviews/{id}/reschedule` (`INTERNAL_EVALUATOR`, met `rescheduled_from_id`, annule ancien créneau, **notifie candidat par email `Mailpit` mentionnant explicitement l'annulation de l'ancien créneau** + évaluateurs + recruteur)
- `POST /api/v1/evaluators/unavailability` (`OPERATIONAL_EVALUATOR` — bascule les entretiens impactés en `CANCELLED_EVALUATOR` + notifs immédiates à `INTERNAL_EVALUATOR` pour reprogrammation, `RECRUITER` pour suivi, et `CANDIDATE` via email)
- `GET /api/v1/availability/slots?evaluator_ids=&date_from=&date_to=&duration_min=` (moteur déterministe renvoyant créneaux anonymisés)

### Évaluations, scores déterministes & décision finale (`BE-B` + `BE-A`)
- `POST /api/v1/interviews/{id}/evaluations` (`OPERATIONAL_EVALUATOR`, valide conformité avec `grid_id` figée + échelle)
- `GET /api/v1/offers/{offer_id}/ranking` (**calcul déterministe** : moyenne pondérée par critère, indicateur d'écart `score_spread = max - min`, flag `has_divergence` si `score_spread >= seuil` ou désaccord vote `Manager` vs `OPERATIONAL_EVALUATOR` !)
- `POST /api/v1/applications/{id}/transmit-to-drh` (`RECRUITER`)
- `POST /api/v1/applications/{id}/final-decision/vote` (`DRH` ou `MANAGER` : `APPROVE` | `REJECT` | `REQUEST_COMPLEMENT` + comment ; si `REQUEST_COMPLEMENT` → boucle étape 7 `COMPLEMENT_REQUESTED` + notif `INTERNAL_EVALUATOR` ; si double accord → enregistrement final + `audit_logs`)

### Audit, notifications & rétention (`BE-A`)
- `GET /api/v1/audit-logs?offer_id=&application_id=&actor_id=&from=&to=`
- `GET /api/v1/notifications` · `PATCH /api/v1/notifications/{id}/read`
- **Service Email (`Mailpit` SMTP local)** `[Recommandation 30 h]` : `send_candidate_email(template, application, payload)` déclenché sur `RECEIVED`, `PRESELECTED`/`REJECTED`, `INTERVIEW_PROPOSED`/`RESCHEDULED` (avec magic link + mention *annule le créneau précédent*), `INTERVIEW_CONFIRMED`, `FINAL_DECISION`. UI `Mailpit` (`http://localhost:8025`) prête à montrer en direct au jury.
- **Note sécurité magic link** : `/api/v1/candidate/magic/{token}*` sont les seuls endpoints non-JWT — protégés par **token opaque haute entropie hashé en DB**, expirant à clôture/rétention.
- `POST /api/v1/admin/retention/purge` (démonstration règle 1 an max)

### Endpoints dédiés **Agentic AI** (`BE-B` — toujours sous JWT utilisateur !)
- `POST /api/v1/ai-tools/chunks/upsert` (ingestion chunkée par le service IA à l'init/import)
- `POST /api/v1/ai-tools/rag/search` (`query_embedding`, `offer_id?`, `top_k`) → **exécute le filtre SQL RBAC (`role`, `assigned`, `offer.status != CLOSED` pour `OPERATIONAL_EVALUATOR`, `is_purged = false`) AVANT la similarité `pgvector`**
- `POST /api/v1/ai-tools/scheduling/propose` (`dry_run`: vérifie dispos, compétences, conflits déterministes → renvoie créneaux valides + alternatives sans rien écrire)
- `POST /api/v1/ai-tools/scheduling/commit` (exécute la transaction atomique **après confirmation HITL** + notifs + `audit_logs` avec tag `assisted_by_ai=true`)
- `POST /api/v1/ai-tools/interviews/{id}/suggested-questions` (sauvegarde les questions générées pour l'évaluateur op.)

---

## 6. Moteur de calcul des scores & divergences (100 % déterministe)

- **Score d'une évaluation** : `Σ (score_critère / max_score) × weight` → normalisé `/20` (ou `/100`).
- **Score officiel d'une candidature** : moyenne arithmétique (ou pondérée par type si défini) des évaluations soumises sur la **même version de grille figée**.
- **Détection de divergence brute** (`has_divergence = true`) si :
  - écart entre 2 évaluateurs ≥ `4/20` (configurable en `.env`), **OU**
  - un évaluateur recommande `STRONG_YES`/`YES` tandis que le Manager ou un autre évaluateur met `NO` / avis défavorable.
- Le résultat JSON est exposé à la fois au **Frontend** (Score officiel) et à l'**Agent 4** (pour expliquer les *pourquoi* textuels).

---

## 7. Répartition `BE-A` vs `BE-B` & planning 30 h

| Créneau | `BE-A` | `BE-B` | Jalon |
|---|---|---|---|
| **H0 – H2** | Docker Compose (`postgres+pgvector` + **`mailpit`**), schéma SQL, enums, **OpenAPI v1** | Audit du format du **dataset existant** + plan de mapping | **J1 (H2)** : OpenAPI v1 gelé & repo up |
| **H2 – H12** | Migrations Alembic, Auth JWT (5 rôles internes), RBAC (incl. clôture recruteur), machine à états 9 étapes, `audit_logs`, purge 1 an, **service email `Mailpit`** | Script import dataset (`applications` N-N, tokens magic link, dates > 1 an), CRUD offres/candidatures/filtres, stockage | **J2 (H12)** : Flux 1→9 testable dans Swagger + emails dans `Mailpit` |
| **H12 – H22** | Validation double accord étape 9, grille `propose/freeze`, notifications in-app cascade | `pgvector` + `/ai-tools/rag/search` filtré RBAC, moteur dispos/conflits + **magic link `select-slot` atomique**, **`/scheduling/propose` & `commit`**, `/ranking` | **J3 (H22)** : Tous *tools* IA + choix créneau live |
| **H22 – H27** | Tests RBAC (cross-offre, **offre clôturée par recruteur → 403**, **> 1 an → 410/purgé**), tests double validation | Tests concurrence créneaux, cohérence scores/divergences, perf requêtes RAG, reset DB propre | **J4 (H27)** : **Code Freeze** |
| **H27 – H30** | Sauvegarde DB démo + support technique pitch | Vérification logs/santé API + script reset en 1 commande | **Livraison H30** |

---

## 8. Definition of Done (DoD)
- [ ] `docker compose up` lance DB (`pgvector`) + **`Mailpit`** + API + migrations + import du dataset existant en **< 2 min**.
- [ ] **Magic link Candidat** vérifié : email visible dans `Mailpit`, 3–5 créneaux anonymisés uniquement, double-booking bloqué par **`409 Conflict`**.
- [ ] Swagger `/docs` à jour avec schémas complets, sans erreur 500 sur le scénario fil rouge.
- [ ] **Preuves sécurité** démontrables via API/UI : `OPERATIONAL_EVALUATOR` reçoit `403` sur une offre autre ou **clôturée par le recruteur** ; `rag/search` ne renvoie **jamais** de chunk interdit ou **> 1 an**.
- [ ] `audit_logs` permet de reconstituer en 1 requête tout l'historique d'un recrutement (auteur, date, version de fiche/grille, motif).
- [ ] Score officiel et classement calculés à 100 % par code déterministe vérifié par test unitaire.
