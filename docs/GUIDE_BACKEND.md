# Guide du Backend

Le Backend est une API FastAPI asynchrone. C'est le composant qui détient les règles métier, les autorisations, les scores, l'audit et les écritures en base. Le Frontend, le service IA, les emails et Calendly passent tous par lui.

- Code : `backend/app`
- Contrat de référence : [backend/docs/CONTRACT.md](../backend/docs/CONTRACT.md)
- Spécification d'origine : [docs/PRD_BACKEND.md](PRD_BACKEND.md)
- Tests : `backend/tests`

## 1. Stack et organisation

| Élément | Choix |
|---|---|
| Framework | FastAPI, OpenAPI sur `/docs` |
| ORM / base | SQLAlchemy async, PostgreSQL 16 + `pgvector`, migrations Alembic |
| Auth | JWT HS256, mots de passe bcrypt |
| Validation | Pydantic v2 |
| Emails | SMTP (Mailpit en local) |
| Intégration externe | API Calendly v2 (OAuth 2.1 + PKCE, webhooks signés) |

```text
backend/app/
├── main.py                 # application, CORS, /health
├── api/v1/
│   ├── routes.py           # agrégateur : 46 routes métier + 6 routes Calendly
│   └── routers/            # auth, requests, offers, applications, candidate,
│                           # interviews, evaluations, system, ai_tools, calendly
├── core/                   # config, enums, erreurs, sécurité
├── db/                     # engine et session SQLAlchemy
├── models/tables.py        # 16 tables
├── schemas/                # contrats Pydantic d'entrée/sortie
├── services/               # audit, notifications, RBAC, calendly, scheduling
└── scripts/                # scripts d'exploitation/inspection
backend/alembic/versions/   # 0001_initial_schema, 0002_calendly_integration
```

Le routeur est monté sous `/api/v1`. Chaque route déclare son schéma de réponse et, pour les routes protégées, une dépendance d'authentification et/ou de rôle.

## 2. Configuration

Les réglages sont lus dans `backend/.env` via `app/core/config.py`.

| Variable | Rôle | Remarque |
|---|---|---|
| `DATABASE_URL` | Connexion PostgreSQL async | `postgresql+psycopg://...` |
| `JWT_SECRET` | Signature des JWT et des jetons de confirmation IA | Minimum 32 caractères, **identique côté IA** |
| `JWT_EXPIRE_MINUTES` | Durée du JWT utilisateur | 1440 par défaut |
| `MAGIC_LINK_SECRET` | Signature HMAC des liens candidat | Minimum 32 caractères |
| `FRONTEND_URL` | Base des liens envoyés par email | `http://localhost:5173` en local |
| `CORS_ORIGINS` | Origines autorisées | Liste JSON |
| `DIVERGENCE_THRESHOLD` | Seuil d'écart de notes déclenchant une divergence | 4.0 sur 20 par défaut |
| `STRICT_FULL_GRID` | Exige que tous les critères soient notés | `true` par défaut |
| `RETENTION_DAYS` | Durée de conservation | 365 jours |
| `EMBEDDING_DIM` | Dimension attendue des vecteurs | 1536, aligné avec l'IA |
| `AI_CONFIRMATION_TTL_MINUTES` | Validité du jeton de confirmation IA | 15 minutes |
| `STORAGE_DIR` | Stockage local des imports de CV et du seed | `/data/documents` en Docker |
| `AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `DOCUMENTS_BUCKET` | Stockage objet S3-compatible privé des documents candidats | Requis pour l'upload API ; sans valeurs, l'upload répond `503 STORAGE_UNAVAILABLE` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` | Envoi des emails | Mailpit en local |
| `CALENDLY_*` | OAuth, webhook, chiffrement des jetons | Optionnel ; voir section 9 |

Aucun secret ne doit être commité. Les valeurs de développement fournies dans Docker Compose ne conviennent pas à un déploiement partagé.

## 3. Modèle de données

Les 16 tables sont définies dans `app/models/tables.py` :

