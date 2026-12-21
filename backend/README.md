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
