# Backend

FastAPI API foundation for the Doxa recruitment workflow. The API contract is
available in Swagger at `/docs`; business endpoints are declared but not
implemented yet.

## Requirements

- Python 3.12+
- PostgreSQL (Neon or local PostgreSQL with the `vector` extension available)

## Configure

From this directory, create a local environment file:

```bash
cp .env.example .env
```

Set `DATABASE_URL` to the Neon connection string, using SQLAlchemy's psycopg
driver and requiring TLS:

```text
postgresql+psycopg://<user>:<password>@<neon-host>/<database>?sslmode=require
```

Use the host and database from Neon. URL-encode reserved characters in the
username or password. Generate distinct secrets for `JWT_SECRET` and
`MAGIC_LINK_SECRET` (both must be at least 32 characters):

```bash
openssl rand -hex 32
```

Do not commit `.env`.

## Candidate document storage

The candidate magic-link upload endpoint stores PDF/DOCX documents in a
private Neon Object Storage bucket named by `DOCUMENTS_BUCKET` (default setup
name: `candidate-documents`). Create that bucket as **private** on the same
Neon branch as the database. Configure a branch credential with both
`storage:read` and `storage:write` scopes; write-only credentials cannot serve
downloads. Put the branch's S3 endpoint, credentials, and region in
`backend/.env` using `AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`,
`AWS_SECRET_ACCESS_KEY`, and `AWS_REGION`. Keep these server-only credentials
out of source control and never send them to the browser. Neon Object Storage
is supported in `us-east-2`, `us-east-1`, `eu-central-1`, and `ap-southeast-1`.
Neon requires path-style S3 addressing; the backend configures this
automatically.

Upload with `POST /api/v1/candidate/magic/{token}/documents` using multipart
fields `file` and `doc_type` (`CV`, `COVER_LETTER`, `DIPLOMA`, or `OTHER`).
The signed candidate link scopes the upload to its application. Downloads
continue through `GET /api/v1/documents/{id}/download`, which enforces the
existing application RBAC rules. Retention purge removes stored objects before
clearing their database metadata. This endpoint stores the file and metadata;
text extraction and RAG indexing remain separate processing steps.

## Install and run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The Alembic migration creates the initial PRD-backed schema and enables
`uuid-ossp` and `vector`. The database user must be allowed to use these
extensions.

## Verify

```bash
curl --fail http://127.0.0.1:8000/health
```

Expected response: `{"status":"ok"}`. This readiness check executes `SELECT 1`
against the configured database. Interactive API documentation is at
`http://127.0.0.1:8000/docs`.

To run the tests, configure `TEST_DATABASE_URL` with a disposable PostgreSQL
database, then run `pytest` from this directory. The schema tests apply and
roll back Alembic migrations.