| Domaine | Tables | Rôle |
|---|---|---|
| Identités | `users` | Comptes internes, rôles, département, compétences, statut actif |
| Besoin | `recruitment_requests` | Demande du Manager, champs métier, critères proposés, statut, commentaire DRH |
| Offre | `job_offers`, `job_offer_versions` | Offre, recruteur assigné, version courante, stratégie, gel de grille, clôture |
| Grille | `evaluation_criteria` | Critères de l'offre : libellé, catégorie, poids, note maximale |
| Candidat | `candidates`, `applications` | Identité du candidat, candidature par offre, statut, motifs, votes, rétention |
| Documents | `documents`, `document_chunks` | Fichiers, texte extrait, morceaux indexés avec vecteur `pgvector` |
| Entretiens | `availability_slots`, `interviews`, `evaluations`, `evaluation_scores` | Disponibilités/indisponibilités, entretiens, affectations-évaluations, notes par critère |
| Support | `notifications`, `audit_logs`, `calendar_integrations` | Notifications utilisateur, journal d'audit, connexions Calendly chiffrées |

Points structurants :

- **Versionnement de l'offre** : `job_offer_versions` conserve chaque version ; entretiens et évaluations référencent la version d'offre utilisée. Chaque modification d'offre crée une version (`v1.0`, `v1.1`, ...).
- **Grille figée** : les critères appartiennent à l'offre, pas à une version. L'approbation de la demande crée l'offre avec `grid_validated_by`, `grid_frozen_at` et les critères proposés. La grille est ensuite immuable (`GRID_LOCKED`).
- **Candidature** : centralise l'état du parcours, les avis (`manager_stance`, `manager_opinion`), les votes DRH/Manager, l'issue finale et l'échéance `retention_expires_at`.
- **Évaluation** : une ligne `evaluations` par évaluateur et par entretien, avec statut et recommandation ; les notes détaillées sont dans `evaluation_scores`.
- **Documents** : les uploads de l'API candidat stockent le contenu binaire dans un bucket S3-compatible privé (Neon Object Storage) ; les imports locaux utilisent `STORAGE_DIR`. Le texte extrait et les chunks sont en base. La purge supprime les objets stockés puis efface chemins, textes et vecteurs.

Les migrations Alembic créent le schéma initial puis l'intégration Calendly. En Docker, `backend/Dockerfile` applique `alembic upgrade head` avant de démarrer Uvicorn.

## 4. Workflow et règles métier

### 4.1 Demande de recrutement

Statuts : `DRAFT → SUBMITTED → APPROVED | NEEDS_CLARIFICATION | REFUSED`.

- Le Manager crée ou modifie une demande uniquement aux statuts `DRAFT` ou `NEEDS_CLARIFICATION`.
- Les poids des critères proposés doivent totaliser **100** (validation Pydantic).
- La DRH revue une demande `SUBMITTED`. Une décision `NEEDS_CLARIFICATION` ou `REFUSED` exige un commentaire.
- En cas d'`APPROVED`, le Backend choisit un recruteur actif (fourni ou premier disponible), crée l'offre en `DRAFT`, la version `v1.0` (gelée) à partir de la demande, copie les critères, fige la grille et notifie recruteur et manager.
- Manager et DRH reçoivent des notifications ; l'action est auditée.

### 4.2 Offre, version et stratégie

Statuts de l'offre : `DRAFT → STRATEGY_PENDING → OPEN → CLOSED`.

- Le Recruteur crée de nouvelles versions tant que l'offre n'est pas clôturée. Une version est `is_frozen` si l'offre est déjà `OPEN`.
- La stratégie (`channels`, `notes`) est proposée par le Recruteur propriétaire de l'offre ; l'offre passe en `STRATEGY_PENDING`.
- La DRH approuve ou rejette la stratégie (motif obligatoire au rejet). L'approbation passe l'offre en `OPEN` ; un rejet laisse le recruteur corriger.
- La clôture est réservée au Recruteur propriétaire, avec motif obligatoire. Elle passe l'offre en `CLOSED` et révoque de fait l'accès des évaluateurs opérationnels (`OFFER_CLOSED_ACCESS_REVOKED`) ; elle est auditée et notifiée.

