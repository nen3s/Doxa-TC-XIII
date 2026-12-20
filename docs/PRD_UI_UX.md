# PRD — Binôme UI/UX Design (Doxa · TC XIII · 30 h)

> **Références** : [analyse_projet_doxa_tc13.md](analyse_projet_doxa_tc13.md) · `CDC p. 2–9` · `Annexe p. 2–7`  
> **Binôme** : `UX-A` (Design System, Manager, DRH) & `UX-B` (Recruteur, Évaluateur interne, Évaluateur opérationnel, Candidat, UX IA)  
> **Outil cible** : **Figma** (Variables, Auto-layout, Composants, Variantes, États, Prototype interactif — exigé `CDC p. 9`)  
> **Objectif 30 h** : Livrer un système de design minimal mais ultra-propre et les **6 espaces complets + états limites + parcours IA HITL** utilisables immédiatement par le binôme Frontend dès **H4–H12**, puis un prototype interactif aligné pour le pitch à **H27**.

---

## 1. Mission & principes directeurs

1. **Un shell commun, 6 expériences distinctes** (`CDC p. 7, 9`) : même structure (sidebar, header, notifications, drawer IA réservé aux rôles internes) déclinée selon les droits et l'avancement du recrutement.
2. **Clarté anti-malentendu** (issu de l'Annexe) :
   - **Visuellement distinguer** `À compléter` (`NEEDS_CLARIFICATION`, ambre) de `Refusée` (`REFUSED`, rouge) — résout le conflit `Nassim p. 3` / `Samira p. 5`.
   - **Séparer visuellement** le **Score officiel (calcul déterministe Backend)** de l'**Analyse / alerte IA** (badge « Assistance IA — ne remplace pas la décision humaine »).
3. **Human-in-the-Loop visible** : toute action IA qui modifie des données passe par une **carte de confirmation** explicite (`Confirmer` / `Modifier` / `Annuler`).
4. **Conception orientée sprint 30 h** : privilégier des composants Figma **réutilisables et faciles à coder avec Tailwind / `shadcn/ui`** `[Recommandation]`.

---

## 2. Contrats partagés avec Backend, Frontend & Agentic AI

### 2.1 Rôles exacts
| Code | Libellé UI | Espace dédié | Accès Widget IA |
|---|---|---|---|
| `MANAGER` | Responsable de structure | Espace Manager | Oui *(aide besoin & synthèse)* `[Reco.]` |
| `DRH` | DRH | Espace DRH | Oui *(synthèse divergences)* `[Reco.]` |
| `RECRUITER` | Recruteur interne | Espace Recruteur | Oui *(exigé `CDC p. 11`)* |
| `INTERNAL_EVALUATOR` | Évaluateur interne | Espace Coordinateur | Oui *(exigé `CDC p. 11`)* |
| `OPERATIONAL_EVALUATOR` | Évaluateur opérationnel | Espace Évaluateur | Oui *(exigé `CDC p. 11`)* |
| `CANDIDATE` | Candidat | **Mini-page magic link (sans compte) + Emails** | **Non** *(sécurité données)* |

### 2.2 Palette sémantique des statuts (alignée sur les enums Backend)
- **Demande** : `DRAFT` (Gris) · `SUBMITTED` (Bleu) · `NEEDS_CLARIFICATION` (**Ambre — icône question, texte « Précisions demandées ≠ refusée »**) · `APPROVED` (Vert) · `REFUSED` (Rouge)
- **Offre** : `DRAFT` (Gris) · `STRATEGY_PENDING` (Indigo) · `OPEN` (Vert) · `CLOSED` (**Ardoise + cadenas « Accès évaluateurs révoqué »**)
- **Candidature** : `RECEIVED` (Gris) · `PRESELECTED` (Bleu) · `REJECTED` (Rouge) · `INTERVIEW_SCHEDULED` (Cyan) · `EVALUATED` (Violet) · `COMPLEMENT_REQUESTED` (Ambre) · `FINAL_SELECTED` (Vert émeraude) · `FINAL_NOT_SELECTED` (Gris foncé)
- **Entretien** : `PROPOSED` (Bleu clair) · `CONFIRMED` (Vert) · `RESCHEDULE_REQUESTED` (Ambre) · `CANCELLED_EVALUATOR` (**Rouge alerte**) · `RESCHEDULED` (Violet) · `COMPLETED` (Gris)

---

## 3. Organisation obligatoire du fichier Figma (`CDC p. 9`)

```text
📁 Doxa_TC13_Figma
├── 📄 00_Cover_&_Architecture      (sitemap, parcours global 9 étapes, légende rôles)
├── 📄 01_Design_System             (variables couleurs/typo/spacing, composants & variantes)
├── 📄 02_Space_Manager             (UX-A)
├── 📄 03_Space_DRH                 (UX-A)
├── 📄 04_Space_Recruiter           (UX-B)
├── 📄 05_Space_Internal_Evaluator  (UX-B)
├── 📄 06_Space_Operational_Eval    (UX-B)
├── 📄 07_Space_Candidate_Email_&_MagicLink (UX-B — templates emails + 1 mini-page responsive)
├── 📄 08_AI_Assistant_&_HITL       (UX-B — drawer, citations CV, cartes de confirmation)
├── 📄 09_Edge_Cases_&_Empty_States (UX-A & UX-B — tous les états particuliers CDC p. 9)
└── 📄 10_Interactive_Prototype     (fil rouge complet de démo)
```

---

## 4. Design System minimal (H0 – H3 · `UX-A`)

| Composant | Variantes / états requis | Usage |
|---|---|---|
| **App Shell** | Sidebar (par rôle), Topbar (fil d'Ariane + cloche notifs + badge rôle + bouton IA), responsive tablette/desktop | 6 espaces |
| **Status Badge** | Tous les enums §2.2 + variante `Rétention ≤ 1 an` / `Expiré` | Partout |
| **Stepper 9 étapes** | `Complété`, `En cours`, `En attente`, `Boucle retour`, `Bloqué/Refusé` | Détail demande / offre |
| **Data Table** | En-tête triable, barre recherche + filtres, pagination, `loading` (skeleton), `empty`, `error` | Offres, CV, audit |
| **Candidate Card** | Compacte / Détaillée, badge multi-candidature (`Sarah`), indicateur pièces (CV, lettre, diplôme) | Présélection & éval. |
| **Form Controls** | Input, Textarea, Select, Multi-select tags, Date/Time picker — états `default`, `focus`, `error`, `disabled`, `helper` | Formulaires métier |
| **Score Widget** | **Bloc officiel** (jauge + poids) vs **Bloc alerte divergence** (écart détecté) | Synthèse & DRH |
| **Timeline / Audit Log Item** | Horodatage, auteur, rôle, action, motif, **badge version fiche (`v1.0`)** | DRH, suivi |
| **AI Chat Drawer** | Ouvert / réduit, `thinking`, message + **puces citations cliquables**, **carte d'action HITL (`Confirmer`/`Modifier`/`Annuler`)**, erreur/timeout | Rôles internes |
| **Modal / Banner** | Confirmation critique (`Clôturer l'offre`, `Refuser`), avertissement accès révoqué, bannière rétention 1 an | Sécurité & actions |

---

## 5. Spécifications détaillées des écrans par espace

### 5.1 Espace Manager (`UX-A` — `F02, F03, F09, F13, F18`)
1. **Tableau de bord « Mes demandes »** :
   - Cartes compteurs (`À compléter` mis en avant !, `En attente DRH`, `En cours`, `Validation finale requise`).
   - Liste avec stepper compact d'avancement (**supprime les appels RH de Nassim**).
2. **Formulaire « Exprimer un besoin »** (`F03`, `F18`) :
   - Motif (`Départ` / `Création de poste` / `Hausse d'activité` — champs conditionnels), intitulé, département, lieu(x) (multi-sites ex. Oran/Tlemcen), nombre de postes, échéance, missions.
   - **Deux listes distinctes** : `Compétences indispensables (bloquantes)` vs `Compétences acquérables après recrutement` (`Nassim`, `Samira`, `CDC p. 8 #1`).
   - **Proposition des critères de la grille d'évaluation** (`F09` — pondérations totalisant 100 %, liés aux compétences).
   - Bouton **`✨ M'aider à préciser ce besoin`** → ouvre l'assistant IA (`Agent 1`) pour transformer un titre vague (« développeur polyvalent ») en missions + indispensables/acquérables pré-remplis.
   - État **`Demande incomplète / Précisions demandées`** : bandeau ambre affichant le commentaire DRH + bouton `Compléter et renvoyer` (jamais présenté comme annulé !).
3. **Vue « Dossiers & Double validation finale »** (`F13`) :
   - Avis optionnel si sollicité par le recruteur en présélection.
   - En étape 9 : encadré explicite **« Votre accord seul ne clôture pas le recrutement : validation conjointe requise avec la DRH »** (`Nassim p. 3`) + 3 actions (`Approuver`, `Ne pas retenir`, `Demander un complément`).

### 5.2 Espace DRH (`UX-A` — `F02, F04, F05, F06, F09, F13, F14, F20`)
1. **Dashboard DRH** : file priorisée `Demandes à examiner`, `Stratégies à valider`, `Décisions finales en attente`, `Alertes divergence`.
2. **Examen d'une demande & gel de la grille** (`F04`, `F09`) :
   - Vue synthétique du besoin + indispensables vs acquérables + critères de grille proposés par le Manager.
   - **3 boutons clairement hiérarchisés** : `Approuver & figer la grille v1.0` (Primaire), `Demander des précisions` (Ambre — champ motif obligatoire), `Refuser la demande` (Destructif — motif obligatoire).
3. **Validation de la stratégie de recherche** (`F06`) :
   - Lecture des canaux proposés par le recruteur (Interne, Plateformes, Réseaux, Cabinet spécialisé) + mention explicite *« Enregistrement interne uniquement — aucune diffusion externe automatisée »* + `Valider` / `Demander ajustement`.
4. **Centre de Décision finale & Comparateur** (`F13`, `F20`) :
   - Tableau comparatif des candidats finalistes : **Score officiel pondéré (Backend)** + statut accord Manager (`Validé / En attente / Défavorable`) + **badge d'alerte divergence** (ex. *Mehdi : 18/20 vs Manager : Défavorable*).
   - Panneau **Synthèse IA** (`Agent 4`) : résumé structuré des commentaires libres, **divergences par compétence**, **points à vérifier avant de trancher**.
   - Actions : `Retenir ce candidat`, `Ne retenir personne`, `Demander une évaluation complémentaire` (boucle étape 7 avec commentaire) + indicateur double validation (`DRH ✓` / `Manager ✓`).
5. **Journal d'audit & traçabilité** (`F14`) :
   - Timeline filtrable (offre, acteur, étape, version fiche `v1.0`/`v1.1`).
   - Mention visible **« Conservation des candidatures évaluées : 1 an max »** + date d'expiration (`retention_expires_at`) + état `Purgée / Anonymisée` pour tout dossier > 1 an (`Samira` audit 6 mois ✓ / `Mehdi` données anciennes ✗).

### 5.3 Espace Recruteur interne (`UX-B` — `F02, F05, F06, F07, F08, F11, F12, F15, F19`)
1. **Portefeuille multi-offres** (scénario `Inès` : 8 recrutements simultanés) :
   - Vue tableau/cartes avec étape, nb CV reçus / présélectionnés / évalués, alertes (désistement, décision en attente), action **`Clôturer l'offre`** (modale de confirmation rouge/ambre : *« Clôturer révoquera immédiatement l'accès des évaluateurs opérationnels aux CV de cette campagne »*).
2. **Fiche de poste versionnée & Stratégie** (`F05`, `F06`) :
   - Brouillon pré-rempli depuis le besoin validé (+ bouton `✨ Générer brouillon`), badge **`v1.0` / `v1.1` figée dès évaluation**, historique des versions.
   - Formulaire stratégie canaux (multi-sélection + justification) soumis à la DRH.
3. **Espace Présélection des candidatures** (`F07`, `F08`, `F15`, `F19`) :
   - Split-view : liste filtrable/triable/paginée (à gauche) + **visionneuse CV/lettre/diplôme inline** avec **extraits RAG surlignés** (à droite).
   - Bouton rapide `✨ Recherche sémantique / RAG` (ex. *« Expérience analyse de données secteur bancaire + Power BI »*) affichant **citations exactes** et tag d'avertissement (**ex. « Formation courte uniquement (2 jours) »**).
   - Actions : `Présélectionner`, `Écarter` (**motif obligatoire** via puces rapides + texte libre), `Demander avis Manager`.
4. **Vue Synthèse & Signalement** (`F11`, `F12`) :
   - Tableau de comparaison **notes officielles + statuts entretiens** (badge `Désistement signalé`) → bouton `Transmettre à la DRH`.
   - Bouton `Signaler l'indisponibilité d'un évaluateur` (notifie immédiatement l'évaluateur interne sans donner de droits de reprogrammation).

### 5.4 Espace Évaluateur interne (`UX-B` — `F02, F10, F11, F16, F17`)
1. **Calendrier global des entretiens** : vue semaine/liste filtrable par offre/évaluateur/statut ; mise en évidence rouge des créneaux **`CANCELLED_EVALUATOR`** et ambre **`RESCHEDULE_REQUESTED`**.
2. **Matrice compétences ↔ évaluateurs** : sélection des évaluateurs opérationnels compétents pour un candidat présélectionné (ex. Architecture → Mehdi, BDD → Collègue).
3. **Modale de planification / reprogrammation manuelle** : sélection type (`Entretien RH`, `Technique`, `Test`, `Manager`), date/heure, lieu/lien, consignes candidat (résout `Sarah p. 7`).
4. **Actions rapides IA (`F16`, `F17`)** : raccourcis dans le drawer (*« Organiser les entretiens des présélectionnés »*, *« Reprogrammer les entretiens de Mehdi »*) affichant la **carte de confirmation avant écriture** (liste des entretiens déplacés + conflits résolus + notification candidat).
5. **Boîte « Compléments demandés »** : demandes renvoyées par DRH/Manager depuis l'étape 9 (`CDC p. 6`).

### 5.5 Espace Évaluateur opérationnel (`UX-B` — `F02, F09, F10, F11, F17`)
1. **Agenda de mes entretiens** : cartes du jour avec candidat, offre, type d'évaluation, lieu/lien, statut (`CONFIRMED`, `RESCHEDULED`), bouton **`Signaler une indisponibilité`** (modale avec plage + motif → alerte immédiate éval. interne/recruteur/candidat).
2. **Dossier d'évaluation** (écran le plus important pour `Mehdi`) :
   - **Bandeau sécurité** : *« Accès temporaire actif jusqu'à la clôture de l'offre par le recruteur »*.
   - Onglets : `CV & pièces`, `Exigences fiche (v1.0)`, `Compétences qui ME sont assignées` (évite le malentendu Mehdi vs Manager !).
   - **Grille d'évaluation standardisée** : champs de notes sur échelle uniforme par critère figé, distinction explicite critère technique vs raisonnement, zone observations libres, appréciation globale, sauvegarde brouillon / soumission.
   - Panneau latéral **`Questions suggérées IA`** (générées après validation du planning, `CDC p. 11 #3`).
3. **Écran d'état « Accès révoqué / Offre clôturée »** : message clair sans fuite d'info lorsqu'il clique sur un ancien lien (`Mehdi p. 6`).

### 5.6 Espace Candidat léger — Emails + Mini-page magic link (`UX-B` — `F02, F07, F10, F21` — Mobile-first !)
> *Choix 30 h validé : **pas de portail avec compte/mot de passe**. Le candidat suit sa candidature via des **emails transactionnels** + **1 mini-page web sans login** ouverte par un lien sécurisé signé (`/c/:token`).*

1. **Templates emails transactionnels (4 états, affichés dans `Mailpit`)** :
   - **Accusé / En cours d'examen** : nom exact de l'offre en objet (distingue les 2 candidatures de `Sarah`) + lien de suivi.
   - **Entretien proposé / reprogrammé** : **type exact** (`RH` / `Technique` / `Test` / `Manager`), lieu/lien, consignes, bandeau **`« Ce message remplace et annule tout créneau précédent »`** si report, + bouton CTA **`Choisir / Confirmer mon créneau`**.
   - **Confirmation finale du créneau choisi** : date/heure unique officielle + rappel des consignes.
   - **Décision finale** : message sobre & respectueux.
2. **Mini-page magic link (`/c/:token` — 1 seul écran responsive)** :
   - En-tête minimal Doxa (pas de sidebar interne !) + cartes séparées si plusieurs candidatures liées au même email (`Sarah`).
   - **Frise 4 étapes** : `Reçue` → `En cours d'examen` → `Entretien` → `Décision`.
   - **Sélecteur de créneaux compatibles** (3 à 5 créneaux anonymisés pré-calculés — ex. *Jeudi 10h00*, *Jeudi 14h30*, *Vendredi 09h00* — **jamais le calendrier complet de l'évaluateur**) + boutons `Confirmer ce créneau` / `Aucune de ces dates ne me convient` (champ contrainte libre ex. *« examen mardi »*).
   - **États limites** : créneau déjà réservé entre-temps (`409 Conflict` → rafraîchissement des options restantes), lien expiré / invalide.

### 5.7 Widget Assistant IA & Cartes HITL (`UX-B` — `F15–F20`)
- **Structure drawer** : sélecteur contextuel (offre active + rôle affiché en header), suggestions de prompts adaptées au rôle, fil conversationnel.
- **Rendu citations RAG** : carte inline cliquable `[CV_Nom.pdf · Expériences · p. 2]` avec extrait surligné + badge si doute (« formation courte »).
- **Rendu action HITL (`proposed_action`)** : carte structurée *jaune/indigo* détaillant :
  - Titre de l'action (ex. *« Reprogrammer 3 entretiens de Mehdi »*)
  - Tableau récapitulatif `Avant → Après` (créneaux, évaluateurs, candidats notifiés)
  - 3 boutons : **`Confirmer et exécuter`** / `Demander un ajustement` / `Annuler`.
- **États d'erreur** : refus RBAC expliqué proprement (*« Vous n'avez pas accès aux dossiers de cette offre »*), timeout LLM (*« Service momentanément indisponible — réessayer »*).

---

## 6. États particuliers obligatoires (`CDC p. 9` — page `09_Edge_Cases`)

- [ ] Absence de résultats (recherche CV, RAG sans correspondance, aucun entretien prévu)
- [ ] Demande incomplète / précisions demandées par DRH (`≠ refusée`)
- [ ] Conflit de planning / désistement évaluateur de dernière minute
- [ ] Modification d'une décision / demande de complément étape 9
- [ ] Accès refusé (RBAC cross-offre), **offre clôturée par le recruteur** (`Mehdi`), **candidature expirée > 1 an**
- [ ] Chargement (skeletons), erreur réseau API, timeout assistant IA
- [ ] Double validation incomplète (Manager validé mais DRH en attente, ou désaccord)

---

## 7. Répartition `UX-A` vs `UX-B` & planning 30 h

| Créneau | `UX-A` | `UX-B` | Jalon / Handoff |
|---|---|---|---|
| **H0 – H2** | Sitemap 6 espaces, conventions statuts, structure Figma | Wireframes basse fidélité Recruteur, Éval., Candidat, Drawer IA | **J1 (H2)** : Enums & parcours validés avec BE/FE/AI |
| **H2 – H6** | **Design System Figma** (tokens, composants, variantes) | Wireframes détaillés états limites & cartes HITL | **Handoff FE-A/B à H6** : Design System prêt |
| **H6 – H12** | Maquettes HF **Manager** + **DRH** (incl. audit & rétention 1 an) | Maquettes HF **Recruteur** (incl. bouton Clôturer & RAG surligné) | **J2 (H12)** : Flows 1→9 prêts pour intégration FE |
| **H12 – H20** | Page `09_Edge_Cases` (DRH/Manager/RBAC/Rétention) | Maquettes HF **Éval. int.**, **Éval. op.**, **Emails + Mini-page magic link Candidat**, **Widget IA + HITL** | **J3 (H20)** : Tous écrans HF gelés |
| **H20 – H27** | QA visuelle avec FE + slides architecture/parcours | **Prototype Figma interactif** (fil rouge Annexe + IA) + QA FE | **J4 (H27)** : Freeze final Figma + slides |
| **H27 – H30** | Répétitions pitch (support visuel) | Vérification démo live vs prototype | **Livraison H30** |

---

## 8. Definition of Done (DoD)
- [ ] Fichier Figma structuré en pages par acteur + Design System avec composants/instances/variantes/états (`CDC p. 9`).
- [ ] 100 % des écrans MVP (Manager, DRH, Recruteur, Éval. int., Éval. op., **Emails + Mini-page magic link Candidat**) + page `09_Edge_Cases` livrés.
- [ ] Prototype interactif navigable couvrant : *Demande vague → Précisions DRH → RAG citations → Désistement & confirmation IA → Email magic link + choix créneau Candidat → Double validation → Clôture offre / Accès révoqué*.
- [ ] Aucun texte ambigu (`À compléter` ≠ `Refusée`, score officiel ≠ analyse IA, bouton `Clôturer l'offre` explicite).
- [ ] Support de pitch prêt et relu avec l'équipe à H27.
