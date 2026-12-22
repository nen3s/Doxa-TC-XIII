# Guide du Frontend

Le Frontend est une application React monopage (SPA) qui expose cinq espaces internes protégés par JWT et une page candidat mobile-first accessible par lien magique. Il consomme l'API Backend (`/api/v1`) et, pour l'assistant, le service IA (`/ai/*`).

- Code : `frontend/src`
- Contexte d'origine : [frontend/CONTEXT.md](../frontend/CONTEXT.md)
- Spécification : [docs/PRD_FRONTEND.md](PRD_FRONTEND.md), [docs/PRD_UI_UX.md](PRD_UI_UX.md)
- Lancement local : [frontend/README.md](../frontend/README.md)

## 1. Stack et structure

| Élément | Choix |
|---|---|
| UI | React 19, TypeScript, Vite, Tailwind CSS v4, composants shadcn/base-ui |
| Données serveur | TanStack Query v5 |
| Formulaires | React Hook Form + Zod |
| Navigation | React Router v7 |
| Icônes | lucide-react |
| Qualité | oxlint, build TypeScript, tests Node (`node --test`) |
| Production | build Vite servi par Nginx, fallback SPA pour `/c/:token` |

```text
frontend/src/
├── api/           # client HTTP, types, endpoints par domaine, mocks
├── auth/          # AuthContext, ProtectedRoute, LoginPage, constantes de rôles
├── components/    # AppShell, StateViews, StatusBadge, Stepper9, DataTable, ui/*
├── features/
│   ├── manager/       # besoin, grille proposée, avis et vote final
│   ├── drh/           # revue des demandes, stratégies, classement, audit, purge
│   ├── recruiter/     # portefeuille d'offres, versions, stratégie, présélection, clôture
│   ├── internal-eval/ # calendrier, affectations, reprogrammation
│   ├── op-eval/       # mes entretiens, grille figée, questions, indisponibilité
│   ├── candidate/     # espace /c/:token
│   └── ai-assistant/  # drawer IA, citations, carte de confirmation HITL
├── hooks/         # useNotifications, etc.
├── lib/           # utilitaires (cn)
└── routes/        # AppRoutes
frontend/tests/    # client.test.mjs
```

## 2. Configuration et démarrage

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
npm run lint
npm run build
npm test
```

Variables `VITE_*` (fichier `.env` non commité) :

| Variable | Effet | Défaut |
|---|---|---|
| `VITE_API_URL` | Base de l'API Backend | `http://localhost:8000/api/v1` |
| `VITE_AI_URL` | Base du service IA | `http://localhost:8001` |
| `VITE_DEMO_MODE` | Affiche les boutons de connexion de démonstration | activé sauf `"false"` |
| `VITE_USE_MOCKS` | Bascule les clients API en mode mock | `false` |

En Docker, ces valeurs sont injectées comme arguments de build (donc figées dans le bundle Nginx) ; `VITE_API_URL` pointe vers `http://localhost:8000/api/v1` et `VITE_AI_URL` vers `http://localhost:8001`, ce qui suppose que le navigateur peut joindre ces ports.

## 3. Routage et authentification

### Routes

| Route | Espace | Protection |
|---|---|---|
| `/login` | Connexion | Public |
| `/c/:token` | Candidat | Jeton dans l'URL, aucun JWT |
| `/manager/*` | Manager | JWT + rôle `MANAGER` |
| `/drh/*` | DRH | JWT + rôle `DRH` |
| `/recruiter/*` | Recruteur | JWT + rôle `RECRUITER` |
| `/coordinator/*` | Évaluateur interne | JWT + rôle `INTERNAL_EVALUATOR` |
| `/evaluator/*` | Évaluateur opérationnel | JWT + rôle `OPERATIONAL_EVALUATOR` |
| `/403` | Accès refusé | Affiche un retour vers l'espace du rôle |
| `/410` | Lien expiré / données purgées | Page d'information |
| `/` et `*` | Redirection | Vers l'espace du rôle ou `/login` |

Les onglets internes sont gérés par état local ou paramètre `?tab=`, pas par des routes imbriquées distinctes.

### Authentification

`AuthContext` :

