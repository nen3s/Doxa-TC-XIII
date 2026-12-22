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

---

## 9. Calendly integration

> Additive integration specification; it does not replace Doxa's existing interview workflow or RBAC rules.

### 9.1 Purpose and ownership

Doxa integrates with Calendly API v2 through OAuth 2.1 Authorization Code + PKCE (S256). Each operational evaluator connects their own Calendly account. Doxa remains the source of truth for recruitment entities, assignments, interview status, candidate progress, audit history and authorization. Calendly is an external availability and booking provider.

The integration must not expose Calendly credentials to Frontend or Agentic AI. Calendly credentials are used only by the Backend integration service.

### 9.2 OAuth lifecycle

1. `GET /api/v1/integrations/calendly/authorize` --- `OPERATIONAL_EVALUATOR` only. Generate cryptographically random `state` and PKCE `code_verifier`; derive `code_challenge` with SHA-256 and base64url. Store state/verifier temporarily with the authenticated Doxa user, expiry and one-time-use status. Redirect to Calendly authorization.
2. `GET /api/v1/integrations/calendly/callback?code=&state=` --- public OAuth callback, not a general unauthenticated API. Validate one-time state, expiry and initiating user binding. Exchange code at `https://auth.calendly.com/oauth/token`, using the original redirect URI and PKCE verifier. Server-side client authentication uses the configured client credentials. Fetch/validate Calendly identity and persist the connection.
3. `GET /api/v1/integrations/calendly/status` --- authenticated evaluator; returns connection status, provider account label/URI and granted scopes only. Never returns tokens.
4. `DELETE /api/v1/integrations/calendly/connection` --- `OPERATIONAL_EVALUATOR` only; revoke/disconnect where supported, delete encrypted credentials and mark the integration disconnected. Preserve Doxa audit history and interview records.
5. Refresh access tokens server-side. Calendly access tokens expire after two hours. Refresh tokens are single-use/rotating: atomically replace the stored refresh token after every successful refresh. Handle `invalid_grant` by marking the connection as requiring reconnection.

OAuth security requirements:
- PKCE `S256` is mandatory.
- Validate `state` with constant-time comparison, one-time use and short expiry.
- Bind the OAuth attempt to the logged-in Doxa evaluator.
- Never accept a `user_id` from the browser as authority; derive it from the authenticated session/OAuth attempt.
- Store client secret and webhook signing key in server environment/secrets manager.
- Encrypt access and refresh tokens at rest; restrict database access and redact tokens from logs.
- Use HTTPS in production; localhost HTTP is permitted for Sandbox development.
- Request least-privilege scopes: `availability:read`, `event_types:read`, `scheduled_events:write`, `scheduled_events:read` (for reconciliation), and `webhooks:write` if webhook subscriptions are created. Confirm each endpoint's required scope in the current Calendly API reference before deployment.

### 9.3 Data model changes

Add `calendar_integrations`:

| Field | Type / rule | Description |
|---|---|---|
| `id` | UUID PK | Doxa integration ID |
| `user_id` | FK -> `users.id`, NOT NULL | Doxa evaluator owner |
| `provider` | enum/string, NOT NULL; `CALENDLY` | Provider |
| `provider_user_uri` | text, NOT NULL | Calendly user URI |
| `provider_organization_uri` | text, nullable | Calendly organization URI |
| `access_token_encrypted` | text, NOT NULL | Encrypted access token |
| `refresh_token_encrypted` | text, NOT NULL | Encrypted rotating refresh token |
| `token_expires_at` | timestamptz, NOT NULL | Access-token expiry |
| `scopes` | text[] | Granted scopes |
| `status` | enum/string | `CONNECTED`, `REAUTH_REQUIRED`, `DISCONNECTED`, `ERROR` |
| `created_at`, `updated_at` | timestamptz | Audit timestamps |

Constraints: unique `(user_id, provider)` for one connection per provider per evaluator; index `user_id`, `status`, and `token_expires_at`. Do not store plaintext tokens.

Extend existing `interviews` with nullable external-reference fields:
- `calendar_provider` (`CALENDLY` or null)
- `provider_event_uri`
- `provider_invitee_uri`
- `provider_cancel_url`
- `provider_reschedule_url`
- `provider_booking_status` (optional normalized mirror)

These fields map a Doxa interview to its Calendly booking. They do not replace `interviews.status`, `start_at`, `end_at`, `application_id` or evaluator assignments. Do not create a second Doxa interview for one webhook event.

Optional hardening: add `calendar_webhook_events` with provider event ID (unique), event type, received timestamp, processing status and minimal payload metadata to support idempotency and replay-safe processing. If the sprint cannot support this table, implement durable idempotency with an equivalent unique provider event key.

### 9.4 Calendly API operations

- Discover the connected user's event types using `GET /event_types` and retain the selected event type URI for each Doxa interview type/duration mapping.
- Retrieve slots using `GET /event_type_available_times` with `event_type`, `start_time`, `end_time`; request windows must not exceed 31 days.
- Optionally retrieve `GET /user_busy_times` for conflict visibility; requests must not exceed 7 days.
- Book the selected slot using `POST /invitees` with event type URI, UTC start time and candidate invitee details.
- Read scheduled event/invitee details for reconciliation using `scheduled_events:read`.
- Create a user-scope webhook subscription for `invitee.created` and `invitee.canceled` for the connected evaluator. Do not assume an evaluator token can create organization-scope subscriptions; that requires an organization admin/owner.
- Store Calendly `cancel_url` and `reschedule_url` returned for the invitee where available.

