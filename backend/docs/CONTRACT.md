# API contract (Full Implementation)

Source of truth: `app/api/v1/routes.py` (46 core endpoints + 6 Calendly routes = 52 `/api/v1` operations), `app/core/enums.py`, `app/core/errors.py`.
Base path `/api/v1`. Errors: `{"detail": "...", "code": "..."}`. Timestamps need a timezone.
Lists with `page` and `size` return `{items, total, page, size}`.
Candidate CVs and supporting documents can be uploaded to a private S3-compatible bucket through the signed candidate magic-link route. Stored files are served through the existing RBAC-checked download route and deleted when retention purges their application.

## Error codes

| Code | HTTP | Meaning |
|---|---|---|
| `BAD_REQUEST` | 400 | Bad request |
| `UNAUTHENTICATED` | 401 | Authentication required |
| `INVALID_CREDENTIALS` | 401 | Invalid email or password |
| `INVALID_MAGIC_LINK` | 401 | Invalid or revoked link |
| `FORBIDDEN` | 403 | Access denied |
| `OFFER_CLOSED_ACCESS_REVOKED` | 403 | Offer is closed; access revoked |
| `NOT_FOUND` | 404 | Resource not found |
| `CONFLICT` | 409 | Conflict |
| `INVALID_STATE_TRANSITION` | 409 | Transition not allowed from current status |
| `VERSION_FROZEN` | 409 | Version is frozen |
| `OFFER_CLOSED` | 409 | Offer is closed |
| `GRID_NOT_FROZEN` | 409 | A frozen evaluation grid is required |
| `GRID_LOCKED` | 409 | Grid can no longer be changed |
| `SLOT_UNAVAILABLE` | 409 | Slot is no longer available |
| `DUPLICATE_RESOURCE` | 409 | Resource already exists |
| `CONFIRMATION_TOKEN_INVALID` | 409 | Invalid, expired or used confirmation token |
| `INTEGRATION_NOT_CONNECTED` | 409 | Calendar integration is not connected |
| `OAUTH_STATE_INVALID` | 400 | Invalid or expired OAuth state |
| `INVALID_WEBHOOK_SIGNATURE` | 401 | Invalid webhook signature |
| `PROVIDER_RATE_LIMITED` | 429 | External calendar provider rate limit exceeded |
| `PROVIDER_UNAVAILABLE` | 503 | External calendar provider unavailable |
| `STORAGE_UNAVAILABLE` | 503 | Candidate document storage is unavailable or not configured |
| `RESOURCE_PURGED` | 410 | Data was purged under the retention policy |
| `VALIDATION_ERROR` | 422 | Validation error |
| `GRID_WEIGHTS_INVALID` | 422 | Criteria weights must sum to 100 |
| `SCORE_OUT_OF_RANGE` | 422 | Score out of range |
| `INCOMPLETE_GRID` | 422 | All grid criteria must be scored |
| `INTERNAL_ERROR` | 500 | Internal server error |
| `NOT_IMPLEMENTED` | 501 | Not implemented yet |

## Changes from the PRD (tell the frontend and AI teams)

- Six new endpoints: `final-decision/record`, candidate document download, `interviews/{id}/decline`,
  `evaluators/availability`, `grid/reject`, `request-manager-opinion`.
- New enum `ManagerStance`; `manager-opinion` requires `stance`.
- `POST /offers/{id}/versions` takes `carry_over_grid` (default true).
- `scheduling/propose` returns `confirmation_token`; `scheduling/commit` requires it.
- `POST /candidate/magic/{token}/documents` uploads a PDF or DOCX (maximum 15 MiB) to private document storage.
- Candidates see only `RECEIVED`, `IN_PROGRESS`, `NOT_RETAINED`, `SELECTED`.
- All identifiers are UUIDs, except `slot_id`, which is a string.
