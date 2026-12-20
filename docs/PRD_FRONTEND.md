# PRD — Binôme Frontend Development (Doxa · TC XIII · 30 h)

> **Références** : [analyse_projet_doxa_tc13.md](analyse_projet_doxa_tc13.md) · `CDC p. 2–9` · `Annexe p. 2–7`  
> **Binôme** : `FE-A` (Socle, Auth, Shell RBAC, Design System codé, Manager, DRH) & `FE-B` (Recruteur, Évaluateur interne, Évaluateur op., Candidat, Widget IA HITL)  
> **Stack recommandée** `[Recommandation]` : **React + TypeScript + Vite · Tailwind CSS · `shadcn/ui` · TanStack Query · React Hook Form + Zod**  
> **Objectif 30 h** : Livrer une application web **modulaire, responsive, dynamique par rôle et étape** (`CDC p. 9`), connectée à l'API Backend et au service Agentic AI, avec gestion propre de tous les états (`loading`, `empty`, `error`, `403`, `410`).

---

## 1. Architecture logicielle modulaire (`FE-A`)

```text
src/
├── api/            # client HTTP (JWT), types générés depuis OpenAPI, endpoints
├── auth/           # AuthContext, ProtectedRoute(allowedRoles), switch démo (dev only)
├── components/     # UI réutilisables (AppShell, DataTable, StatusBadge, Stepper9,
│                   #   ScoreCard, AuditTimeline, ConfirmModal, Empty/Error/Skeleton)
├── features/
│   ├── manager/    # besoin structuré, critères grille, validation finale
│   ├── drh/        # examen 3 issues, gel grille, stratégie, décision, audit
│   ├── recruiter/  # portefeuille, offre versionnée, présélection, clôture
│   ├── internal-eval/ # calendrier, assignation, reprogrammation, compléments
│   ├── op-eval/    # agenda, grille figée, questions IA, indisponibilité
│   ├── candidate/  # multi-candidatures, frise suivi, confirm/report
│   └── ai-assistant/  # Drawer chat, citations cliquables, carte confirmation HITL
├── hooks/          # useNotifications (polling 15s), useQueryInvalidation
└── routes/         # routes RBAC par espace
```

**Exigences transverses `CDC p. 9`** :
- Navigation, colonnes, boutons d'action et widgets **calculés dynamiquement selon `role` + `status` de l'offre/demande**.
- **Invalidation ciblée du cache `TanStack Query`** après chaque action utilisateur ou **action IA confirmée** (afin que les autres vues se rafraîchissent immédiatement).
- **Polling léger (15 s)** `[Recommandation]` sur `/notifications` et les vues critiques (entretiens / statuts) pour refléter les actions des autres acteurs sans WebSockets lourds en 30 h.
- **Responsive** : impeccable sur desktop (écrans internes) et **mobile-friendly** pour l'**Espace Candidat** (`Sarah`).

---

## 2. Enums & contrats JSON partagés

- Statuts identiques à `PRD_BACKEND.md §2` (`RequestStatus`, `OfferStatus`, `ApplicationStatus`, `InterviewStatus`, `FinalVote`).
- **Contrat de réponse IA** rendu par `ai-assistant` :
```ts
interface AIResponse {
  session_id: string;
  message: string;
  citations?: Array<{
    document_id: string;
    application_id: string;
    filename: string;
    section: string;
    excerpt: string;
    warning?: string; // ex. "Formation courte (2 jours)"
  }>;
  proposed_action?: {
    action_id: string;
    type: "RESCHEDULE_INTERVIEWS" | "CREATE_SCHEDULE" | "DRAFT_REQUEST" | "DRAFT_OFFER" | string;
    summary: string;
    diff_rows?: Array<{ label: string; before: string; after: string }>;
    payload: Record<string, unknown>;
    requires_confirmation: boolean;
  };
}
```

---

## 3. Fonctionnalités détaillées par binôme

### 3.1 `FE-A` — Socle, Manager & DRH

