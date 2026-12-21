import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, raise_server_exceptions=False)


def test_all_51_operations_declared():
    paths = app.openapi()["paths"]
    assert sum(len(v) for k, v in paths.items() if k.startswith("/api/v1")) == 51


def test_committed_openapi_is_current():
    assert json.loads(Path("docs/openapi.json").read_text()) == app.openapi()


def test_error_format():
    r = client.get("/api/v1/auth/me")
    assert (r.status_code, r.json()["code"]) == (501, "NOT_IMPLEMENTED")
    r = client.post("/api/v1/auth/login", json={"email": "bad", "password": "s3cret"})
    assert r.json()["code"] == "VALIDATION_ERROR" and "s3cret" not in r.text
    assert client.get("/nope").json()["code"] == "NOT_FOUND"