### 4.3 Candidatures et présélection

Statuts : `RECEIVED`, `PRESELECTED`, `REJECTED`, `INTERVIEW_SCHEDULED`, `EVALUATED`, `COMPLEMENT_REQUESTED`, `FINAL_SELECTED`, `FINAL_NOT_SELECTED`.

- Le Recruteur ne voit que les candidatures de ses offres ; le Manager voit celles de son département, mais pas les candidatures encore `RECEIVED`.
- La présélection ou le rejet exige un motif ; un rejet est donc toujours justifié et audité.
- Le Manager peut donner un avis via `manager-opinion` avec une position (`FAVORABLE`, `RESERVED`, `UNFAVORABLE`).
- Un document peut être téléchargé ou consulté en texte selon les mêmes règles de ressource que la candidature.

### 4.4 Entretiens et disponibilités

Statuts d'entretien : `PROPOSED`, `CONFIRMED`, `RESCHEDULE_REQUESTED`, `CANCELLED_EVALUATOR`, `RESCHEDULED`, `COMPLETED`.

- Seul l'**Évaluateur interne** crée, planifie ou reprogramme un entretien et affecte des évaluateurs.
- Un entretien proposé contient 3 à 5 créneaux. Le candidat en choisit un via son lien magique : le Backend verrouille la ligne, vérifie les conflits avec les autres entretiens `CONFIRMED` des mêmes évaluateurs et refuse en `409 SLOT_UNAVAILABLE` si nécessaire.
- L'Évaluateur opérationnel déclare ses indisponibilités (la route accepte aussi un recruteur ou un évaluateur interne pour le compte d'un évaluateur). Tout entretien `PROPOSED` ou `CONFIRMED` de cet évaluateur qui chevauche la plage est passé en `CANCELLED_EVALUATOR`, le planificateur est notifié et le candidat reçoit un email. La planification et la reprogrammation restent interdites à l'Évaluateur opérationnel.
- Le candidat peut demander une reprogrammation avec une contrainte ; l'entretien passe en `RESCHEDULE_REQUESTED` et l'Évaluateur interne est notifié.
- Si un évaluateur assigné a connecté Calendly, la confirmation du candidat peut créer l'événement Calendly et stocker les URI de l'événement, de l'invité et les liens d'annulation/reprogrammation.

### 4.5 Évaluations, classement et divergence

- Un évaluateur affecté soumet son évaluation via `PUT /interviews/{id}/evaluation` avec une note par critère de la grille.
- Chaque note est vérifiée par rapport à `max_score` ; une note hors bornes renvoie `SCORE_OUT_OF_RANGE`. En mode grille complète, tous les critères doivent être renseignés (`INCOMPLETE_GRID`).
- Calcul Backend, strictement déterministe :
  - pour chaque évaluation : `note/20 = (Σ (score_critère / max_score) × poids) / 100 × 20`, arrondi à 2 décimales ;
  - score officiel de la candidature : moyenne des notes des évaluations `SUBMITTED`, arrondie à 2 décimales ;
  - classement : tri décroissant sur le score officiel.
- La divergence est déclenchée si au moins une condition est vraie :
  - écart entre notes des évaluateurs ≥ `DIVERGENCE_THRESHOLD` ;
  - au moins un avis positif (`YES`/`STRONG_YES`) et un avis `NO` ;
  - avis évaluateur positif et position Manager `UNFAVORABLE`.
- Les raisons sont renvoyées dans `divergence_reasons` ; l'IA peut les commenter mais ne les recalcule pas.

### 4.6 Décision finale

- Le Recruteur transmet une candidature évaluée à la DRH (`transmit-to-drh`), ce qui notifie la DRH.
- La DRH et le Manager votent (`APPROVE`, `REJECT`, `REQUEST_COMPLEMENT`) avec commentaire. Le Backend enregistre les votes et calcule l'issue finale (`SELECTED`, `NOT_SELECTED`, `COMPLEMENT`).
- Le statut de la candidature est mis à jour et le candidat est notifié par email avec l'issue et son lien magique.
- Les actions sont auditées.