#### Socle & Auth
- Page `Login` propre + sélecteur rapide de **comptes démo des 6 rôles** *(optionnel derrière flag `VITE_DEMO_MODE=true` pour accélérer le pitch `[Recommandation]`)* + redirection automatique vers l'espace du rôle.
- Gestion centralisée des erreurs HTTP :
  - `401` → retour Login
  - `403` → vue **« Accès restreint / Offre clôturée par le recruteur »** (message clair pour le scénario `Mehdi`)
  - `410` → vue **« Candidature expirée / purgée (rétention 1 an dépassée) »**

#### Espace Manager (`/manager/*` — `F02, F03, F09, F13, F18`)
1. **Dashboard** : KPI rapides (`À compléter` mis en relief ambre, `En attente DRH`, `Validation finale`), tableau filtrable avec **Stepper 9 étapes**.
2. **Formulaire « Exprimer un besoin »** (`React Hook Form + Zod`) :
   - Champs conditionnels selon `reason` (`DEPARTURE` → personne remplacée optionnelle ; `WORKLOAD` → contexte charge ; `CREATION` → nouvelle activité).
   - Éditeur dynamique à 2 listes : **Compétences indispensables** vs **Compétences acquérables**.
   - **Éditeur de proposition de grille d'évaluation** (`F09`) : ajout/suppression de critères avec validation **somme des poids = 100 %**.
   - Bouton **`✨ Aider à structurer ce besoin`** → appelle l'assistant (`Agent 1`), affiche un aperçu des suggestions, applique dans le formulaire **uniquement au clic `Appliquer`**.
   - Bandeau **`NEEDS_CLARIFICATION`** : message explicite *« Précisions demandées par la DRH (votre demande n'est pas refusée) »* + commentaire + resoumission.
3. **Consultation dossiers présélectionnés & Avis optionnel** : répondre à une sollicitation du recruteur.
4. **Vote de décision finale (étape 9)** : vue score officiel + commentaires + mention explicite **« Accord conjoint DRH + Manager requis »** + actions `Approuver`, `Ne pas retenir`, `Demander complément`.

#### Espace DRH (`/drh/*` — `F02, F04, F05, F06, F09, F13, F14, F20`)
1. **Dashboard** : onglets `Demandes à examiner`, `Stratégies à valider`, `Décisions finales`, `Audit`.
2. **Examen demande & Gel de la grille (`F04, F09`)** :
   - Lecture claire besoin + indispensables vs acquérables + critères proposés.
   - Modales motivées pour `Approuver & figer la grille v1.0`, `Demander des précisions` (motif requis), `Refuser` (motif requis).
3. **Validation stratégie canaux (`F06`)** : affichage canaux internes + validation/rejet motivé.
4. **Comparateur & Décision finale (`F13, F20`)** :
   - Tableau des candidats classés par **Score officiel déterministe** (`/ranking`).
   - Badge **Alerte divergence** si `has_divergence === true` + carte **« Analyse IA des divergences »** (collapsible, clairement badgée IA, bouton `Analyser les avis`).
   - Panneau double validation : `Vote DRH` + `Vote Manager` + boutons `Retenir`, `Ne retenir personne`, `Demander complément` (boucle étape 7).
5. **Journal d'audit (`F14`)** : table filtrable (offre, acteur, action, date) + **badge `Version fiche`** + **colonne `Expiration rétention (1 an)`** + indicateur `Purgé`.

---

### 3.2 `FE-B` — Recruteur, Évaluateurs, Candidat & Widget IA

#### Espace Recruteur (`/recruiter/*` — `F02, F05, F06, F07, F08, F11, F12, F15, F19`)
1. **Portefeuille d'offres** : recherche, filtre par statut, badges alertes (désistement, décision en attente), compteur CV par étape.
2. **Détail Offre — Fiche versionnée & Stratégie** (`F05, F06`) :
   - Éditeur offre (badge `v1.0` / `v1.1`, verrouillé si `is_frozen`), bouton `✨ Générer brouillon depuis le besoin`.
   - Formulaire stratégie canaux (`Interne`, `Plateformes`, `Réseaux`, `Cabinet`) soumis à la DRH.
   - Bouton **`Clôturer l'offre`** (visible si `status === OPEN`) → **modale de confirmation explicite** : *« Cette action clôt définitivement l'offre et révoque immédiatement l'accès des évaluateurs opérationnels aux CV. »*
3. **Présélection & RAG (`F07, F08, F15, F19`)** :
   - Recherche/filtre/tri/pagination serveur sur `/applications`.
   - Split-view avec **visionneuse document (PDF iframe/embed ou texte extrait)** + onglets pièces (`CV`, `Lettre`, `Diplôme`).
   - Surlignage des **extraits cités** lorsqu'on clique une citation dans le drawer IA.
   - Actions `Présélectionner` / `Écarter` (**motif obligatoire**, sélection rapide + texte) / `Demander avis Manager`.
4. **Synthèse & Transmission DRH (`F12`)** : tableau scores officiels + état entretiens → bouton `Transmettre à la DRH`.
5. **Action `Signaler une indisponibilité évaluateur`** (`F11`) : ouvre modale sans donner accès au planning de reprogrammation (réservé à l'évaluateur interne).

#### Espace Évaluateur interne (`/coordinator/*` — `F02, F10, F11, F16, F17`)
1. **Vue planning global** (semaine ou liste triée par date) : codes couleur par statut, alertes **`CANCELLED_EVALUATOR`** et **`RESCHEDULE_REQUESTED`** épinglées en haut.
2. **Planification & Assignation manuelle** : sélection candidat présélectionné → filtrage évaluateurs par compétence → vérification créneaux libres → type (`HR` / `TECHNICAL` / `PRACTICAL_TEST` / `MANAGER`), lieu/lien, consignes candidat.
3. **Reprogrammation** : depuis un entretien annulé ou report demandé → nouveau créneau + notification auto.
4. **Onglet « Compléments demandés »** : demandes renvoyées depuis l'étape 9 (`COMPLEMENT_REQUESTED`).

#### Espace Évaluateur opérationnel (`/evaluator/*` — `F02, F09, F10, F11, F17`)
1. **Agenda mes entretiens** : cartes jour/semaine avec bouton **`Signaler mon indisponibilité`** (plage + motif → rafraîchit immédiatement le statut).
2. **Vue Évaluation** :
   - Bandeau sécurité : *« Accès actif tant que l'offre est ouverte par le recruteur »*.
   - Onglets : `CV & pièces`, `Exigences vX.Y`, **`Mes compétences à évaluer`** (en évidence).
   - **Grille d'évaluation dynamique** générée depuis `evaluation_criteria` figés (sliders/inputs validés `0..max_score` + commentaire par critère + appréciation globale + recommandation).
   - Panneau **`Questions suggérées par l'IA`** (affiché si disponibles depuis `/suggested-questions`).

#### Espace Candidat léger (`/c/:token` — **sans compte / magic link** — `F02, F07, F10, F21` — Mobile-first !)
> *Aucun login/mot de passe, aucune sidebar interne, **aucun widget IA** : 1 seule page épurée ouverte depuis l'email (`Mailpit`).*

1. **Mes candidatures** : cartes séparées par offre liées à l'email du token (supporte multi-candidatures `Sarah`), badges statut transparents.
2. **Détail candidature** : **frise 4 étapes** (`Reçue` → `En cours` → `Entretien` → `Décision`), bloc entretien affichant **le créneau officiel unique**, **type exact d'évaluation**, **lieu/lien**, **consignes**.
3. **Sélecteur de créneaux compatibles** (`F10`) :
   - Liste de **3 à 5 créneaux anonymisés** (calculés côté Backend déterministe — **zéro calendrier complet exposé**).
   - Clic **`Confirmer ce créneau`** → appel atomique `POST /candidate/magic/{token}/select-slot`. Gestion propre du **`409 Conflict`** (*« Ce créneau vient d'être réservé — choisissez-en un autre »* + refresh auto).
   - Bouton **`Aucune de ces dates ne me convient`** → champ texte libre (ex. *« examen mardi, dispo jeudi matin »*) → `POST /candidate/magic/{token}/request-reschedule` (transmis à l'évaluateur interne / Agent 3).
   - Écran propre si token expiré / invalide ou candidature purgée (`410`).

#### Widget transversal Assistant IA (`/features/ai-assistant` — `F15–F20`)
- Absent du DOM pour `CANDIDATE`.
- Bouton flottant / header ouvrant un **Drawer latéral** redimensionnable (ne masque pas la visionneuse CV).
- **Prompts rapides contextuels** par rôle :
  - Recruteur : *« Quels candidats ont une vraie expérience Power BI en banque ? »*
  - Évaluateur interne : *« Organise les entretiens des présélectionnés »* / *« Reprogramme les entretiens de Mehdi »*
  - Évaluateur op. : *« Résume le parcours du candidat sur mes compétences »*
  - Manager / DRH *(P1)* : *« Aide-moi à préciser ce poste »* / *« Résume les divergences entre évaluateurs »*
- **Citations cliquables** → ouvre le document / surligne l'extrait + affiche le warning jaune (ex. *formation courte*).
- **Carte de confirmation HITL** (`proposed_action`) : affiche `summary` + tableau `Avant → Après` + boutons **`Confirmer`**, `Modifier`, `Annuler`. **Sur `Confirmer`**, appelle l'endpoint d'exécution → toast de succès → `queryClient.invalidateQueries()` global sur les listes impactées.

---

## 4. Répartition `FE-A` vs `FE-B` & planning 30 h

| Créneau | `FE-A` | `FE-B` | Jalon |
|---|---|---|---|
| **H0 – H2** | Init Vite/TS/Tailwind/`shadcn`, client OpenAPI, types enums | Structure dossiers `features/`, squelette `ai-assistant` + mock `AIResponse` | **J1 (H2)** : Projet lancé, types alignés |
| **H2 – H12** | Auth JWT, `AppShell` RBAC, `DataTable`/`StatusBadge`/`Stepper9`, **Manager** + **DRH** (sans IA) | **Recruteur** (portefeuille, offre, présélection, **bouton Clôturer**), **Éval. int.**, **Éval. op.**, **Candidat** | **J2 (H12)** : Flux 1→9 complet dans le navigateur |
| **H12 – H22** | Brancher `DRH` Audit + Rétention 1 an + Vue Divergence (`F20`) + `Manager` Aide IA (`F18`) | **Drawer IA complet**, citations cliquables, **carte HITL confirm**, panneau questions IA, frise Candidat (`F21`) | **J3 (H22)** : RAG, désistement HITL & planification live |
| **H22 – H27** | Gestion états `403`/`410`/`empty`/`error`, vérif responsive & polling notifs | QA scénarios `Sarah` (multi-offres/report), `Mehdi` (clôture → `403`), `Inès` (RAG citations) | **J4 (H27)** : **Code Freeze** |
| **H27 – H30** | Test démo sur navigateur vierge + build prod | Check UI/animations critiques + backup visuel | **Livraison H30** |

---

## 5. Definition of Done (DoD)
- [ ] `npm run build` passe sans erreur TypeScript.
- [ ] **5 espaces internes derrière JWT** + **1 mini-page publique sécurisée `/c/:token` (Candidat sans compte)**, aucun bouton interdit visible, aucun widget IA chez le Candidat.
- [ ] Formulaires validés côté client (`Zod`) + affichage propre des erreurs serveur (`400/403/410/422`).
- [ ] Recherche, filtrage, tri et pagination fonctionnels sur les listes de candidatures/offres/audit.
- [ ] Après confirmation d'une action IA (ex. reprogrammation), **le calendrier et l'espace Candidat se mettent à jour sans rechargement manuel** (`F5`).
- [ ] Tous les états (`loading`, `empty`, `error`, `offre clôturée`, `candidature > 1 an`) sont propres et lisibles.
