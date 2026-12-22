"""Isolated candidate document storage and upload endpoint tests."""
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.v1.routers import applications, candidate
from app.core.enums import DocumentType, Role
from app.core.errors import AppError, ErrorCode
from app.core.security import get_current_user, get_magic_context
from app.db.session import get_session
from app.main import app
from app.models.tables import Document
from app.services import object_storage


def test_validate_candidate_document_checks_real_file_signature():
    assert object_storage.validate_candidate_document(
        "../../resume.PDF",
        b"%PDF-1.7\n",
    ) == ("resume.PDF", "application/pdf")

    with pytest.raises(AppError) as error:
        object_storage.validate_candidate_document("resume.pdf", b"not a PDF")
    assert error.value.code == ErrorCode.VALIDATION_ERROR


def test_validate_candidate_document_rejects_empty_oversized_and_unknown_files():
    invalid_files = [
        ("resume.pdf", b""),
        ("resume.exe", b"MZ"),
        ("resume.pdf", b"%PDF-" + b"x" * object_storage.MAX_DOCUMENT_SIZE),
        ("resume.docx", b"not a zip archive"),
    ]
    for filename, content in invalid_files:
        with pytest.raises(AppError) as error:
            object_storage.validate_candidate_document(filename, content)
        assert error.value.code == ErrorCode.VALIDATION_ERROR


def test_s3_client_uses_neon_endpoint_path_style_and_server_credentials(monkeypatch):
    settings = SimpleNamespace(
        aws_endpoint_url_s3="https://storage.example.test",
        aws_region="us-east-2",
        aws_access_key_id=SecretStr("server-access-key"),
        aws_secret_access_key=SecretStr("server-secret-key"),
        documents_bucket="candidate-documents",
    )
    captured = {}

    def fake_boto3_client(service, **kwargs):
        captured["service"] = service
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(object_storage, "get_settings", lambda: settings)
    monkeypatch.setattr(object_storage.boto3, "client", fake_boto3_client)
    object_storage.get_s3_client.cache_clear()
    try:
        object_storage.get_s3_client()
    finally:
        object_storage.get_s3_client.cache_clear()

    assert captured["service"] == "s3"
    assert captured["endpoint_url"] == settings.aws_endpoint_url_s3
    assert captured["region_name"] == settings.aws_region
    assert captured["aws_access_key_id"] == "server-access-key"
    assert captured["aws_secret_access_key"] == "server-secret-key"
    assert captured["config"].s3["addressing_style"] == "path"


def test_s3_client_fails_closed_without_storage_credentials(monkeypatch):
    settings = SimpleNamespace(
        aws_endpoint_url_s3=None,
        aws_region=None,
        aws_access_key_id=None,
        aws_secret_access_key=None,
        documents_bucket="candidate-documents",
    )
    monkeypatch.setattr(object_storage, "get_settings", lambda: settings)
    object_storage.get_s3_client.cache_clear()
    try:
        with pytest.raises(AppError) as error:
            object_storage.get_s3_client()
    finally:
        object_storage.get_s3_client.cache_clear()
    assert error.value.code == ErrorCode.STORAGE_UNAVAILABLE


def test_candidate_magic_link_upload_saves_metadata_and_rejects_invalid_file(monkeypatch):
    candidate_user = SimpleNamespace(id=uuid4(), full_name="Candidate", email="candidate@example.test")
    application_row = SimpleNamespace(id=uuid4(), offer_id=uuid4(), candidate_id=candidate_user.id)
    offer = SimpleNamespace(id=application_row.offer_id)
    db = _InMemorySession()
    uploaded_objects = []

    async def override_session():
        yield db

    async def override_magic_context():
        return candidate_user, application_row, offer

    async def fake_upload(key, content, content_type):
        uploaded_objects.append((key, content, content_type))

    monkeypatch.setattr(candidate, "upload_document_object", fake_upload)
    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_magic_context] = override_magic_context
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.post(
                f"/api/v1/candidate/magic/test-token/documents",
                data={"doc_type": DocumentType.CV.value},
                files={"file": ("resume.pdf", b"%PDF-1.7\nresume", "application/pdf")},
            )
            assert response.status_code == 201
            assert response.json()["filename"] == "resume.pdf"
            assert len(uploaded_objects) == 1
            assert uploaded_objects[0][0].startswith(f"applications/{application_row.id}/documents/")
            assert db.committed is True
            assert any(isinstance(row, Document) for row in db.added)

            rejected = client.post(
                f"/api/v1/candidate/magic/test-token/documents",
                data={"doc_type": DocumentType.CV.value},
                files={"file": ("resume.pdf", b"not a PDF", "application/pdf")},
            )
            assert rejected.status_code == 422
            assert len(uploaded_objects) == 1
    finally:
        app.dependency_overrides.clear()


class _InMemorySession:
    def __init__(self):
        self.added = []
        self.committed = False

    def add(self, row):
        self.added.append(row)

    async def flush(self):
        return None

    async def scalar(self, _query):
        return self.scalar_results.pop(0)

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.committed = False

    async def refresh(self, row):
        if isinstance(row, Document):
            row.uploaded_at = datetime.now(UTC)
            row.is_purged = False


def test_download_serves_private_object_only_after_rbac(monkeypatch):
    document = Document(
        id=uuid4(),
        application_id=uuid4(),
        doc_type=DocumentType.CV,
        filename="resume.pdf",
        storage_path=f"s3://candidate-documents/applications/{uuid4()}/resume",
        mime_type="application/pdf",
    )
    application_row = SimpleNamespace(id=document.application_id)
    user = SimpleNamespace(role=Role.DRH)
    db = _InMemorySession()
    db.scalar_results = [document, application_row]
    rbac_checks = []

    async def allow_read(_db, checked_user, checked_application, *_args, **_kwargs):
        rbac_checks.append((checked_user, checked_application))

    monkeypatch.setattr(applications, "assert_application_read_access", allow_read)
    monkeypatch.setattr(applications, "read_document_object", _read_test_object)

    async def override_session():
        yield db

    async def override_user():
        return user

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_current_user] = override_user
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get(f"/api/v1/documents/{document.id}/download")
        assert response.status_code == 200
        assert response.content == b"%PDF-1.7\nresume"
        assert response.headers["cache-control"] == "private, no-store"
        assert rbac_checks == [(user, application_row)]
    finally:
        app.dependency_overrides.clear()


async def _read_test_object(_storage_uri):
    return b"%PDF-1.7\nresume"