## 5. Surface API

Base : `/api/v1`. Convention : timestamps avec fuseau, identifiants UUID sauf `slot_id` (chaîne). Les listes paginées renvoient `{items, total, page, size}`. Les erreurs renvoient `{"detail": "...", "code": "..."}`.

| Domaine | Routes principales | Rôles typiques |
|---|---|---|
| Auth | `POST /auth/login`, `GET /auth/me`, `GET /users` | Tous / authentifié |
| Demandes | `GET/POST /requests`, `GET/PATCH /requests/{id}`, `POST /requests/{id}/review` | Manager ; revue DRH |
| Offres | `GET /offers`, `GET /offers/{id}`, `POST /offers/{id}/versions`, `POST /offers/{id}/strategy`, `POST /offers/{id}/strategy/review`, `POST /offers/{id}/close` | Recruteur ; validation DRH |
| Grille | `GET /offers/{id}/grid` | Selon accès à l'offre |
| Candidatures | `GET /offers/{id}/applications`, `GET /applications`, `GET /applications/{id}`, `POST /applications/{id}/preselect`, `POST /applications/{id}/manager-opinion` | Recruteur, Manager, DRH selon portée |
| Documents | `GET /documents/{id}/download`, `GET /documents/{id}/text` | Selon accès à la candidature |
| Espace candidat | `GET /candidate/magic/{token}`, `POST .../select-slot`, `POST .../request-reschedule` | Jeton magique, sans JWT |
| Entretiens | `GET /interviews`, `GET /interviews/{id}`, `POST /interviews`, `PATCH /interviews/{id}/reschedule` | Évaluateur interne ; lecture selon périmètre |
| Disponibilités | `GET /availability/slots`, `POST /evaluators/unavailability` | Interne / évaluateur opérationnel |
| Évaluations | `PUT /interviews/{id}/evaluation`, `GET /applications/{id}/evaluations`, `GET /offers/{id}/ranking` | Évaluateurs, DRH, Manager, Recruteur |
| Décision | `POST /applications/{id}/transmit-to-drh`, `POST /applications/{id}/final-decision/vote` | Recruteur, DRH, Manager |
| Système | `GET /audit-logs`, `GET /notifications`, `PATCH /notifications/{id}/read`, `POST /admin/retention/purge` | DRH/ADMIN et portées associées |
| Outils IA | `POST /ai-tools/chunks/upsert`, `POST /ai-tools/rag/search`, `POST /ai-tools/scheduling/propose`, `POST /ai-tools/scheduling/commit`, `POST /ai-tools/interviews/{id}/suggested-questions` | Rôles contrôlés |
| Calendly | `GET /integrations/calendly/authorize`, `GET .../callback`, `GET .../status`, `DELETE .../connection`, `GET .../event-types`, `POST /webhooks/calendly` | Évaluateurs / webhook signé |

Le contrat complet, y compris les codes d'erreur (`INVALID_STATE_TRANSITION`, `GRID_LOCKED`, `SLOT_UNAVAILABLE`, `CONFIRMATION_TOKEN_INVALID`, etc.), est dans [CONTRACT.md](../backend/docs/CONTRACT.md).

## 6. Sécurité et contrôle d'accès

### Authentification

- `POST /auth/login` vérifie l'email et le mot de passe (bcrypt) d'un utilisateur actif et renvoie un JWT HS256 contenant `sub`, `role`, `department`, `iat`, `exp`.
- `get_current_user` décode le jeton, recharge l'utilisateur et refuse un compte inexistant ou désactivé.
- `require_roles(...)` protège les routes par rôle.

### Contrôle par ressource

`app/services/rbac.py` complète le contrôle de rôle :

