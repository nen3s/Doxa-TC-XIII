# Backend Endpoint Implementation Split (BE-A vs BE-B)

All **57** `/api/v1` endpoints are declared in `app/api/v1/routes.py` and mirrored in `backend/bruno/` for contract testing.
Calendly OAuth/API/Webhook endpoints (6 endpoints) are declared and stubbed (`501 NOT_IMPLEMENTED`) — **do not integrate Calendly yet** until the core Doxa endpoints are implemented and verified in Bruno.

---

## Developer A (`BE-A`) — Auth, Core Workflow Governance, Decisions & Audit (26 endpoints)

**Focus**: JWT authentication, RBAC dependencies, state machine transitions, offer/grid lifecycle, final dual-vote decisions, audit logging, notifications, and GDPR retention purge.

| Group | Method & Path | Bruno Folder |
|---|---|---|
| Auth & Users (3) | `POST /api/v1/auth/login` | `bruno/auth/` |
| | `GET /api/v1/auth/me` | `bruno/auth/` |
| | `GET /api/v1/users` | `bruno/auth/` |
| Recruitment Requests (5) | `GET /api/v1/requests` | `bruno/requests/` |
| | `POST /api/v1/requests` | `bruno/requests/` |
| | `GET /api/v1/requests/{id}` | `bruno/requests/` |
| | `PATCH /api/v1/requests/{id}` | `bruno/requests/` |
| | `POST /api/v1/requests/{id}/review` | `bruno/requests/` |
| Offers & Strategy (7) | `GET /api/v1/offers` | `bruno/offers/` |
| | `POST /api/v1/offers` | `bruno/offers/` |
| | `GET /api/v1/offers/{id}` | `bruno/offers/` |
| | `POST /api/v1/offers/{id}/versions` | `bruno/offers/` |
| | `POST /api/v1/offers/{id}/strategy` | `bruno/offers/` |
| | `POST /api/v1/offers/{id}/strategy/review` | `bruno/offers/` |
| | `POST /api/v1/offers/{id}/close` | `bruno/offers/` |
| Evaluation Grids (4) | `POST /api/v1/offers/{id}/grid/propose` | `bruno/grids/` |
| | `POST /api/v1/offers/{id}/grid/freeze` | `bruno/grids/` |
| | `POST /api/v1/offers/{id}/grid/reject` | `bruno/grids/` |
| | `GET /api/v1/offers/{id}/grid` | `bruno/grids/` |
| Final Decision (3) | `POST /api/v1/applications/{id}/transmit-to-drh` | `bruno/decision/` |
| | `POST /api/v1/applications/{id}/final-decision/vote` | `bruno/decision/` |
| | `POST /api/v1/applications/{id}/final-decision/record` | `bruno/decision/` |
| Audit, Notifications & Admin (4) | `GET /api/v1/audit-logs` | `bruno/audit/` |
| | `GET /api/v1/notifications` | `bruno/notifications/` |
| | `PATCH /api/v1/notifications/{id}/read` | `bruno/notifications/` |
| | `POST /api/v1/admin/retention/purge` | `bruno/admin/` |

**Shared dependencies provided early by BE-A**:
- `get_current_user` + role-check dependencies (`require_roles(...)`)
- `write_audit_log(...)` and `create_notification(...)` service helpers

---

## Developer B (`BE-B`) — Applications, Scheduling, Evaluations, AI Tools & Calendly (31 endpoints)

**Focus**: Applications & document access, candidate magic-link portal, interview scheduling & availability, deterministic scoring/ranking, RAG/AI tools, and (later phase) Calendly integration.

| Group | Method & Path | Bruno Folder |
|---|---|---|
| Applications & Documents (7) | `GET /api/v1/offers/{id}/applications` | `bruno/applications/` |
| | `GET /api/v1/applications/{id}` | `bruno/applications/` |
| | `POST /api/v1/applications/{id}/preselect` | `bruno/applications/` |
| | `POST /api/v1/applications/{id}/request-manager-opinion` | `bruno/applications/` |
| | `POST /api/v1/applications/{id}/manager-opinion` | `bruno/applications/` |
| | `GET /api/v1/documents/{id}/download` | `bruno/documents/` |
| | `GET /api/v1/documents/{id}/text` | `bruno/documents/` |
| Candidate Magic-Link (4) | `GET /api/v1/candidate/magic/{token}` | `bruno/candidate/` |
| | `POST /api/v1/candidate/magic/{token}/select-slot` | `bruno/candidate/` |
| | `POST /api/v1/candidate/magic/{token}/request-reschedule` | `bruno/candidate/` |
| | `GET /api/v1/candidate/magic/{token}/documents/{document_id}/download` | `bruno/candidate/` |
| Interviews & Availability (7) | `GET /api/v1/interviews` | `bruno/interviews/` |
| | `POST /api/v1/interviews` | `bruno/interviews/` |
| | `PATCH /api/v1/interviews/{id}/reschedule` | `bruno/interviews/` |
| | `POST /api/v1/interviews/{id}/decline` | `bruno/interviews/` |
| | `POST /api/v1/evaluators/availability` | `bruno/availability/` |
| | `POST /api/v1/evaluators/unavailability` | `bruno/availability/` |
| | `GET /api/v1/availability/slots` | `bruno/availability/` |
| Evaluations & Ranking (2) | `POST /api/v1/interviews/{id}/evaluations` | `bruno/evaluations/` |
| | `GET /api/v1/offers/{id}/ranking` | `bruno/evaluations/` |
| AI Tools (5) | `POST /api/v1/ai-tools/chunks/upsert` | `bruno/ai-tools/` |
| | `POST /api/v1/ai-tools/rag/search` | `bruno/ai-tools/` |
| | `POST /api/v1/ai-tools/scheduling/propose` | `bruno/ai-tools/` |
| | `POST /api/v1/ai-tools/scheduling/commit` | `bruno/ai-tools/` |
| | `POST /api/v1/ai-tools/interviews/{id}/suggested-questions` | `bruno/ai-tools/` |
| **Calendly Integrations & Webhooks (6 — Deferred)** | `GET /api/v1/integrations/calendly/authorize` | `bruno/integrations/` |
| | `GET /api/v1/integrations/calendly/callback` | `bruno/integrations/` |
| | `GET /api/v1/integrations/calendly/status` | `bruno/integrations/` |
| | `DELETE /api/v1/integrations/calendly/connection` | `bruno/integrations/` |
| | `GET /api/v1/integrations/calendly/event-types` | `bruno/integrations/` |
| | `POST /api/v1/webhooks/calendly` | `bruno/webhooks/` |

**Note on Phase 1 vs Phase 2**:
- **Phase 1 (25 active endpoints for BE-B)**: Implement applications, candidate magic-link, Doxa-native availability/scheduling (`source="DOXA"`), evaluations/ranking, and AI tools.
- **Phase 2 (6 Calendly endpoints for BE-B)**: Implement OAuth 2.1 + PKCE, token encryption/rotation, `GET /availability/slots` Calendly intersection, and `POST /webhooks/calendly` signature verification + idempotency.
