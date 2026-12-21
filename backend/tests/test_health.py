from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

import app.main as main


class StubConnection:
    statement: str | None = None

    async def execute(self, statement: object) -> None:
        self.statement = str(statement)


class StubEngine:
    def __init__(self) -> None:
        self.connection = StubConnection()

    @asynccontextmanager
    async def connect(self) -> AsyncIterator[StubConnection]:
        yield self.connection


def test_health_checks_database(monkeypatch: MonkeyPatch) -> None:
    engine = StubEngine()
    monkeypatch.setattr(main, "engine", engine)

    response = TestClient(main.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert engine.connection.statement == "SELECT 1"
