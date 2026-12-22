# Bruno collection — Doxa Backend API

This collection has one request for every operation in
[`docs/openapi.json`](../docs/openapi.json) plus the `/health` readiness check:
52 API operations and one health check. Requests are grouped by API area.
Routes mentioned in design notes but not registered in the current OpenAPI
contract are intentionally not included.

## Endpoint index

| Method | Path | Operation |
|---|---|---|
| `POST` | `/api/v1/admin/retention/purge` | Run retention purge |
| `POST` | `/api/v1/ai-tools/chunks/upsert` | Upsert chunks |
| `POST` | `/api/v1/ai-tools/interviews/{id}/suggested-questions` | Save suggested questions |
| `POST` | `/api/v1/ai-tools/rag/search` | Search RAG |
| `POST` | `/api/v1/ai-tools/scheduling/commit` | Commit scheduling |
| `POST` | `/api/v1/ai-tools/scheduling/propose` | Propose scheduling |
| `GET` | `/api/v1/applications` | List applications |
| `GET` | `/api/v1/applications/{id}` | Get application |
| `GET` | `/api/v1/applications/{id}/evaluations` | List application evaluations |
| `POST` | `/api/v1/applications/{id}/final-decision/vote` | Vote on final decision |
| `POST` | `/api/v1/applications/{id}/manager-opinion` | Record manager opinion |
| `POST` | `/api/v1/applications/{id}/preselect` | Preselect application |
| `POST` | `/api/v1/applications/{id}/transmit-to-drh` | Transmit application to DRH |
| `GET` | `/api/v1/audit-logs` | List audit logs |
| `POST` | `/api/v1/auth/login` | Log in |
| `GET` | `/api/v1/auth/me` | Get current user |
| `GET` | `/api/v1/availability/slots` | Get availability slots |
| `GET` | `/api/v1/candidate/magic/{token}` | Get candidate magic-link space |
| `POST` | `/api/v1/candidate/magic/{token}/documents` | Upload a candidate document |
| `POST` | `/api/v1/candidate/magic/{token}/request-reschedule` | Request rescheduling |
| `POST` | `/api/v1/candidate/magic/{token}/select-slot` | Select interview slot |
| `GET` | `/api/v1/documents/{id}/download` | Download document |
| `GET` | `/api/v1/documents/{id}/text` | Get document text |
| `POST` | `/api/v1/evaluators/unavailability` | Add evaluator unavailability |
| `GET` | `/api/v1/integrations/calendly/authorize` | Start Calendly authorization |
| `GET` | `/api/v1/integrations/calendly/callback` | Complete Calendly authorization |
| `DELETE` | `/api/v1/integrations/calendly/connection` | Disconnect Calendly |
| `GET` | `/api/v1/integrations/calendly/event-types` | List Calendly event types |
| `GET` | `/api/v1/integrations/calendly/status` | Get Calendly connection status |
| `GET` | `/api/v1/interviews` | List interviews |
| `POST` | `/api/v1/interviews` | Create interview |
| `GET` | `/api/v1/interviews/{id}` | Get interview |
| `PUT` | `/api/v1/interviews/{id}/evaluation` | Create or update evaluation |
| `PATCH` | `/api/v1/interviews/{id}/reschedule` | Reschedule interview |
| `GET` | `/api/v1/notifications` | List notifications |
| `PATCH` | `/api/v1/notifications/{id}/read` | Mark notification read |
| `GET` | `/api/v1/offers` | List offers |
| `GET` | `/api/v1/offers/{id}` | Get offer |
| `GET` | `/api/v1/offers/{id}/applications` | List offer applications |
| `POST` | `/api/v1/offers/{id}/close` | Close offer |
| `GET` | `/api/v1/offers/{id}/grid` | Get offer evaluation grid |
| `GET` | `/api/v1/offers/{id}/ranking` | Get offer ranking |
| `POST` | `/api/v1/offers/{id}/strategy` | Submit offer strategy |
| `POST` | `/api/v1/offers/{id}/strategy/review` | Review offer strategy |
| `POST` | `/api/v1/offers/{id}/versions` | Create offer version |
| `GET` | `/api/v1/requests` | List requests |
| `POST` | `/api/v1/requests` | Create request |
| `GET` | `/api/v1/requests/{id}` | Get request |
| `PATCH` | `/api/v1/requests/{id}` | Update request |
| `POST` | `/api/v1/requests/{id}/review` | Review request |
| `GET` | `/api/v1/users` | List users |
| `POST` | `/api/v1/webhooks/calendly` | Receive Calendly webhook |
| `GET` | `/health` | Check API and database readiness |

## Open and run

1. Start the API and apply migrations as described in [`backend/README.md`](../README.md).
2. In Bruno, choose **Open Collection** and select this `backend/bruno` folder.
3. Select the **Local** environment.
4. Replace sample IDs with IDs from your test database. Set `accessToken`
   after login; set `magicToken`, `slotId`, `confirmationToken`, and
   `documentFilePath` from their corresponding workflows. `documentFilePath`
   must point to a local PDF or DOCX file.
5. Send **system / health** first. With a reachable database it returns
   `200` and `{"status":"ok"}`.

Bodies are schema-shaped examples. UUIDs, passwords, tokens, and embeddings
are placeholders; replace embeddings with the configured `EMBEDDING_DIM`
number of values. Stateful workflows require real database records. Use a
disposable test database, and never commit credentials or live access tokens.
