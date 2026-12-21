# Analyse & Blueprint Projet — Doxa (Training Camp XIII)

> **Contexte d'alignement** (issu du cadrage équipe) :
> - **Format** : Hackathon intensif de **30 h**, équipe de **8 personnes (4 binômes)** : Backend, Frontend, UI/UX Design, Agentic AI.
> - **Périmètre innovation** : Couvrir les **4 pistes de la p. 8 du CDC** via un noyau pragmatique (système multi-agents orchestré + règles métier déterministes), calibré pour un flux bout-en-bout **100 % démontrable en 30 h**.
> - **Arbitrages validés** :
>   - **Étape 4 (stratégie de diffusion)** : saisie et validation interne des canaux (sans publication externe) ; **dataset de test déjà disponible** et pré-chargé (`CDC p. 7`).
>   - **Réorganisation des entretiens** : **exclusivement l'évaluateur interne** (`CDC p. 4–6, 11`) — la mention du *recruteur* en `CDC p. 8` est un **erratum des auteurs du CDC**. L'évaluateur opérationnel signale son indisponibilité ; le recruteur est simplement notifié et suit l'état en lecture seule.
>   - **Grille d'évaluation** : le **Manager** propose les critères (liés à *indispensable / acquérable*) → la **DRH** valide avec le profil → **grille figée par version** → les évaluateurs la remplissent uniquement.
>   - **Clôture d'offre & accès** : **le recruteur** décide de la clôture de l'offre (`OPEN → CLOSED`), ce qui coupe immédiatement l'accès des évaluateurs opérationnels aux CV de cette campagne (`Mehdi p. 6`).
>   - **Rétention des candidatures évaluées** : historique conservé **1 an maximum** (couvre l'audit à 6 mois de `Samira p. 5`, purge/expiration automatique au-delà de 12 mois).
>   - **Espace Candidat léger (Email + mini-page magic link)** : **pas de portail lourd avec compte/mot de passe** — notifications automatiques par **email (`Mailpit` en démo)** à chaque avancée + **lien sécurisé signé** vers une mini-page unique de suivi et de **choix/confirmation de créneau** parmi 3–5 disponibilités anonymisées (calcul déterministe Backend, zéro LLM exposé au candidat, `CDC p. 4, 7`).
> - **Convention de lecture** : Tout élément absent des documents est explicitement marqué **`[Recommandation]`**. Les références entre parenthèses pointent vers `CDC p. X` ou `Annexe — Prénom (p. X)`.

---

## Vue d'ensemble du système cible

```mermaid
flowchart LR
    subgraph Actors["6 espaces distincts (CDC p. 7)"]
        M["Manager"]
        D["DRH"]
        R["Recruteur"]
        EI["Évaluateur interne"]
        EO["Évaluateur opérationnel"]
        C["Candidat"]
    end

    subgraph Core["Plateforme Doxa (Déterministe)"]
        FE["Frontend Web<br/>(6 espaces RBAC)"]
        BE["Backend API<br/>(Workflow 9 étapes, Audit,<br/>Versioning, RBAC, Scores)"]
        DB[("PostgreSQL<br/>+ pgvector [Reco.]")]
        FS[("Stockage CV<br/>& pièces [Reco.]")]
    end

    subgraph AI["Couche Agentic AI (Orchestrée)"]
        ORCH["Orchestrateur<br/>(Routeur + RBAC +<br/>Human-in-the-Loop)"]
        A1["Agent Besoin &<br/>Fiche de poste"]
        A2["Agent RAG &<br/>Présélection CV"]
        A3["Agent Planification &<br/>Reprogrammation"]
        A4["Agent Questions &<br/>Synthèse divergences"]
    end

    Actors --> FE
    FE <--> BE
    BE <--> DB
    BE <--> FS
    FE <--> ORCH
    ORCH --> A1 & A2 & A3 & A4
    A1 & A2 & A3 & A4 <-->|"Appels API signés<br/>avec rôle user"| BE
    A2 <--> DB
```

---

## 1. Analyse et compréhension du processus actuel

### 1.1 Fil conducteur (de bout en bout)

Doxa souhaite digitaliser l'ensemble de son processus de recrutement depuis **l'expression du besoin par un manager** jusqu'à **l'enregistrement par la DRH de la décision finale doublement validée (DRH + manager)** (`CDC p. 2–4`). L'audit interne révèle quatre maux structurels : **informations dispersées** (fichiers Excel, dossiers partagés), **décisions mal documentées** (audit impossible à 6 mois), **coordination défaillante** et **accès non contrôlés aux données confidentielles** (`CDC p. 2`, `Annexe p. 4–7`).

### 1.2 Cartographie des 9 étapes et des boucles de retour

```mermaid
flowchart TD
    E1["1. Expression du besoin<br/>(Manager)"] --> E2["2. Examen & lancement<br/>(DRH)"]
    E2 -. "Demander des précisions<br/>(≠ refus !)" .-> E1
    E2 -- "Accord = Non" --> END1(["Demande refusée"])
    E2 -- "Accord = Oui" --> E3["3. Définition du profil / Offre<br/>(Recruteur)"]
    E3 --> E4["4. Stratégie de recherche<br/>(Recruteur → DRH valide)<br/>[Interne uniquement, CDC p. 7]"]
    E4 --> E5["5. Réception & classement CV<br/>(Recruteur — CV pré-chargés)"]
    E5 --> E6["6. Présélection + motifs<br/>(Recruteur, avis Manager optionnel)"]
    E6 -- "Non" --> END2(["Candidature écartée"])
    E6 -- "Oui" --> E7["7. Évaluation<br/>(Éval. interne planifie → Candidat confirme<br/>→ Éval. opérationnels notent sur grille)"]
    E7 --> E8["8. Synthèse des évaluations<br/>(Recruteur)"]
    E8 --> E9["9. Examen & Décision finale<br/>(DRH + Manager — double validation)"]
    E9 -. "Dossier insuffisant :<br/>demander complément (CDC p. 6)" .-> E7
    E9 -- "Validé par les 2" --> END3(["Décision finale enregistrée par DRH<br/>(Retenu ou Aucun retenu)"])
```

*(Source : `CDC p. 3–4` et schéma `CDC p. 6`)*

### 1.3 Acteurs, rôles, interactions et irritants terrain

| Acteur | Rôle officiel (`CDC p. 5`) | Interactions clés | Problèmes concrets relevés (`Annexe`) |
|---|---|---|---|
| **Responsable de structure (Manager)** | Exprime le besoin (missions, compétences, nb de postes), participe à l'examen des sélectionnés, **prépare la grille d'évaluation**. | Transmet à la DRH ; répond aux précisions ; conseille le recruteur en présélection ; **co-valide** la décision finale avec la DRH. | Doit appeler les RH pour suivre l'avancement ; confond demande renvoyée pour précision et annulation ; croit son accord suffisant ; sur-spécifie parfois (ex. CRM apprenable, 3 ans d'exp. alors que son meilleur commercial avait 1 an) *(Nassim, p. 3)*. |
| **DRH** | Examine les demandes, autorise/refuse, valide profil & stratégie de recherche, enregistre la décision finale. | Dialogue avec Manager (précisions, double validation), Recruteur (stratégie, synthèse, compléments). | Malentendu récurrent précision ≠ refus ; fiches modifiées sans versionnement ; 2 candidats évalués sur des critères différents ; 3–4 personnes à solliciter pour reconstituer un recrutement de 6 mois *(Samira, p. 5)*. |
| **Recruteur interne** | Rédige l'offre depuis le besoin validé, propose les canaux, classe/présélectionne les CV, transmet la synthèse et gère les compléments. | Reçoit de DRH/Manager ; soumet stratégie à DRH ; consulte Manager en cas de doute ; transmet dossiers évalués à DRH. | 8 recrutements simultanés sur Excel ; ~300 CV/offre avec faux positifs par mots-clés (formation 2 jours vs vraie expérience projet banque/Power BI) ; motifs de rejet non renseignés faute de temps ; formats de notes hétérogènes *(Inès, p. 4)*. |
| **Évaluateur interne** | Organise les évaluations, désigne les évaluateurs selon les compétences à apprécier, établit le calendrier. | Assigne les évaluateurs opérationnels ; propose/reprogramme créneaux avec le candidat ; reçoit demandes de complément. | *(Pas de témoignage dédié dans l'Annexe — point de vigilance)* : absorbait mal la réorganisation urgente *(Mehdi, p. 6 ; Sarah, p. 7)*. |
| **Évaluateur opérationnel** | Conduit entretiens/tests/mises en situation, apprécie selon les critères retenus, consigne ses observations dans une grille. | Consulte CV + exigences + compétences assignées ; soumet grille ; signale une indisponibilité. | Biais/critères implicites non calibrés (raisonnement vs réponse finale) ; désaccord avec le manager car pas les mêmes compétences évaluées ; **2 candidats venus malgré annulation le matin** ; accès persistant aux CV d'une campagne de **l'année précédente** *(Mehdi, p. 6)*. |
| **Candidat** | Répond à une offre (multi-candidatures possibles), transmet son dossier (CV + pièces adaptées par offre), participe aux entretiens. | Confirme ou demande le report d'un créneau ; reçoit lieu, heure et type d'évaluation. | **Postule à 2 offres** avec 2 dossiers adaptés ; rappelée pour absence à l'ancien créneau après report confirmé ; convoquée sans savoir le format (RH/test/manager) ; opacité totale sur l'avancement d'une des 2 candidatures *(Sarah, p. 7)*. |

### 1.4 Nature des tâches par étape

| Étape | Nature actuelle | Cible de digitalisation / automatisation |
|---|---|---|
| **1. Expression besoin** | Manuelle, parfois floue/incomplète | Formulaire structuré (indispensables vs acquérables) + **aide IA** à la clarification (`CDC p. 8 #1`) |
| **2. Examen DRH** | Manuelle, échanges informels | Workflow à statuts explicites (`À compléter` ≠ `Refusée`) + historique horodaté |
| **3. Offre & profil** | Répétitive (copier-coller depuis la demande) | **Pré-remplissage / génération assistée** depuis la demande validée + **versionnement immuable** (`v1.0`, `v1.1`...) |
| **4. Stratégie recherche** | Manuelle | Formulaire de choix de canaux (interne, jobboards, réseaux, cabinet) + validation DRH (sans diffusion externe) |
| **5. Dossiers / CV** | Manuelle, dispersée | Stockage centralisé, typé par offre (CV + lettre + diplômes), accès strict par rôle & campagne |
| **6. Présélection (~300 CV)** | **Très répétitive, chronophage, erreur mots-clés** | **RAG sémantique avec citations** + score d'adéquation *assistif* + saisie rapide du motif de rejet |
| **7. Planification / Évaluation** | **Complexe, source de désynchronisations critiques** | Assignation structurée + confirmation candidat + **agent d'orchestration / reprogrammation** + grille standardisée par compétence + **génération de questions ciblées** |
| **8. Synthèse** | Répétitive, comparaison difficile | **Calcul déterministe des scores & classement** + **synthèse IA** des remarques libres & détection d'écarts |
| **9. Décision finale** | Mal tracée, double accord implicite | Double validation explicite (Manager + DRH), demande de complément bouclée, journal d'audit complet |

### 1.5 Synthèse des problèmes et besoins prioritaires

1. **Source unique de vérité** : remplacer Excel et dossiers partagés pour stopper les désynchronisations (report de Sarah, désistement de Mehdi, 8 offres d'Inès).
2. **Traçabilité & Auditabilité** : journaliser *qui, quoi, quand, pourquoi, sur quelle version de fiche/grille* (`CDC p. 4, 7, 10` ; `Samira p. 5`).
3. **Standardisation & Versionnement** : figer la version de la fiche de poste et de la grille d'évaluation pour garantir l'équité entre candidats (`Samira p. 5`, `Inès p. 4`, `Mehdi p. 6`).
4. **Sécurité & RBAC temporel** : restreindre strictement l'accès aux CV/dossiers au rôle, à l'offre assignée et à la durée active de la mission d'évaluation (`CDC p. 2, 10` ; `Mehdi p. 6`).
5. **Clarté des statuts & communication** : distinguer `En attente de précisions` / `Refusée` (`Nassim`/`Samira`), exposer la nature de l'entretien et l'avancement réel (`Sarah p. 7`).
6. **Aide cognitive face au volume et à la coordination** : filtrage sémantique sur gros volumes de CV (`Inès`, `CDC p. 8 #2`), reprogrammation sous contraintes (`Mehdi`/`Sarah`, `CDC p. 8 #3`), détection des divergences (`Samira`/`Mehdi`, `CDC p. 8 #4`).

---

## 2. Identification des fonctionnalités (MVP vs Secondaire & Classique vs IA)

> **Principe directeur** : En **30 h chrono**, un flux complet, propre et fiable bat une plateforme sur-dimensionnée à moitié cassée. Tout ce qui est **calcul, droit d'accès, état, conflit de créneau, rétention et audit** reste **100 % déterministe (classique)** ; l'IA agentique intervient **uniquement** là où le texte libre, le volume sémantique, la recherche documentaire ou l'enchaînement multi-outils apportent une vraie valeur.

### 2.1 Fonctionnalités essentielles (MVP — Indispensables)

| ID | Fonctionnalité | Besoin / source | Approche | Priorité |
|---|---|---|---|---|
| **F01** | **Authentification & RBAC strict par rôle, offre et période** (accès évaluateur coupé dès clôture de l'offre par le recruteur + **purge/expiration des candidatures évaluées au bout d'1 an max**) | Sécurité données candidats (`CDC p. 2, 10` ; `Mehdi p. 6`) + règle métier validée | **Classique** | Indispensable |
| **F02** | **6 espaces dédiés** avec navigation & actions conditionnées au rôle et à l'étape | `CDC p. 7, 9` | **Classique** | Indispensable |
| **F03** | **Formulaire d'expression de besoin structuré** (motif : départ/création/hausse, missions, lieu, délai, nb postes, **compétences indispensables vs acquérables**) | `CDC p. 3, 8 #1` ; `Nassim`, `Samira` | **Classique** | Indispensable |
| **F04** | **Validation DRH avec 3 issues explicites** : `Approuver`, `Demander des précisions` (≠ refus, avec commentaire + notif Manager), `Refuser` | `CDC p. 3, 6` ; `Nassim`, `Samira` | **Classique** | Indispensable |
| **F05** | **Fiche de poste / offre & versionnement immuable** (`v1.0`, `v1.1`…) rattaché aux évaluations et gelé à l'évaluation | `CDC p. 3` ; `Samira p. 5` (audit version) | **Classique** | Indispensable |
| **F06** | **Stratégie de recherche interne** (choix des canaux : interne, plateformes, réseaux, cabinet + validation DRH, **sans publication externe**) | `CDC p. 3, 7` ; arbitrage validé | **Classique** | Indispensable |
| **F07** | **Référentiel des dossiers pré-chargés** (CV + lettre + diplômes, **relation N-N** : 1 candidat → N candidatures distinctes avec pièces dédiées) | `CDC p. 3, 7` ; `Sarah p. 7` | **Classique** | Indispensable |
| **F08** | **Présélection avec motifs obligatoires/structurés** (`Retenue` / `Écartée` + motif + sollicitation avis Manager optionnelle) | `CDC p. 3, 4` ; `Inès p. 4` | **Classique** | Indispensable |
| **F09** | **Grille d'évaluation standardisée par compétence** (liée à la version de la fiche, échelle uniforme, distinction critères techniques vs raisonnement, notes + observations) | `CDC p. 4, 5` ; `Samira`, `Inès`, `Mehdi` | **Classique** | Indispensable |
| **F10** | **Planification des entretiens, emails + mini-page magic link Candidat** (désignation évaluateurs par compétence, type d'entretien : RH/technique/test/manager, **3–5 créneaux compatibles anonymisés** proposés par email → choix/confirm/report en 1 clic sans compte, transaction atomique `409 Conflict`, statut unique anti-doublon) | `CDC p. 4, 5, 7` ; `Mehdi`, `Sarah` | **Classique** | Indispensable |
| **F11** | **Signalement d'indisponibilité** par l'évaluateur opérationnel + notification immédiate à l'évaluateur interne (seul habilité à reprogrammer), au recruteur (suivi) et aux candidats concernés | `CDC p. 4–6, 11` ; `Mehdi`, `Sarah` *(erratum `CDC p. 8`)* | **Classique** | Indispensable |
| **F12** | **Calcul déterministe des scores pondérés & classement chiffré** des candidats à partir des grilles validées | Synthèse comparable & auditable (`CDC p. 4` ; `Inès`, `Samira`) | **Classique** *(jamais LLM)* | Indispensable |
| **F13** | **Décision finale à double validation explicite (DRH + Manager)** (`Retenir`, `Aucun retenu`, `Demander complément` bouclant vers étape 7) | `CDC p. 4, 6` ; `Nassim`, `Samira` | **Classique** | Indispensable |
| **F14** | **Journal d'audit immuable & reconstitution chronologique** (qui, quoi, quand, motif, version fiche/grille) + **rétention 1 an max des candidatures évaluées** (`retention_expires_at` + action/job de purge) | `CDC p. 4, 7, 10` ; `Samira` (audit 6 mois) + règle validée | **Classique** | Indispensable |
| **F15** | **Assistant RAG sur les documents autorisés** (recherche sémantique de CV/dossiers filtrée par RBAC, **citation exacte des passages**, distinction expérience réelle vs formation courte) | `CDC p. 11 #1`, `CDC p. 8 #2` ; `Inès` (Power BI / banque) | **IA Agentique (RAG)** | Indispensable |
| **F16** | **Chatbot d'actions avec confirmation obligatoire (Human-in-the-Loop)** (ex. reprogrammer suite à désistement, lister dossiers, solliciter un complément) | `CDC p. 11 #2` ; `CDC p. 8 #3` | **IA Agentique (Tool-calling)** | Indispensable |
| **F17** | **Orchestration multi-étapes (planification d'entretiens)** : identifier compétences → trouver évaluateurs compétents → vérifier dispos → proposer planning (ou alternative) → **valider** → générer des **questions d'entretien ciblées** pour chaque évaluateur opérationnel | `CDC p. 11 #3` | **IA Agentique (Orchestration)** | Indispensable |

### 2.2 Fonctionnalités importantes / secondaires (pour couvrir les 4 pistes p. 8 & polir la démo)

| ID | Fonctionnalité | Besoin / source | Approche | Priorité |
|---|---|---|---|---|
| **F18** | **Aide IA à la formulation du besoin & génération d'offre** : transformer un besoin vague (« développeur polyvalent ») en missions claires + suggestion *indispensable vs acquérable* + brouillon d'annonce depuis le besoin validé | `CDC p. 8 #1`, étape 3 ; `Nassim`, `Samira` | **IA Agentique** *(Agent 1)* | Importante *(en 30 h : 1 appel LLM structuré JSON, sans multi-tours)* |
| **F19** | **Pré-analyse / scoring sémantique assistif sur gros volumes de CV** (batch top-N classé avec justification & citations pour accélérer Inès) | `CDC p. 8 #2` ; `Inès` (~300 CV) | **IA Agentique** *(extension Agent 2)* | Importante *(en 30 h : exécuté sur le dataset fourni & mis en cache)* |
| **F20** | **Synthèse IA comparative & détection de divergences** (comparer commentaires libres Manager vs Évaluateurs, repérer contradictions & points à vérifier avant décision DRH) | `CDC p. 8 #4` ; `Samira`, `Mehdi` | **IA Agentique** *(extension Agent 4)* | Importante |
| **F21** | **Emails transactionnels (`Mailpit`) + frise de suivi sur la mini-page magic link** (reçue, en cours d'examen, entretien proposé/reprogrammé avec *« annule l'ancien créneau »* + type/lieu/consignes, décision finale — gère multi-candidatures par email) | `Sarah p. 7` ; transparence | **Classique** | Importante |
| **F22** | **Centre de notifications interne** (in-app ; alertes précisions, indisponibilités, reports/choix de créneau, double validation en attente) | `Nassim`, `Mehdi`, `Sarah` | **Classique** | Importante |
| **F23** | **Export PDF du dossier d'audit / compte-rendu de recrutement** | Audit à 6 mois (`Samira p. 5`) | **Classique** | Optionnelle `[Reco.]` |
| **F24** | **Comparateur côte-à-côte visuel de 2 versions de fiche de poste (diff)** | `Samira p. 5` (modifications en cours) | **Classique** | Optionnelle `[Reco.]` |
| **F25** | **SMS / SMTP production externe / synchronisation calendrier externe (Google/Outlook)** | Utile terrain mais hors MVP (`Mailpit` utilisé en démo 30 h) | **Classique** | Optionnelle *(hors MVP 30 h)* `[Reco.]` |
| **F26** | **Anonymisation optionnelle des CV à l'évaluation** | Réduction biais | **Classique** | Optionnelle `[Reco.]` |

### 2.3 Architecture Agentic AI justifiée (4 agents + 1 orchestrateur — zéro IA artificielle)

```mermaid
flowchart TD
    U["Requête utilisateur (rôle + JWT)"] --> O["Orchestrateur (Superviseur)<br/>• Vérifie rôle & droits autorisés<br/>• Décompose en sous-tâches<br/>• Exige confirmation avant toute écriture"]
    O --> A1["1. Agent Besoin & Fiche<br/>(Manager / Recruteur)<br/>• Clarifie poste vague<br/>• Propose indispensables vs acquérables<br/>• Rédige brouillon d'annonce"]
    O --> A2["2. Agent RAG & Présélection<br/>(Recruteur / Éval. op. sur ses CV)<br/>• Recherche sémantique filtrée RBAC<br/>• Cite passages exacts des CV<br/>• Flagge formation courte vs exp. projet"]
    O --> A3["3. Agent Planification<br/>(Éval. interne / notif Recruteur)<br/>• Lit compétences, évaluateurs, dispos<br/>• Propose planning & alternatives<br/>• Reprogramme après confirmation"]
    O --> A4["4. Agent Questions & Synthèse<br/>(Éval. op. / Recruteur / DRH)<br/>• Génère guide d'entretien par compétence<br/>• Compare remarques libres & signale<br/>  divergences / points à vérifier"]

    A1 & A2 & A3 & A4 --> Guard["Garde-fou HITL<br/>(Confirmation explicite UI<br/>avant POST/PATCH/DELETE)"]
    Guard --> BE["API Backend Doxa<br/>(RBAC + Validation + Audit)"]
```

| Composant | Pourquoi de l'IA agentique (et non un `if/else`) ? | Ce qu'il ne fait PAS (délégué au Backend) |
|---|---|---|
| **Orchestrateur** | Router une demande multi-intentions en langage naturel, chaîner des outils conditionnellement selon les résultats (`CDC p. 11 #3`). | Ne contourne jamais le RBAC ; ne modifie jamais la DB directement sans validation humaine. |
| **Agent 1 : Besoin & Fiche** | Compréhension sémantique d'un besoin vague (« développeur polyvalent »), reformulation métier et structuration (`CDC p. 8 #1`). | Ne valide pas la demande à la place de la DRH ; ne publie pas d'offre en externe. |
| **Agent 2 : RAG & Présélection** | Compréhension contextuelle des CV PDF (distinguer projet bancaire réel vs formation de 2 jours, `Inès p. 4`), citations vérifiables (`CDC p. 11 #1`). | Ne rejette **jamais** un candidat automatiquement sans validation du recruteur. |
| **Agent 3 : Planification** | Gestion conversationnelle multi-tours (collecte infos manquantes, compréhension des contraintes libres candidat type *« jeudi matin »*, repli si indisponibilité, `CDC p. 11 #2–3`). | Le calcul pur des **créneaux libres** / chevauchements et la **réservation atomique (`409 Conflict`)** sont des **algorithmes déterministes** Backend exposés en *tools* et sur le magic link candidat. |
| **Agent 4 : Questions & Synthèse** | Génération de questions ciblées par compétence/CV ; analyse sémantique des commentaires libres divergents (`Mehdi`/`Samira`, `CDC p. 8 #4`). | **Le calcul de la note globale pondérée et du rang chiffré est 100 % Backend déterministe.** |

> **Conformité `CDC p. 11`** : L'assistant sert en priorité **Recruteur interne, Évaluateur interne et Évaluateurs opérationnels** (F15–F17). Les extensions légères vers **Manager** (`Agent 1` en mode aide à la saisie) et **DRH** (`Agent 4` en mode synthèse des divergences) sont des **`[Recommandations]`** directement reliées aux pistes `CDC p. 8 #1` et `#4` demandées par l'équipe. **Aucun accès IA interne pour le Candidat** (risque de fuite de données confidentielles — sécurité prioritaire).

---

## 3. Analyse des problématiques, ambiguïtés, défis et risques

### 3.1 Ambiguïtés et manques repérés dans le CDC et l'Annexe

| # | Ambiguïté / information manquante | Source | Impact si non tranché | Décision / hypothèse recommandée |
|---|---|---|---|---|
| **A1** | **Erratum CDC `p. 8` sur la réorganisation des entretiens** : le texte `p. 8` cite le *recruteur* (et Mehdi prévient Inès), alors que `p. 4–6` et `p. 11` désignent l'*évaluateur interne*. | `CDC p. 4–6, 8, 11` ; `Annexe p. 6` | Conflit RBAC & écrans dupliqués | **Confirmé (erratum des auteurs du CDC)** : seul l'**évaluateur interne** planifie et réorganise les entretiens. Le **recruteur** reste en lecture seule et reçoit les notifications. |
| **A2** | **Place de l'étape 4 (stratégie de diffusion)** alors que « diffusion externe hors périmètre » (`p. 7`) et schéma `p. 6` la saute. | `CDC p. 3, 6, 7` | Incohérence workflow 8 vs 9 étapes | **Validé** : Étape 4 conservée en interne (choix des canaux + validation DRH, aucune API externe). |
| **A3** | **Qui prépare et fige la grille d'évaluation ?** `CDC p. 5` dit *Manager* ; `CDC p. 4` dit que les évaluateurs renseignent une grille ; `Annexe` évoque des critères divergents. | `CDC p. 4, 5` ; `Annexe p. 4–6` | Évaluations incomparables | **Validé** : le Manager propose les critères (liés à *indispensable/acquérable*) → la DRH valide avec le profil → **grille figée par version** → les évaluateurs la remplissent uniquement. |
| **A4** | **Rôle exact de l'évaluateur interne** : aucun entretien dans l'Annexe (alors que 5 autres rôles sont illustrés). | `Annexe p. 2–7` | UX potentiellement moins réaliste | S'appuyer sur `CDC p. 4–6, 11` : vue calendrier global des entretiens, matrice compétences↔évaluateurs, gestion des désistements et demandes de complément. |
| **A5** | **Règles de double validation finale** : que se passe-t-il en cas de désaccord DRH vs Manager (un dit Oui, l'autre Non) ? | `CDC p. 4` | Blocage infini à l'étape 9 | **`[Recommandation]`** : 3 actions explicites par acteur (`Valider`, `Refuser`, `Demander complément`) ; clôture uniquement si accord commun ; alerte de médiation DRH si désaccord persistant. |
| **A6** | **Clôture de l'offre, expiration d'accès et rétention** : qui clôt la campagne, quand l'évaluateur perd-il l'accès, combien de temps garde-t-on les candidatures évaluées ? | `Annexe Mehdi p. 6`, `Samira p. 5` | Fuite de données ou non-conformité rétention | **Validé** : le **recruteur** déclenche la clôture de l'offre (`OPEN → CLOSED`) → révocation immédiate de l'accès des évaluateurs opérationnels aux CV de l'offre. Historique des **candidatures évaluées conservé 1 an max** (couvre l'audit 6 mois de Samira et exclut les données de l'an dernier dénoncées par Mehdi). |
| **A7** | **Absence d'exigences chiffrées de volume/format** : formats autorisés, langue (FR/EN ?), volume exact du dataset de test. | `CDC` & `Annexe` | Dimensionnement RAG & parsing | **Validé** : un **dataset de test est déjà disponible** ; vérifier à H0 son format, son encodage et les métadonnées (offre, candidat, date d'évaluation pour tester la règle d'1 an). |
| **A8** | **Gestion des pièces multiples du candidat** (CV + lettre + diplômes) : obligatoires ou optionnelles selon l'offre ? | `CDC p. 3` ; `Sarah p. 7` | Modèle DB rigide | Stocker une liste typée de `documents` par `candidature` (pas par `candidat` seul, pour gérer les CV adaptés par offre comme Sarah !). |
| **A9** | **Coquille `CDC p. 7`** : « l'évaluateur le candidat » | `CDC p. 7` | Confusion 5 vs 6 espaces | Ce sont bien **6 espaces distincts** : Manager, DRH, Recruteur, Évaluateur interne, Évaluateur opérationnel, Candidat. |

### 3.2 Défis techniques, métier et organisationnels (sprint intensif 30 h)

- **Techniques** :
  - **Isolation RBAC dans le RAG** : empêcher qu'un prompt malin ou une recherche sémantique remonte le CV d'un autre poste ou d'une campagne passée → **filtrage métadonnées obligatoire (`offer_id`, `allowed_user_ids`, `active=true`) côté Backend avant même d'interroger `pgvector`**.
  - **Hallucinations & faux positifs RAG** : exiger des **citations littérales vérifiables** (nom du document + extrait) et distinguer explicitement durée/contexte (projet en entreprise vs certificat court).
  - **Fiabilité du *tool-calling* multi-tours** : éviter les boucles infinies et garantir que toute action mutative renvoie une *proposition structurée (diff)* validée en 1 clic par l'utilisateur avant écriture.
  - **Latence & coûts LLM** : mettre en cache les embeddings et les pré-analyses de CV dès le seed de démo pour que le jury n'attende pas 3 minutes pendant le pitch.
  - **Concurrence / état frais (stale data)** : rafraîchir automatiquement les vues après action d'un autre acteur (ex. report de Sarah immédiatement visible chez l'évaluateur interne et l'évaluateur opérationnel).
- **Métier** :
  - Résistance au changement face aux outils familiers (Excel pour Inès, jugement subjectif pour Mehdi) → montrer un gain immédiat visible (moins de clics, grille simple, motifs pré-remplis).
  - Éviter l'effet « boîte noire IA » qui déciderait qui embaucher → **l'humain décide toujours**, l'IA propose, cite et alerte.
- **Organisationnels (équipe de 8 / 4 binômes en 30 h)** :
  - **Effet entonnoir Backend** : si l'API tarde, Frontend et Agentic AI sont bloqués → **geler les contrats OpenAPI + mapper le dataset existant dès H0–H2** (et utiliser des mocks en parallèle).
  - **Divergence Maquettes Figma vs Code Frontend** : figer un design system minimaliste (tokens + 8–10 composants clés) avant de dessiner les 6 espaces complets.
  - **Over-engineering multi-agents** : limiter à **4 agents bien délimités** plutôt qu'un graphe complexe difficile à déboguer le jour J.

### 3.3 Risques majeurs et mitigation

| Risque | Probabilité | Impact | Mitigation concrète (sprint court) |
|---|---|---|---|
| **R1. Fuite de données via le RAG** | Moyenne | Critique | Filtrage SQL/RBAC **avant** la recherche vectorielle ; l'agent ne reçoit jamais de clé admin, il transfère le JWT de l'utilisateur connecté au Backend. |
| **R2. Intégration IA/Backend non finie avant la démo** | Élevée | Élevé | Commencer par un **vertical slice** bout-en-bout (1 offre + 1 candidat + 1 RAG + 1 reprogrammation) dès **H12**, avant d'élargir aux fonctionnalités P1. |
| **R3. Démo cassée par une latence ou panne API LLM** | Moyenne | Élevé | Pré-indexer les CV du dataset ; timeouts courts + messages d'erreur propres ; script de démo testé à blanc sur scénario réel (données de l'Annexe). |
| **R4. Dispersion sur les 6 espaces UX** | Élevée | Moyen | Concevoir **1 shell applicatif commun** avec sidebar/actions pilotées dynamiquement par le rôle + tableaux réutilisables (au lieu de 6 apps différentes). |
| **R5. Incohérence calcul score vs IA** | Faible | Élevé | Séparer visuellement **Score officiel (calcul grille Backend)** et **Analyse IA (synthèse + alertes divergences)**. |

---

## 4. Stack technique recommandée `[Recommandation hackathon 30 h]`

> Choisie pour **maximiser la vélocité** d'une équipe de 8, mutualiser Python entre Backend et Agentic AI, et garantir un RAG filtré RBAC sans infrastructure lourde. *(Les responsabilités ci-dessous restent adaptables si l'équipe préfère Node/Express ou Django.)*

| Pôle | Stack recommandée | Justification |
|---|---|---|
| **Backend** | **FastAPI (Python)** + **SQLAlchemy** + **PostgreSQL** (`pgvector`) + **Alembic** + JWT (`python-jose` / `passlib`) | Auto-génère **Swagger / OpenAPI** (contrat immédiat pour Frontend et IA) ; une seule base DB pour relationnel + vecteurs (filtrage RBAC trivial en SQL!). |
| **Frontend** | **React + TypeScript + Vite** (ou Next.js App Router) + **Tailwind CSS** + **shadcn/ui** + **TanStack Query** | Composants accessibles prêts à l'emploi, gestion cache/invalidation idéale après actions inter-acteurs, typage strict aligné sur OpenAPI. |
| **Agentic AI** | **Python** + **LangGraph** (ou orchestration structurée function-calling) + LLM avec *structured outputs* (JSON Schema) + embeddings (API ou local léger) | Contrôle déterministe des transitions, *checkpoints* natifs pour **Human-in-the-Loop (interrupt/resume)**, réutilisation directe des schémas Pydantic du Backend. |
| **UI/UX Design** | **Figma** (Variables, Auto-layout, Composants & Variantes, Prototype interactif) | Exigé explicitement par `CDC p. 9`. |
| **Stockage fichiers & infra** | Volume local / MinIO / S3 compatible + **`Mailpit`** (capture emails live sans SMTP externe) + **Docker Compose** (1 commande `up` pour toute l'équipe) | Aucune config manuelle ni blocage anti-spam le jour de la démo. |

---

## 5. Répartition détaillée du travail entre les 4 binômes (8 personnes)

### 5.1 UI/UX Design (2 personnes)
*Exigences source : `CDC p. 9` — tous les écrans, états particuliers, prototype interactif Figma, pages par utilisateur, composants/variantes.*

- **UX-A (Système de design, Architecture & Acteurs stratégiques)** :
  - **Design System Figma** : tokens (couleurs, typographie, espacements, badges de statut explicites : `À compléter` en ambre ≠ `Refusée` en rouge !), bibliothèque de composants/variantes (cartes candidat, badges rôles, tableau filtrable, timeline d'audit, modale de confirmation IA, bandeaux alerte/vide/chargement/erreur).
  - **Parcours & wireframes** des espaces **Manager** (expression besoin structuré + indispensables/acquérables + aide IA + double validation + suivi clair) et **DRH** (file de validation 3 issues, validation stratégie, comparaison divergences IA + score officiel, décision finale, journal d'audit & historique de versions).
- **UX-B (Acteurs opérationnels, Candidat & Expérience IA)** :
  - **Parcours & wireframes** des espaces **Recruteur** (board multi-offres pour gérer 8 recrutements, fiche versionnée, stratégie canaux, présélection CV avec citations RAG + motif rejet, synthèse), **Évaluateur interne** (calendrier global, matrice compétences↔évaluateurs, workflow désistement/reprogrammation), **Évaluateur opérationnel** (détail mission, CV autorisé avec mention d'expiration, grille standardisée, questions IA, bouton *Indisponible*), **Candidat léger** (templates **emails transactionnels** + **1 mini-page magic link mobile-first** sans compte : frise 4 étapes + choix/confirmation parmi 3–5 créneaux anonymisés).
  - **États limites & UI de l'assistant IA** : tiroir latéral / panneau chat avec état *réflexion*, *citations cliquables sur extrait CV*, **carte de confirmation avant écriture** (*Proposer / Modifier / Annuler*), conflits de planning, demande incomplète, absence de résultats, modification de décision, accès expiré (`Mehdi`).
- **Livrable Figma** : fichier organisé en **pages/sections distinctes par acteur** + `Design System` + `Prototype interactif` illustrant le parcours complet + les interactions IA (scénarios RAG & reprogrammation).

### 5.2 Backend Development (2 personnes)
*Exigences source : `CDC p. 10` — modèle de données, auth/RBAC, règles de transition, audit, documents, API pour Frontend & IA.*

- **BE-A (Socle, Sécurité, Workflow & Audit)** :
  - **Modèle de données PostgreSQL + migrations** : `users`, `roles`, `departments`, `recruitment_requests`, `job_offers` (`closed_by`, `closed_at`) + **`job_offer_versions`** (immuable !), `evaluation_grids` (proposées par Manager, validées & figées par DRH, liées à la version), `recruitment_strategies`, `candidates`, `applications` (N-N : 1 candidat → N offres, + **`retention_expires_at`** = `evaluated_at + 1 an`), `documents`, `preselection_decisions`, `interviews`, `evaluator_assignments`, `evaluations` + `evaluation_scores`, `availability_slots`, `final_decisions` (double validation Manager + DRH), `notifications`, **`audit_logs`** (append-only).
  - **Authentification JWT & Middleware RBAC fin** (vérification *rôle + appartenance à l'offre + offre non clôturée pour les évaluateurs opérationnels + `retention_expires_at > NOW()`*).
  - **Machine à états stricte des 9 étapes** : validation des transitions autorisées, distinction `NEEDS_CLARIFICATION` ≠ `REJECTED`, boucle `COMPLEMENT_REQUESTED` → étape 7, double validation obligatoire avant clôture étape 9, **action explicite `Clôturer l'offre` réservée au recruteur** (déclenchant la coupure d'accès évaluateurs).
  - **Journalisation automatique (`audit_logs`) & politique de rétention 1 an** : trace chaque transition/décision (acteur, horodatage, version fiche/grille, motif, diff) + **tâche/endpoint de purge (suppression ou anonymisation) des candidatures évaluées > 1 an** (traçable dans la démo).
- **BE-B (Métier, Documents, Planning, Scores & API IA)** :
  - **CRUD & filtres/tri/pagination** sur offres, candidatures, entretiens, grilles, notifications.
  - **Gestion documentaire & stockage sécurisé** : téléchargement signé/protégé RBAC + **endpoint d'indexation/extraction texte** pour le binôme IA + **endpoint de recherche vectorielle sécurisée (`pgvector`)** filtrée par droits *avant* retour.
  - **Moteur déterministe de planning, choix créneaux & notifications emails** : recherche de 3–5 créneaux libres anonymisés croisant dispos évaluateurs compétents ; **génération de tokens signés magic link** ; sélection atomique côté candidat (`409 Conflict` anti double-booking) ; **envoi emails via `Mailpit`** à chaque changement d'étape (reçue, entretien proposé/reprogrammé *annule ancien créneau*, décision finale).
  - **Moteur déterministe de calcul des scores & classement** : agrégation pondérée selon la grille figée, détection brute d'écarts de notes entre évaluateurs (ex. écart ≥ seuil configurable).
  - **Endpoints dédiés "Tools IA"** (idempotents, mode `dry_run=true` pour prévisualisation avant confirmation HITL !).
  - **Script d'import / seed depuis le dataset existant** : inspection rapide, mapping sur le schéma DB (offres, candidatures N-N, pièces, dates d'évaluation — en incluant au moins une candidature > 1 an ou expirée simulée pour démontrer la règle de rétention/purge et une offre clôturée pour `Mehdi`).

### 5.3 Frontend Development (2 personnes)
*Exigences source : `CDC p. 9` — architecture modulaire, RBAC dynamique, formulaires validés, recherche/tri/pagination, API, responsive, états UI.*

- **FE-A (Architecture, Auth, Shell RBAC, Manager & DRH)** :
  - **Socle & Design System codé** : routing protégé par rôle, client API typé (généré depuis OpenAPI), store/cache (`TanStack Query`), composants réutilisables (tableaux, filtres, badges statuts, modales, toasts, états *loading / error / empty*, responsive).
  - **Espace Manager** : formulaire besoin structuré (champs conditionnels par motif, liste *indispensables vs acquérables*, **proposition des critères de la grille d'évaluation**, intégration panneau aide IA), réponse aux demandes de précisions, consultation dossiers présélectionnés, **validation finale** & suivi visuel des étapes.
  - **Espace DRH** : tableau de bord demandes à examiner (3 actions claires), **validation & gel de la grille d'évaluation** avec le profil, validation stratégie canaux, vue décision finale avec **score officiel + synthèse IA des divergences**, badge de version de fiche, **timeline d'audit complète** (incluant date d'expiration 1 an).
- **FE-B (Recruteur, Évaluateur interne, Évaluateur op., Candidat & Widget IA)** :
  - **Espace Recruteur** : vue portefeuille multi-offres, éditeur fiche versionnée, saisie stratégie canaux, table de présélection (recherche/tri/filtre/pagination, visionneuse CV inline avec surlignage passages RAG, motif obligatoire d'écart), écran synthèse, **bouton `Clôturer l'offre`** (avec confirmation avertissant de la coupure immédiate des accès évaluateurs).
  - **Espace Évaluateur interne** : calendrier des entretiens (indicateurs conflits/désistements), assignation évaluateurs par compétence, gestion demandes de complément.
  - **Espace Évaluateur opérationnel** : agenda du jour, vue dossier autorisé (bandeau durée d'accès), grille d'évaluation dynamique par compétence, panneau *questions suggérées IA*, bouton *Signaler une indisponibilité*.
  - **Espace Candidat léger (sans compte — magic link)** : **1 mini-page responsive** accessible via token signé (`/c/:token`), affichant la frise d'avancement (multi-candidatures liées à l'email), le type/lieu/consignes d'entretien et le **sélecteur de 3–5 créneaux compatibles** (`Confirmer` / `Choisir un autre créneau` / `Contrainte libre`).
  - **Widget transversal Assistant IA** : chat contextuel (s'adapte au rôle & à l'offre ouverte), rendu des citations CV cliquables, **composant universel de carte d'action à confirmer (`Confirmer` / `Annuler`)** + rafraîchissement automatique du cache après confirmation.

### 5.4 Agentic AI (2 personnes)
*Exigences source : `CDC p. 11` — RAG avec citations, chatbot d'actions confirmées, orchestration multi-opérations ; extensions encadrées pour les pistes `CDC p. 8`.*

- **AI-A (Pipeline RAG & Agents Besoin / Présélection / Synthèse)** :
  - **Pipeline d'ingestion & chunking CV** (PDF → texte propre → découpage structuré par sections : *Expériences, Formations/Certifications, Compétences, Projets* — crucial pour distinguer **projet bancaire réel** vs **formation 2 jours Power BI** !), métadonnées strictes (`offer_id`, `application_id`, `section`, `page`).
  - **Agent 2 — RAG & Présélection (`F15`, `F19`)** : interrogation filtrée par RBAC via Backend, réponse justifiée avec **citations exactes** (document, extrait, section), mode batch de pré-classement sémantique avec flags (*« attention : mention Power BI uniquement en formation courte »*).
  - **Agent 1 — Besoin & Fiche (`F18`)** *(léger)* : transforme un brief court (« développeur polyvalent ») en JSON structuré (missions, indispensables, acquérables) + brouillon de fiche de poste depuis la demande validée.
  - **Agent 4 — Synthèse divergences (`F20`)** : compare les observations textuelles libres des évaluateurs et du manager (ex. Mehdi vs Manager) et génère les *points de divergence* & *questions à vérifier avant décision DRH*.
- **AI-B (Orchestrateur, Chatbot HITL, Planification & Questions d'entretien)** :
  - **Orchestrateur (Superviseur)** : routeur d'intention + gestion de mémoire conversationnelle (par session/utilisateur), injection stricte du contexte RBAC (`user_id`, `role`, `offer_id`) dans chaque appel d'outil.
  - **Outils (*Tools*) branchés sur l'API Backend** : recherche d'évaluateurs par compétence, lecture dispos/entretiens, détection conflits (`dry_run`), proposition de créneaux alternatifs, mise à jour entretien *(uniquement après validation)*, création notification.
  - **Agent 3 — Planification & Reprogrammation (`F16`, `F17`)** :
    - Scénario 1 (*désistement*) : recueille l'évaluateur et la plage → identifie entretiens impactés → propose créneaux alternatifs compatibles → **attend confirmation humaine** → exécute & notifie.
    - Scénario 2 (*orchestration complète*) : prend les candidats présélectionnés → identifie compétences à évaluer → trouve évaluateurs compétents & dispos → gère alternative si indisponibilité → soumet le planning à validation → **une fois validé**, déclenche **Agent 4** pour générer les **questions d'entretien ciblées** par évaluateur opérationnel et par candidat.
  - **Jeu de tests d'évaluation IA (sanity check démo)** : 5 requêtes RAG pièges (sur le dataset existant : faux positif formation courte, tentative cross-offre et offre clôturée bloquées RBAC, candidature > 1 an exclue), 1 désistement complet, 1 planification multi-candidats, 1 divergence d'avis.

---

## 6. Collaboration, dépendances et contrats d'interface

### 6.1 Matrice de collaboration par fonctionnalité clé

| Fonctionnalité | UI/UX | Backend | Frontend | Agentic AI |
|---|:---:|:---:|:---:|:---:|
| RBAC, 6 espaces & audit (`F01, F02, F14`) | Lead (parcours/états) | **Lead** (API/sécurité) | **Intégration** | Consommateur (JWT propagé) |
| Besoin structuré & fiche versionnée (`F03–F05, F18`) | Design | Stockage & versioning | Formulaire & diff | Agent 1 (suggestion JSON) |
| Dossiers N-N & RAG citations (`F07, F15, F19`) | Card citation + PDF | Stockage + filtre RBAC | Visionneuse + surlignage | **Lead** (chunking & RAG) |
| Planification & désistement (`F10, F11, F16, F17`) | UX conflits + confirm | Moteur dispos & notifs | Calendrier + confirm | **Lead** (orchestration) |
| Grille, scores & synthèse divergences (`F09, F12, F20`) | Tableau comparatif | **Calcul score déterministe** | Grille & vue décision | Agent 4 (divergences texte) |
| Double validation & suivi candidat (`F13, F21`) | Frise & modales | Machine à états | Écrans DRH/Mgr/Cand. | — *(pas d'IA requise)* |

### 6.2 Chaîne de dépendances critique

```mermaid
flowchart LR
    D1["H0–H2 : Cadrage commun<br/>• Statuts & machine à états<br/>• Schéma DB & OpenAPI v1<br/>• Design tokens Figma<br/>• Audit rapide du dataset existant"] --> BE1["BE : Auth + RBAC + DB + Import"]
    D1 --> UX1["UX : Composants + Écrans MVP<br/>(Manager, DRH, Recruteur)"]
    D1 --> AI1["AI : Pipeline RAG sur dataset<br/>(testé en local)"]
    BE1 --> FE1["FE : Shell RBAC +<br/>CRUD 9 étapes (mock→API)"]
    UX1 --> FE1
    BE1 --> AI2["AI : Tools branchés API<br/>(dry_run + confirm)"]
    UX1 --> UX2["UX : Écrans Éval./Candidat +<br/>UI confirmation IA"]
    UX2 --> FE2["FE : Calendrier, Grille, Candidat<br/>+ Widget Chat HITL"]
    AI1 & AI2 --> FE2
    FE1 & FE2 --> INT["Intégration bout-en-bout<br/>& Test des scénarios de démo"]
```

### 6.3 Contrats de synchronisation obligatoires (à geler avant de coder)

1. **Enum des statuts unique** (Backend ↔ Frontend ↔ UI/UX ↔ IA) :
   - Demande : `DRAFT` | `SUBMITTED` | `NEEDS_CLARIFICATION` | `APPROVED` | `REFUSED`
   - Offre : `DRAFT` | `STRATEGY_PENDING` | `OPEN` | `CLOSED`
   - Candidature : `RECEIVED` | `PRESELECTED` | `REJECTED` | `INTERVIEW_SCHEDULED` | `EVALUATED` | `COMPLEMENT_REQUESTED` | `FINAL_SELECTED` | `FINAL_NOT_SELECTED`
   - Entretien : `PROPOSED` | `CONFIRMED` | `RESCHEDULE_REQUESTED` | `CANCELLED_EVALUATOR` | `RESCHEDULED` | `COMPLETED`
2. **Contrat de réponse IA standardisé** (AI → Frontend) :
   ```json
   {
     "message": "Texte explicatif clair en français",
     "citations": [{ "document_id": "...", "filename": "...", "section": "Expériences", "excerpt": "..." }],
     "proposed_action": {
       "action_id": "uuid",
       "type": "RESCHEDULE_INTERVIEWS",
       "summary": "Reprogrammer 3 entretiens de Mehdi vers...",
       "payload": {},
       "requires_confirmation": true
     }
   }
   ```
3. **Politique de versionnement & import du dataset existant** : un seul dossier `/seed` contenant le mapping du dataset fourni (CV/pièces + comptes de démo des 6 rôles + disponibilités + dates d'évaluation pour vérifier la rétention d'1 an).

---

## 7. Priorisation, complexité et feuille de route (30 h chrono)

### 7.1 Matrice Priorité × Complexité (calibrée 30 h)

| Niveau | Fonctionnalités | Complexité | Faisabilité 30 h |
|---|---|:---:|:---:|
| **Indispensable (P0 — Cœur MVP)** | `F01` RBAC + clôture recruteur + rétention 1 an, `F02` 6 espaces, `F03` Besoin structuré, `F04` Validation 3 issues, `F05` Versionnement fiche, `F06` Stratégie interne, `F07` Dossiers N-N importés, `F08` Présélection+motifs, `F09` Grille (Manager propose / DRH fige), `F10` Planif/confirm candidat, `F11` Désistement+notifs, `F12` Calcul scores déterministe, `F13` Double validation, `F14` Audit log | Moyenne | **Élevée** (fondation non négociable) |
| **Indispensable IA (P0-IA — CDC p. 11)** | `F15` RAG avec citations + filtre RBAC/rétention, `F16` Chatbot d'actions confirmées (désistement), `F17` Orchestration planification + questions d'entretien | Élevée | **Moyenne–Élevée** *(limiter à 2 scénarios solides !)* |
| **Importante (P1 — Si H20 tenu)** | `F18` Agent 1 (1 prompt structuré JSON besoin/annonce), `F19` Pré-ranking batch CV mis en cache, `F20` Agent 4 (synthèse divergences texte), `F21` Frise suivi Candidat, `F22` Notifications in-app simples (polling/refetch) | Moyenne | **Conditionnelle** *(couper le polish secondaire si retard à H18)* |
| **Optionnelle (P2 — Hors 30 h)** | `F23` Export PDF audit, `F24` Diff visuel 2 versions fiche, `F25` SMS / SMTP externe / sync agenda Google-Outlook, `F26` Anonymisation CV | Faible à Élevée | **Exclue du sprint 30 h** *(à mentionner en « Perspectives » dans le pitch ; `Mailpit` assure les emails live)* |

### 7.2 Feuille de route cadencée sur 30 heures

> *En 30 h, prévoir des créneaux de relais/pause courts par binôme entre H12 et H20 afin d'éviter les bugs de fatigue avant le freeze.*

| Phase | Créneau | Objectif | UI/UX | Backend | Frontend | Agentic AI | Point de contrôle (Go/No-Go) |
|---|---|---|---|---|---|---|---|
| **Phase 0 : Alignement** | **H0 – H2** *(2 h)* | Geler contrats & inspecter le dataset | Tokens + sitemap 6 espaces + wireframes flux critique | Schéma DB + enums + **OpenAPI v1** + script lecture dataset | Init repo + auth/layout + client typé OpenAPI | Inspection format dataset + choix LLM/embeddings + specs des 4 agents | **Jalon 1 (H2)** : OpenAPI, enums, règle clôture/1 an et format dataset validés par les 4 binômes |
| **Phase 1 : Socle & Flux 1→9** | **H2 – H12** *(10 h)* | Flux classique bout-en-bout + RAG local | Maquettes haute fidélité Manager, DRH, Recruteur | Auth/RBAC, import dataset, 9 étapes, grille Manager→DRH, versioning, clôture recruteur, audit + purge 1 an | Shell RBAC + 6 espaces fonctionnels sur API (formulaires, filtres, bouton clôturer) | Ingestion/chunking dataset + **RAG filtré RBAC & rétention** testé en API | **Jalon 2 (H12)** : Un dossier traverse 1 → 9 sans IA + 1 requête RAG renvoie une citation exacte |
| **Phase 2 : IA & Orchestration** | **H12 – H22** *(10 h)* | Brancher agents + HITL + P1 légers | Maquettes Évaluateur int./op., Candidat, **UI confirmation IA** + états limites | Endpoints *tools* `dry_run`/confirm, calcul scores déterministe, dispos/conflits, notifs in-app | Calendrier, grille dynamique, frise candidat, **widget chat IA + carte confirmation** | **Orchestrateur** : désistement (`F16`) + planification + questions (`F17`) ; puis `F18`/`F20` légers | **Jalon 3 (H22)** : RAG, désistement confirmé et planification→questions marchent en live *(freeze périmètre P1 à H20 !)* |
| **Phase 3 : Intégration & Durcissement** | **H22 – H27** *(5 h)* | Stabiliser & valider sécurité | **Prototype Figma interactif final** aligné sur l'app codée | Tests RBAC (cross-offre, **offre clôturée par recruteur**, **candidature > 1 an**), cache embeddings | Polish responsive, états vides/erreurs, vérif refresh temps réel après actions inter-rôles | Tests pièges (faux positif, refus HITL, filtre RBAC) + timeouts & messages de secours | **Jalon 4 (H27)** : **Code Freeze strict** — plus aucune nouvelle feature |
| **Phase 4 : Démo & Pitch** | **H27 – H30** *(3 h)* | Sécuriser la présentation jury | Slides pitch & visuels parcours/architecture | Reset DB propre + jeu de sauvegarde prêt à relancer | Vérification scénario live sur navigateur propre | Pré-chauffe cache/API LLM + capture vidéo backup (secours réseau) | **Livraison (H30)** : 2 répétitions chronométrées du scénario complet |

### 7.3 Check-list de validation AVANT de coder (H0 – H2)

- [ ] **Dataset existant inspecté** : formats de fichiers, structure des dossiers, présence des dates d'évaluation (sinon ajouter un champ/offset de test pour démontrer la règle **1 an max**), mapping des comptes des 6 rôles.
- [ ] **Contrats gelés** : enums de statuts, format JWT (`user_id`, `role`, `department_id`), schéma JSON de `proposed_action` IA.
- [ ] **Clés API & budget LLM** : fournisseur LLM/embeddings choisi, variables `.env` partagées (hors Git !), clé de secours / modèle léger prévu.
- [ ] **Règles validées implémentables dès Phase 1** :
  - Grille : *Manager propose → DRH valide & fige par version*.
  - Clôture : *Recruteur clôt l'offre → coupure immédiate de l'accès évaluateur*.
  - Rétention : *candidatures évaluées conservées 1 an max (`retention_expires_at`), purge/anonymisation automatique au-delà*.
- [ ] **Scénario de démo unique convenu** *(fil rouge de l'Annexe)* :
  1. **Nassim** crée un besoin vague → Agent 1 aide à structurer *indispensables/acquérables* + critères de grille → **Samira** renvoie pour précision (`≠ refus`), puis valide et fige la grille `v1.0`.
  2. **Inès** interroge le **RAG** (sur le dataset existant) → obtient des citations exactes et écarte les faux positifs.
  3. **Mehdi** signale son désistement → **Évaluateur interne** demande à l'**Orchestrateur** de reprogrammer → confirmation humaine → **email `Mailpit`** envoyé à **Sarah** (*annule l'ancien créneau* + type d'entretien + **3 créneaux libres anonymisés**) → **Sarah** clique le **magic link**, choisit son nouveau créneau en 1 clic → planning mis à jour + questions ciblées générées pour le nouvel évaluateur.
  4. **Samira** voit le **score officiel déterministe** + l'**alerte IA de divergence** + **double validation** + **journal d'audit** (< 1 an).
  5. **Inès** clique sur **`Clôturer l'offre`** → preuve immédiate que **Mehdi** n'a plus accès aux CV de cette offre, et qu'une candidature évaluée de plus d'un an est purgée/inaccessible.
