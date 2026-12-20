# Frontend (`FE-A` & `FE-B`)

Voir le contrat complet : [PRD_FRONTEND.md](../docs/PRD_FRONTEND.md).

## Démarrage prévu
```bash
npm create vite@latest . -- --template react-ts
npm install
npm run dev -- --port 5173
```

Routes principales :
- 5 espaces internes protégés JWT (`/manager`, `/drh`, `/recruiter`, `/coordinator`, `/evaluator`)
- 1 mini-page publique sans compte (`/c/:token`) pour le Candidat