### 9.5 Existing Doxa endpoints: reuse and extend

Keep the existing endpoints and responsibilities:
- `GET /api/v1/interviews`
- `POST /api/v1/interviews`
- `PATCH /api/v1/interviews/{id}/reschedule`
- `POST /api/v1/evaluators/unavailability`
- `GET /api/v1/availability/slots`
- `POST /api/v1/ai-tools/scheduling/propose`
- `POST /api/v1/ai-tools/scheduling/commit`
- Candidate magic-link `GET`, `select-slot` and `request-reschedule` endpoints.

Add:
- `GET /api/v1/integrations/calendly/authorize`
- `GET /api/v1/integrations/calendly/callback`
- `GET /api/v1/integrations/calendly/status`
- `DELETE /api/v1/integrations/calendly/connection`
- `GET /api/v1/integrations/calendly/event-types` (connected evaluator's event types, sanitized)
- `POST /api/v1/webhooks/calendly` (public callback protected by signature verification; no Doxa user JWT)

Extend `GET /api/v1/availability/slots` to query Calendly availability for connected evaluators and intersect it with Doxa's own constraints. If no Calendly connection exists, use the existing Doxa availability mechanism as a fallback and clearly label the source.

### 9.6 Slot calculation and booking consistency

Backend is the only component allowed to call Calendly. For every requested time range:
1. Resolve Doxa evaluator assignments and the mapped Calendly event type.
2. Retrieve Calendly bookable times.
3. Intersect them with Doxa's existing interviews, evaluator assignment/skills, Doxa unavailability and interview duration.
4. Return only 3--5 anonymized candidate-facing slots; never return an evaluator's full calendar or provider tokens.
5. Recheck the selected slot immediately before booking.
6. Create the Calendly invitee, then persist the provider URIs and confirmed Doxa interview state transactionally as far as possible.
7. Handle distributed failure: if Calendly booking succeeds but Doxa persistence fails, record/reconcile the orphan booking and attempt safe compensation (cancel provider booking when appropriate); do not report success until Doxa has a consistent record.
8. Use a local booking-attempt ID/idempotency guard to prevent duplicate bookings from retries or double clicks.

Calendly and PostgreSQL cannot participate in one shared ACID transaction. Implement explicit reconciliation and failure states rather than claiming an atomic cross-system transaction.

### 9.7 Webhook processing

`POST /api/v1/webhooks/calendly`:
- Capture raw request bytes before JSON parsing.
- Verify `Calendly-Webhook-Signature` using HMAC-SHA256 and the OAuth app's webhook signing key.
- Reject invalid signatures.
- Process `invitee.created` and `invitee.canceled` idempotently.
- Map the provider event/invitee URI to an existing Doxa interview.
- Update Doxa status and timestamps; notify Internal Evaluator, Recruiter and Candidate as appropriate.
- Acknowledge promptly with 2xx after safely recording the event; process heavy work asynchronously.
- Do not trust webhook payload fields as authorization instructions.
- Support retries and out-of-order delivery; fetch the current provider resource when event ordering is uncertain.

### 9.8 RBAC

- Only `OPERATIONAL_EVALUATOR` can connect/disconnect their own Calendly account and view its connection status.
- `INTERNAL_EVALUATOR` can request availability and coordinate interviews through Doxa, but cannot read or manage another evaluator's OAuth credentials.
- `RECRUITER` remains read-only for interview progress.
- `MANAGER`, `DRH` and `CANDIDATE` cannot connect an evaluator's Calendly account.
- Candidate sees only anonymized Doxa-provided slots and their own interview details.
- Agentic AI has no Calendly credentials and calls only Doxa Backend tools under the user's JWT.

### 9.9 Failure and fallback behavior

Handle disconnected/revoked accounts, expired tokens, missing scopes, Calendly rate limits (429), provider downtime/timeouts, unavailable event types, slot taken between read and booking, invalid webhook signatures, duplicate/out-of-order webhooks and provider/Doxa state mismatch.

If Calendly is unavailable, do not fabricate slots. Use the existing Doxa availability mechanism only if it has trustworthy data; otherwise show that scheduling is temporarily unavailable and ask the Internal Evaluator to reconnect or retry.

### 9.10 Definition of Done

- [ ] OAuth connect/callback works in Calendly Sandbox with PKCE and state validation.
- [ ] Tokens are encrypted and never exposed to FE/AI/logs.
- [ ] Refresh token rotation overwrites the old refresh token on every successful refresh.
- [ ] Evaluator event types are mapped to Doxa interview types/durations.
- [ ] Availability is intersected with Doxa conflicts and RBAC before being returned.
- [ ] Candidate sees 3--5 anonymized slots, not provider calendars.
- [ ] A selected slot creates a Calendly invitee and a matching Doxa interview.
- [ ] Duplicate clicks/webhook retries do not create duplicate interviews.
- [ ] Webhook signatures are verified against raw request bytes.
- [ ] Disconnect/revocation and provider outage have visible fallback/error states.
- [ ] Existing scheduling still works for evaluators without Calendly, using explicitly configured Doxa availability.

