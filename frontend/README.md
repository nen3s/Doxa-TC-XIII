# Frontend (`FE-A` & `FE-B`)

Application React + TypeScript + Vite pour les 5 espaces internes et la page
candidat mobile-first. Voir le contrat complet : [PRD_FRONTEND.md](../docs/PRD_FRONTEND.md)
et le contexte technique : [CONTEXT.md](CONTEXT.md).

## Démarrage local

Prérequis : Node.js 22+ et les services Backend (`http://localhost:8000`) +
AI (`http://localhost:8001`) démarrés.

```bash
cp .env.example .env
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Variables utiles (`.env`, jamais commité) :

```dotenv
VITE_API_URL=http://localhost:8000/api/v1
VITE_AI_URL=http://localhost:8001
VITE_DEMO_MODE=true
VITE_USE_MOCKS=false
```

## Routes principales

- 5 espaces internes protégés JWT : `/manager`, `/drh`, `/recruiter`,
  `/coordinator` (évaluateur interne), `/evaluator` (évaluateur opérationnel)
- mini-page publique sans compte : `/c/:token` pour le Candidat

## Qualité

```bash
npm run lint
npm run build
npm test
```

Le build de production est servi par `Dockerfile` (Nginx avec fallback SPA
pour `/c/:token`). En déploiement, les URLs `VITE_API_URL` et `VITE_AI_URL`
sont injectées au moment du build (`docker build --build-arg ...`).
