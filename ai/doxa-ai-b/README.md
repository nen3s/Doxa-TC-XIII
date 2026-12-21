# Doxa — AI-B (orchestrateur, HITL, Agents 3 et 4)

## Architecture
```mermaid
flowchart TD
  FE[Frontend] --> API[FastAPI] --> G[Guard JWT] --> U[understand : LLM]
  U -->|droits OK| A3[Agent 3 Planification]
  U -->|droits OK| A4[Agent 4 Questions]
  U --> X[refus / hors périmètre]
  A3 --> P[proposed_action] -->|Confirmer| C[commit] --> A4
  P -->|Annuler| N[aucune écriture]
  A3 & C & A4 --> B[Backend ou Mock]
```
Le HITL utilise un stockage d'actions en attente (pas `interrupt` LangGraph) : plus simple, mais perdu au redémarrage.

## Ce que tu dois faire
1. **Installer** (Python 3.10+) : `python -m venv .venv`, puis `source .venv/bin/activate`
   (Windows : `.venv\Scripts\activate`), puis `pip install -r requirements.txt`.
2. **Configurer** : copier `.env.example` en `.env` et y coller ta clé dans `LLM_API_KEY`. Ne jamais commiter `.env`.
3. **Ajouter un CV** (PDF, DOCX ou TXT) dans `data/cvs/`, de préférence fictif ou anonymisé.
   En mode mock, l'Agent 4 lit le premier fichier par ordre alphabétique.
4. **Tester** : `python -m pytest -q` (ne consomme aucun token).
5. **Lancer** : `uvicorn app.main:app --reload`, puis ouvrir http://localhost:8000/docs.
6. **Essayer** : `python make_token.py INTERNAL_EVALUATOR`, puis dans `/docs`, sur `POST /ai/chat`,
   mettre `Bearer <token>` dans le champ `authorization` avec :
   - `{"message": "Reprogramme les entretiens de eval-1 de mardi, le candidat préfère jeudi matin"}`
   - `{"message": "Prépare les questions pour l'entretien int-1"}`
   Confirmer ensuite avec `/ai/actions/{action_id}/confirm` (même en-tête).
7. **Brancher le Backend** : valider avec l'équipe les routes, les payloads, les claims du JWT (`sub`, `role`)
   et les champs `slots` / `interview_ids`. Puis `MOCK_BACKEND=false`, `BACKEND_URL`, `JWT_SECRET`.

## Prompts versionnés et skill « Grill me »

Les prompts actifs et leurs versions sont conservés dans `app/prompt_versions/`.
Pour changer un prompt, ajoute une nouvelle version (`v2.md`, sans écraser `v1.md`),
puis mets à jour `active.json`. Ces fichiers sont suivis par Git.

Dans une session de chat, active le skill avec `/skill grill-me` (ou `active Grill me`).
Le mode reste actif pour cette session et challenge l'idée avec une question à la fois.
Désactive-le avec `/skill off` (ou `stop grill me`). L'état du skill, comme l'historique
actuel, est en mémoire et disparaît au redémarrage du service.

## Limites à traiter ensuite
- Les noms d'évaluateurs ne sont pas encore convertis en identifiants (`list_evaluators`), et les dates restent en texte libre.
- L'alternative automatique en cas d'indisponibilité est attendue du Backend (`propose`).
- L'anonymisation ne masque que les emails et les numéros, pas le nom ni l'adresse.
- L'ingestion, le RAG, l'Agent 1 et les divergences relèvent d'AI-A.
