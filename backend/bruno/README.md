# Bruno collection — Doxa Backend API

This collection contains one Bruno request for every operation in the current
`backend/docs/openapi.json` contract, grouped by API tag. It includes the
additional operations declared by the repository contract as well as the
PRD endpoints.

## Open and run

1. Start the API and apply migrations as described in `backend/README.md`.
2. In Bruno, choose **Open Collection** and select this `backend/bruno` folder.
3. Select the **Local** environment.
4. Replace the sample IDs with IDs from your test database. Set `accessToken`
   after authentication is implemented; set `magicToken`, `slotId`, and
   `confirmationToken` from their corresponding workflows.
5. Send the **system / health** request first. It expects a live database and
   returns `200` with `{"status":"ok"}` when ready.

Request bodies contain schema-shaped examples. Values such as UUIDs, IDs,
passwords, token strings, and embeddings are placeholders. In particular,
replace each embedding with the configured `EMBEDDING_DIM` number of values.

The business handlers currently return `501 NOT_IMPLEMENTED`; the collection
is ready to exercise their contracts as each feature is implemented, but it
does not provide seeded database records. Use a disposable test database and
real IDs when exercising stateful workflows. Do not put credentials or live
access tokens in committed collection files.