- **DRH/ADMIN** : accès large ; **Évaluateur interne** : lecture des offres et candidatures nécessaire à la planification.
- **Recruteur** : uniquement ses offres et candidatures.
- **Manager** : offres et candidatures de son département, jamais les candidatures `RECEIVED`.
- **Évaluateur opérationnel** : uniquement les candidatures/offres pour lesquelles il est affecté et dont l'offre n'est pas `CLOSED`.
- Une candidature purgée renvoie `410 RESOURCE_PURGED`.

### Lien magique candidat

- Jeton = payload base64url (`cid`, `aid`, `exp`) + signature HMAC-SHA256 avec `MAGIC_LINK_SECRET`.
- Aucun stockage en clair ; vérification à chaque requête, contrôle de cohérence candidat/candidature, refus des candidatures purgées et des offres clôturées.
- Le candidat ne reçoit qu'un statut simplifié (`RECEIVED`, `IN_PROGRESS`, `NOT_RETAINED`, `SELECTED`) et aucune donnée d'autre candidat.

### Jeton de confirmation IA

- `POST /ai-tools/scheduling/propose` renvoie un JWT court (`purpose=ai_scheduling_commit`, `uid`, `aids`, `jti`, `exp`) signé avec `JWT_SECRET`.
- `POST /ai-tools/scheduling/commit` exige ce jeton, vérifie qu'il appartient à l'utilisateur, que le `jti` n'a pas déjà été consommé (recherche dans l'audit) et que l'utilisateur est bien `INTERNAL_EVALUATOR`. Le commit crée les entretiens, les affectations, les notifications, l'audit et envoie les emails candidat.

### Chiffrement Calendly

Les jetons OAuth sont chiffrés en base avec Fernet. La clé est dérivée de `CALENDLY_TOKEN_ENCRYPTION_KEY` ou, à défaut, de `JWT_SECRET`. Le state OAuth est un JWT court contenant le verifier PKCE chiffré.

## 7. Services transverses

### Audit

`write_audit_log` enregistre acteur, rôle, action, entité, offre/candidature, version d'offre, motif et métadonnées. Les acteurs peuvent consulter l'audit selon leur périmètre : DRH/ADMIN global, Recruteur ses offres, Manager ses demandes/offres, Évaluateur interne ses propres actions. Il sert aussi de journal de non-réutilisation des jetons de confirmation IA.

### Notifications et emails