- stocke le JWT dans `sessionStorage` sous `doxa_token` (effacé à la fermeture de l'onglet) ;
- au démarrage, si un jeton réel existe, appelle `GET /auth/me` pour restaurer l'utilisateur ;
- `login(email, password)` appelle `POST /auth/login`, enregistre `access_token` et renvoie l'utilisateur ;
- `loginDemo(role)` écrit un faux jeton `mock:<ROLE>` et fabrique un utilisateur local, sans appel réseau ;
- `logout` efface le jeton.

`ProtectedRoute` vérifie le chargement, l'absence d'utilisateur (redirection `/login`) et le rôle autorisé (redirection `/403`). Le routage par rôle est une protection d'interface : la véritable autorisation reste celle du Backend.

Le client HTTP (`api/client.ts`) ajoute `Authorization: Bearer <token>` à chaque requête. Une réponse `401` hors route de login efface le jeton et redirige vers `/login`, sauf sur `/c/*`.

## 4. Couche API et mode démo

Le dossier `api/` sépare :

- `client.ts` : `createClient`, `ApiError(status, message, code)`, `withQuery`, `USE_MOCKS`, `DEMO_MODE` ;
- `types.ts` et `enums.ts` : types TypeScript du contrat ;
- `auth.ts`, `requests.ts`, `offers.ts`, `applications.ts`, `interviews.ts`, `evaluations.ts`, `decisions.ts`, `candidate.ts`, `audit.ts`, `notifications.ts`, `ai.ts` : fonctions par domaine.

Deux modes de démonstration existent, à ne pas confondre :

1. **`VITE_USE_MOCKS=true`** : la plupart des fonctions API renvoient des données locales en mémoire ; la connexion accepte n'importe quel email avec un mot de passe non vide et déduit un rôle du préfixe de l'email.
2. **Jeton `mock:<ROLE>`** (boutons de connexion démo quand `VITE_DEMO_MODE` est actif) : les fonctions qui testent le préfixe `mock:` basculent aussi en données locales ; l'assistant IA renvoie des réponses simulées.

Même quand `VITE_USE_MOCKS=false`, les boutons de démonstration restent visibles si `VITE_DEMO_MODE` n'est pas explicitement désactivé. En déploiement, pensez à définir `VITE_DEMO_MODE=false`.

Le mode mock ne reproduit pas toutes les règles (RBAC, transitions, audit). Il sert à démontrer l'interface sans infrastructure.

## 5. Les espaces

### 5.1 Manager (`/manager`)

- **Demandes** : liste, création et modification via l'API réelle (`/requests`), avec formulaire Zod (poids de la grille totalisant 100). Brouillon ou soumission directe.
- **Suivi** : statuts de demande, précisions demandées, décisions DRH.
- **Validation finale** : liste de finalistes et votes affichés à partir d'une liste locale de démonstration (`INITIAL_FINALISTS`), avec un état local ; l'action de vote n'est pas reliée au Backend dans cet écran.
- **Assistant IA** : drawer accessible depuis la barre supérieure.

### 5.2 DRH (`/drh`)

- **Demandes** : liste réelle, revue (`APPROVED`, `NEEDS_CLARIFICATION`, `REFUSED`) via `/requests/{id}/review`, avec commentaire obligatoire et rechargement de la liste.
- **Stratégies** : liste de démonstration locale (`INITIAL_STRATEGIES`), validation/rejet simulés localement. L'écran n'utilise pas encore `/offers/{id}/strategy/review`.
- **Classement et décision** : appelle `getRanking("off-1")`, identifiant fixe de démonstration, et vote via `/applications/{id}/final-decision/vote` en mode réel. Le classement réel nécessite donc une offre dont l'UUID est `off-1`, ce qui n'existe pas en base ; c'est un point à corriger pour un usage réel.
- **Audit** : liste réelle via `/audit-logs`.
- **Rétention** : bouton de purge via `/admin/retention/purge` en mode réel.

### 5.3 Recruteur (`/recruiter`)

- **Portefeuille** : offres réelles via `/offers`.
- **Offre** : création de versions via `/offers/{id}/versions`, soumission de stratégie via `/offers/{id}/strategy`, clôture via `/offers/{id}/close`.
- **Présélection** : candidatures via `/offers/{id}/applications` et décision via `/applications/{id}/preselect` avec motif.
- **Limites de démonstration** : l'offre sélectionnée par défaut est `off-1` ; certains contenus (aperçu CV, extraits RAG, compteurs « 32 / 8 / 6 », pourcentages) proviennent de champs de mock ou de valeurs fixes. En mode réel, les champs absents du contrat Backend ne sont pas fournis.
- **Transmission** : `transmitToDrh` est branché sur `/applications/{id}/transmit-to-drh`.

### 5.4 Évaluateur interne (`/coordinator`)

- **Calendrier** : entretiens réels via `/interviews` ; reprogrammation via `/interviews/{id}/reschedule` en mode réel.
- **Matrice et affectations** : liste d'évaluateurs (`EVALUATORS`), compétences (`MATRIX_SKILLS`), compléments et affectations initiales locales.
- **Planification manuelle** : appelle `createInterview`, mais le payload envoyé par `api/interviews.ts` (`start_at`, `end_at`, `assignments`) ne correspond pas au contrat Backend actuel (`proposed_slots` de 3 à 5 créneaux, `evaluator_assignments`). La reprogrammation envoie aussi un créneau unique au lieu d'une liste de créneaux. C'est à aligner avant usage réel.
- **Assistant IA** : c'est le rôle pour lequel l'assistant peut proposer une planification/reprogrammation.

### 5.5 Évaluateur opérationnel (`/evaluator`)

- **Entretiens** : liste réelle via `/interviews`.
- **Questions IA** : l'écran lit les évaluations de la candidature fixe `app-1` (`listApplicationEvaluations("app-1")`).
- **Notation** : la grille affichée (`FROZEN_CRITERIA`, identifiants `c1`, `c2`), les scores initiaux et l'entretien cible `int-1` sont des données de démonstration. L'appel `PUT /interviews/int-1/evaluation` envoie des identifiants de critères non UUID et n'inclut pas `submit: true`, alors que le Backend attend les vrais identifiants de critères et le drapeau de soumission pour compter l'évaluation dans le classement.
- **Indisponibilité** : `markMyUnavailability` envoie `evaluator_id: "me"`, valeur non UUID refusée par le schéma Backend.
- **Clôture** : un état local simule l'écran « Accès révoqué — Offre clôturée » ; le vrai refus vient du Backend (`403 OFFER_CLOSED_ACCESS_REVOKED`).

### 5.6 Candidat (`/c/:token`)

- Page mobile-first sans compte : chargement de l'espace via `/candidate/magic/{token}`, choix d'un créneau via `/candidate/magic/{token}/select-slot`, demande de reprogrammation via `/candidate/magic/{token}/request-reschedule`.
- Le jeton `demo-token` (ou `VITE_USE_MOCKS`) utilise un espace local de démonstration ; le jeton `expired` ou une réponse `410` affiche l'état expiré/purgé.
- **Écart de contrat à corriger** : le client (`api/candidate.ts`) et la page attendent `candidate_name`, `candidate_email` et un objet `interview` unique avec `confirmed_slot` et `instructions`. Le Backend renvoie `full_name`, une liste `interviews` par candidature et `candidate_instructions`. De plus, `select-slot` et `request-reschedule` exigent aussi `interview_id` côté Backend, que le client n'envoie pas. L'espace candidat réel nécessite donc une adaptation du client ou un mapping de réponse.

## 6. Assistant IA (drawer)

`features/ai-assistant/AiAssistantDrawer.tsx` est monté par `AppShell` pour tous les rôles internes, jamais pour le candidat.

- **En-tête** : identité Doxa, badge HITL, rôle courant.
- **Bandeau de transparence** : « Assistance IA — ne remplace pas la décision humaine ».
- **Prompts rapides par rôle** : présélection/RAG pour le Recruteur, planification pour l'Évaluateur interne, synthèse pour l'Évaluateur opérationnel, structuration pour le Manager, divergences pour la DRH.
- **Envoi** : `sendAiChat({session_id, message})` vers `POST {VITE_AI_URL}/ai/chat`, avec le JWT utilisateur. Le Frontend ne transmet pas `offer_id`.
- **Rendu** : message, citations cliquables avec section/extrait/avertissement, carte d'action proposée avec lignes avant/après.
- **Confirmation / annulation** : boutons qui appellent `/ai/actions/{id}/confirm` et `/ai/actions/{id}/cancel` ; après confirmation, toutes les requêtes TanStack sont invalidées pour rafraîchir les écrans.
- **Mode mock** : si `VITE_USE_MOCKS` ou jeton `mock:`, des réponses locales simulent RAG et reprogrammation. En mode réel, les erreurs Backend/LLM sont affichées dans le fil.

Limites actuelles de l'intégration :

- le chat n'expose pas encore les routes IA-A (`/ai/rag/search`, `/ai/draft-request`, `/ai/draft-offer`, `/ai/divergence-summary`) alors que les prompts rapides RAG et divergences les suggèrent ;
- `sessions` et actions HITL ne sont pas listées à la reconnexion ; une action non confirmée reste côté IA jusqu'à expiration ;
- pas de rendu Markdown riche, seulement du texte.

## 7. Composants et états d'interface

- `AppShell` : barre latérale de navigation par rôle, barre supérieure, profil, notifications (liste et compteur non lus via `/notifications`), bouton « Assistant IA », menu mobile. Si l'utilisateur est candidat, il rend simplement ses enfants sans navigation interne.
- `StateViews` : états `loading`, `empty`, `error`, `403`, `410`.
- `StatusBadge` : libellés et couleurs par statut ; `ROLE_LABELS`.
- `Stepper9`, `ScoreCard`, `DataTable`, `ConfirmModal` : éléments partagés.
- `components/ui/*` : primitives shadcn/base-ui (button, card, input, badge, etc.).
- `useNotifications` : interroge les notifications de l'utilisateur et permet de marquer comme lues.

Les écrans gèrent les états de chargement, d'erreur et les cas `403`/`410` du Backend. Les erreurs sont remontées via `ApiError` et affichées en bandeau ou dans un état dédié.

## 8. Tests et qualité

```powershell
npm run lint    # oxlint (6 avertissements connus, pas d'erreur)
npm run build   # tsc -b + vite build
npm test        # node --test tests/*.mjs
```

- `frontend/tests/client.test.mjs` couvre le client HTTP (construction d'URL, en-têtes, gestion d'erreur).
- Il n'y a pas encore de tests de composants ou de parcours end-to-end (pas de Vitest/Playwright).
- La CI exécute lint, build et test sous Node 22.

## 9. Limites et travaux d'alignement prioritaires

1. **Aligner les contrats réels** avant une démo connectée complète :
   - `api/candidate.ts` : mapper `full_name`/`interviews` et envoyer `interview_id`.
   - `api/interviews.ts` : envoyer `proposed_slots` + `evaluator_assignments` ; reprogrammation avec liste de créneaux ; indisponibilité avec un UUID valide.
   - Écran Évaluateur opérationnel : charger la vraie grille (`GET /offers/{id}/grid` ou depuis l'entretien), utiliser les vrais UUID de critères et envoyer `submit: true`.
   - DRH : remplacer l'offre fixe `off-1` par une offre sélectionnée et brancher la revue des stratégies.
   - Recruteur / Manager : retirer les valeurs et listes de démonstration des écrans connectés.
2. **Supprimer les IDs fixes** (`off-1`, `app-1`, `int-1`, `c1`, `eval-2`) des chemins réels ou les isoler strictement derrière le mode mock.
3. **Brancher l'assistant sur les routes IA-A** (RAG cité, brouillons, synthèse de divergences) ou retirer les prompts rapides qui ne correspondent pas encore à `/ai/chat`.
4. **Tests d'interface** : ajouter des tests de composants et des scénarios de bout en bout pour les cinq rôles et le candidat.
5. **Empaquetage** : les URLs `VITE_*` étant figées au build, prévoir une configuration par environnement dans la CI/CD ; garder `VITE_DEMO_MODE=false` en production.
6. **Accessibilité et ergonomie** : les écrans couvrent les états clés, mais il n'y a pas d'audit d'accessibilité automatisé.
