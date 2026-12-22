import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

_configured_database_url = os.environ.get("DATABASE_URL")
_test_database_url = os.environ.get("TEST_DATABASE_URL")
os.environ["DATABASE_URL"] = _test_database_url or "postgresql+psycopg://doxa:doxa@localhost:5432/doxa_test"
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-0123456789012345678")
os.environ.setdefault("MAGIC_LINK_SECRET", "test-magic-secret-01234567890123456")

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


@pytest.fixture(scope="session")
def alembic_cfg():
    if not _test_database_url:
        pytest.fail("Set TEST_DATABASE_URL to a disposable database before running database-backed tests.")
    if _test_database_url == _configured_database_url:
        pytest.fail("TEST_DATABASE_URL must differ from DATABASE_URL to protect the configured application database.")
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    return cfg


@pytest.fixture
def db(alembic_cfg):
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        tx = conn.begin()
        with Session(bind=conn, join_transaction_mode="create_savepoint") as session:
            yield session
        tx.rollback()
    engine.dispose()
