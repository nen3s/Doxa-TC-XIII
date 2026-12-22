# Doxa Recruitment Platform — Frontend Context

## About the App
Doxa is a company that wants to digitalize its recruitment process. This web platform covers **9 steps**:
1. The manager expresses a need.
2. The DRH approves it (or requests clarification / refuses).
3. The recruiter writes the versioned job offer.
4. The recruiter proposes the internal sourcing strategy (validated by the DRH).
5. About 300 CVs are received and organized per offer.
6. The recruiter screens CVs with mandatory rejection reasons (optional manager opinion).
7. Interviews are planned and evaluated using a frozen evaluation grid.
8. Evaluations are synthesized (deterministic Backend score + AI divergence summary).
9. The DRH and the manager both validate the final decision.

### Six Spaces
- **Internal spaces** (JWT login; menu and buttons depend on role and status):
  - **Manager** (`/manager`)
  - **DRH** (`/drh`)
  - **Recruiter** (`/recruiter`)
  - **Internal evaluator** (`/coordinator`)
  - **Operational evaluator** (`/evaluator`)
- **Candidate** (`/c/:token`): no account, one mobile-first magic-link page.

### AI Assistant Drawer
Available for **internal roles only** (never rendered for the candidate). It shows clickable CV citations and requires explicit human confirmation (HITL) before any action that modifies data.

## Teams & Integration
- **UI/UX**: Figma
- **Frontend**: `frontend/` (us)
- **Backend**: `backend/` (FastAPI, `/api/v1`)
- **Agentic AI**: `ai/`

## Tech Stack
- React + TypeScript + Vite
- Tailwind CSS
- shadcn/ui
- TanStack Query (`@tanstack/react-query`)
- React Hook Form + Zod (`react-hook-form`, `zod`, `@hookform/resolvers`)
- React Router (`react-router-dom`)

## Folder Structure (`src/`)
```text
src/
├── api/                 # HTTP client (JWT), OpenAPI types, API endpoints
├── auth/                # AuthContext, ProtectedRoute(allowedRoles), demo role switch
├── components/          # Shared reusable UI components (and shadcn/ui in components/ui)
├── features/
│   ├── manager/         # Need expression, grid criteria proposal, final vote
│   ├── drh/             # Request review, grid freeze, strategy, final decision, audit
│   ├── recruiter/       # Multi-offer portfolio, versioned offer, screening, close offer
│   ├── internal-eval/   # Global calendar, evaluator assignment, reschedule, complements
│   ├── op-eval/         # My interviews, frozen grid scoring, AI questions, unavailability
│   ├── candidate/       # Mobile-first magic link /c/:token, timeline, slot picker
│   └── ai-assistant/    # AI drawer chat, CV citations, HITL confirmation card
├── hooks/               # Custom hooks (e.g. notifications polling, query invalidation)
├── lib/                 # Utility helpers (e.g. cn() from shadcn/ui)
└── routes/              # RBAC routes per space
```

## Shared Enums (`PRD_BACKEND.md §2`)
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

## Status Colors (`PRD_UI_UX.md §2.2`)
- **Demande (`RequestStatus`)**:
  - `DRAFT`: Gris
  - `SUBMITTED`: Bleu
  - `NEEDS_CLARIFICATION`: **Ambre** — icône question, texte « Précisions demandées ≠ refusée »
  - `APPROVED`: Vert
  - `REFUSED`: Rouge
- **Offre (`OfferStatus`)**:
  - `DRAFT`: Gris
  - `STRATEGY_PENDING`: Indigo
  - `OPEN`: Vert
  - `CLOSED`: **Ardoise** + cadenas « Accès évaluateurs révoqué »
- **Candidature (`ApplicationStatus`)**:
  - `RECEIVED`: Gris
  - `PRESELECTED`: Bleu
  - `REJECTED`: Rouge
  - `INTERVIEW_SCHEDULED`: Cyan
  - `EVALUATED`: Violet
  - `COMPLEMENT_REQUESTED`: Ambre
  - `FINAL_SELECTED`: Vert émeraude
  - `FINAL_NOT_SELECTED`: Gris foncé
- **Entretien (`InterviewStatus`)**:
  - `PROPOSED`: Bleu clair
  - `CONFIRMED`: Vert
  - `RESCHEDULE_REQUESTED`: Ambre
  - `CANCELLED_EVALUATOR`: **Rouge alerte**
  - `RESCHEDULED`: Violet
  - `COMPLETED`: Gris

## `AIResponse` Type (`PRD_FRONTEND.md §2`)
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

## Development Rules
1. Only edit files inside `/frontend`.
2. Reuse existing components before creating new ones.
3. Use mock data first while backend/AI endpoints are being built.
4. Handle all UI states: `loading`, `empty`, `error`, `403` (access denied / offer closed), and `410` (expired / purged after 1-year retention).
5. Build responsive layouts (desktop for internal roles, mobile-first for `/c/:token`).
6. Never hardcode secrets or API keys in code; use `VITE_*` variables via `.env` (never commit `.env`).
