# Backend

FastAPI API for the Doxa recruitment workflow: JWT/RBAC, magic links, versioned
offers/grids, screening, deterministic scoring, scheduling and AI tooling.
The API contract is documented in Swagger at `/docs` and in `docs/CONTRACT.md`.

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
database (pgvector enabled), then run `pytest` from this directory. The schema
tests apply and roll back Alembic migrations.

On Windows, run pytest under the selector event loop to avoid psycopg async
issues with the default Proactor loop:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://doxa:doxa_dev_password@localhost:5432/doxa_test"
.\.venv\Scripts\python.exe -c "import asyncio, pytest, sys; asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy()); sys.exit(pytest.main(['-q']))"
```

## Docker

A production-style image is provided by `Dockerfile`. It runs migrations then
starts Uvicorn on port `8000`. For a local stack including PostgreSQL and
Mailpit, use `docker compose -f backend/docker-compose.yml up --build`.