- `notifications` est alimenté à chaque événement métier (revue de demande, création d'offre, stratégie, présélection, affectation, confirmation candidat, transmission, décision).
- `send_candidate_email` envoie les emails transactionnels (lien de choix de créneau, décision finale) via SMTP. En local, Mailpit les capture.

### Rétention

- Les candidatures évaluées reçoivent une échéance `retention_expires_at`.
- `POST /admin/retention/purge` (DRH ou ADMIN) recherche les candidatures échues non purgées, supprime les chunks, efface les métadonnées et textes des documents, marque documents et candidatures comme purgés, anonymise le candidat et journalise `RETENTION_PURGE`.
- La purge n'est pas planifiée automatiquement : c'est un déclencheur d'exploitation.

### Calcul des disponibilités

`app/services/scheduling.py::compute_free_slots` :

1. charge les indisponibilités Doxa et les entretiens `PROPOSED`/`CONFIRMED` des évaluateurs ;
2. si un évaluateur a Calendly connecté, récupère ses disponibilités et intersecte les fenêtres entre évaluateurs, en retirant les blocages Doxa ;
3. en l'absence de Calendly ou en cas d'erreur fournisseur, se replie sur les plages de disponibilité explicites Doxa, ou par défaut sur les jours ouvrés 09h–17h UTC ;
4. renvoie jusqu'à `limit` créneaux de la durée demandée avec leur source (`CALENDLY` ou `DOXA`).

## 8. Outils IA côté Backend

- `POST /ai-tools/chunks/upsert` : remplace les chunks d'un document. Réservé à RECRUTEUR (son offre), DRH, ADMIN. Vérifie que les vecteurs ont la bonne dimension et que document/candidature ne sont pas purgés.
- `POST /ai-tools/rag/search` : recherche par distance cosinus dans `pgvector`, uniquement sur les offres `OPEN` et les documents non purgés. Le périmètre est filtré selon le rôle : recruteur (ses offres), manager (son département), évaluateur opérationnel (candidatures où il est affecté), DRH/ADMIN/Évaluateur interne (global).
- `POST /ai-tools/scheduling/propose` : réservé à l'Évaluateur interne. Sélectionne les évaluateurs opérationnels dont les compétences couvrent les compétences requises (à défaut les deux premiers), calcule les créneaux et renvoie propositions + jeton de confirmation.
- `POST /ai-tools/scheduling/commit` : crée les entretiens à partir de propositions confirmées, avec anti-rejeu par `jti`.
- `POST /ai-tools/interviews/{id}/suggested-questions` : persiste les questions proposées par l'IA sur l'évaluation de l'évaluateur appelant.

## 9. Intégration Calendly

Six routes dans `routers/calendly.py` :

- `GET /integrations/calendly/authorize` construit l'URL d'autorisation OAuth 2.1 avec PKCE et state signé.
- `GET /integrations/calendly/callback` échange le code contre des jetons, les chiffre et enregistre `calendar_integrations`.
- `GET /integrations/calendly/status` expose l'état de connexion (`CONNECTED`, `REAUTH_REQUIRED`, `ERROR`, ...).
- `DELETE /integrations/calendly/connection` déconnecte et efface les jetons.
- `GET /integrations/calendly/event-types` récupère types d'événements etURI de planification.
- `POST /webhooks/calendly` reçoit les événements Calendly après vérification de signature, journalise et met à jour l'état des entretiens.

Cette intégration est optionnelle : sans clés Calendly, le reste du système fonctionne avec les disponibilités Doxa. Les erreurs fournisseur remontent en `PROVIDER_UNAVAILABLE` (503) ou `PROVIDER_RATE_LIMITED` (429) ; le calcul de créneaux, lui, se replie silencieusement sur Doxa.

## 10. Tests et exploitation

```powershell
cd backend
$env:TEST_DATABASE_URL = "postgresql+psycopg://doxa:doxa_dev_password@localhost:5432/doxa_test"
.\.venv\Scripts\python.exe -c "import asyncio, pytest, sys; asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); sys.exit(pytest.main(['-q']))"
```

- `test_contract.py` : contrat, rôles, erreurs.
- `test_document_storage.py` : validation PDF/DOCX, client S3 et stockage des documents.
- `test_workflow_and_security.py` : étapes principales, RBAC, HITL/confirmations, calendrier, purge.
- `test_schema.py`, `test_health.py` : schéma et santé (nécessitent PostgreSQL/pgvector et les variables de test).
- `conftest.py` prépare une base `doxa_test` et un client HTTP de test.

En local : `http://localhost:8000/health` vérifie la connexion SQL. En Docker, les migrations sont appliquées automatiquement au démarrage.

## 11. Limites et points d'attention

- **Une seule source de vérité** : ne jamais dupliquer un calcul de score ou une règle d'accès dans l'IA ou le Frontend.
- **Grille globale à l'offre** : les critères ne sont pas versionnés par version d'offre ; figés à l'approbation, ils restent communs aux versions suivantes.
- **Sécurité des secrets** : `JWT_SECRET` est aussi utilisé pour les jetons de confirmation IA et, sans clé dédiée, pour le chiffrement Calendly. En production, fournissez des secrets distincts et robustes.
- **Purge manuelle** : aucun ordonnanceur n'appelle la purge ; prévoyez un cron ou une tâche planifiée.
- **Notifications in-app** : stockées en base et exposées par API, sans WebSocket ni push temps réel.
- **Limites Calendly** : les webhooks et OAuth dépendent d'une application Calendly configurée et d'une URL publique accessible ; en local, seules les parties Doxa sont pleinement testables.
- **Stockage des documents** : l'upload candidat dépend d'un bucket S3-compatible configuré (`AWS_*`, `DOCUMENTS_BUCKET`) ; sans credentials, il répond `503 STORAGE_UNAVAILABLE`. Le volume local (`/data/documents`) reste utilisé par les scripts d'import et le seed.
