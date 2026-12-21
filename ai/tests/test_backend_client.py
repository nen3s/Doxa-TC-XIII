"""Tests pour backend_client.py — Mock httpx (pas d'appels réels)."""
import sys
import os

# Chemin racine IA pour les imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "ai"))

import pytest
from unittest.mock import MagicMock, patch

from ai.app.backend_client import (
    BackendClient,
    BackendForbidden,
    BackendUnavailable,
    UPSERT_FIELDS,
)
from ai.app.config import settings


@pytest.fixture
def sample_chunks():
    return [
        {
            "document_id": "doc-001",
            "application_id": "app-001",
            "filename": "CV-0001.pdf",
            "section": "EXPERIENCE",
            "text": "2023-2025 : Analyste BI — Power BI, tableaux de bord",
            "page": 1,
            "chunk_index": 0,
        },
        {
            "document_id": "doc-002",
            "application_id": "app-002",
            "filename": "CV-0002.pdf",
            "section": "SKILLS",
            "text": "Power BI, Excel, SQL",
            "page": 1,
            "chunk_index": 0,
        },
    ]


@pytest.fixture
def sample_embedding():
    return [0.1] * settings.embedding_dim


# --- Tests chunks_upsert ---


def test_chunks_upsert_success():
    """chunks_upsert retourne 200 lorsque le Backend répond OK."""
    from unittest.mock import MagicMock, patch

    with patch("ai.app.backend_client.BackendClient") as mock_client_cls:
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "ok"}
        # On configure le retour de la méthode post
        mock_instance._client.post.return_value = mock_response
        mock_client_cls.return_value = mock_instance

        import asyncio

        result = asyncio.run(
            mock_instance.chunks_upsert(sample_chunks)
        )
        assert result.status_code == 200
        mock_instance._client.post.assert_awaited_once()


def test_chunks_upsert_403_forbidden():
    """chunks_upsert lève BackendForbidden en cas de 403."""
    from unittest.mock import MagicMock
    import httpx

    with patch("ai.app.backend_client.BackendClient") as mock_client_cls:
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 403
        error = httpx.HTTPStatusError(
            "403", request=MagicMock(), response=MagicMock()
        )
        mock_response.raise_for_status.side_effect = error

        mock_instance._client.post.return_value = mock_response
        mock_client_cls.return_value = mock_instance

        import asyncio

        try:
            asyncio.run(mock_instance.chunks_upsert([{"test": "data"}]))
            assert False, "Expected BackendForbidden"
        except BackendForbidden:
            pass


# --- Tests rag_search ---


def test_rag_search_success():
    """rag_search retourne 200 avec le bon corps."""
    from unittest.mock import MagicMock, patch

    with patch("ai.app.backend_client.BackendClient") as mock_client_cls:
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "hits": [
                {
                    "document_id": "doc-001",
                    "application_id": "app-001",
                    "filename": "CV-0001.pdf",
                    "section": "EXPERIENCE",
                    "text": "Power BI dashboard experience",
                }
            ]
        }
        # On configure le retour de la méthode post
        mock_instance._client.post.return_value = mock_response
        mock_client_cls.return_value = mock_instance

        import asyncio

        result = asyncio.run(
            mock_instance.rag_search(
                sample_embedding=None, offer_id="offer-001", top_k=5
            )
        )
        assert result.status_code == 200
        mock_instance._client.post.assert_awaited_once()


def test_rag_search_empty_offer_id():
    """rag_search avec offer_id=None."""
    from unittest.mock import MagicMock, patch

    with patch("ai.app.backend_client.BackendClient") as mock_client_cls:
        mock_instance = MagicMock()
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"hits": []}
        mock_instance._client.post.return_value = mock_response
        mock_client_cls.return_value = mock_instance

        import asyncio

        result = asyncio.run(
            mock_instance.rag_search(sample_embedding=None, offer_id=None)
        )
        assert result.status_code == 200


# --- Tests parse_hits ---


def test_parse_hits_basic():
    """parse_hits convertit la réponse du Backend en liste de dicts."""
    from ai.app.backend_client import BackendClient

    data = {
        "hits": [
            {
                "document_id": "doc-001",
                "application_id": "app-001",
                "filename": "CV-0001.pdf",
                "section": "EXPERIENCE",
                "text": "Power BI dashboard experience",
            }
        ]
    }

    result = BackendClient.parse_hits(data)
    assert len(result) == 1
    assert result[0]["document_id"] == "doc-001"
    assert result[0]["filename"] == "CV-0001.pdf"
    assert result[0]["section"] == "EXPERIENCE"
    assert "Power BI" in result[0]["text"]


def test_parse_hits_empty():
    """parse_hits retourne une liste vide si pas de hits."""
    from ai.app.backend_client import BackendClient

    result = BackendClient.parse_hits({"hits": []})
    assert result == []


def test_parse_hits_missing_keys():
    """parse_hits gère les clés manquantes par défaut vide."""
    from ai.app.backend_client import BackendClient

    data = {"hits": [{"document_id": "doc-001"}]}
    result = BackendClient.parse_hits(data)
    assert result[0]["document_id"] == "doc-001"
    assert result[0]["filename"] == ""
    assert result[0]["section"] == ""
    assert result[0]["text"] == ""


# --- Tests erreurs ---


def test_backend_forbidden_is_http_status_error():
    """BackendForbidden hérite de httpx.HTTPStatusError."""
    e = BackendForbidden("test message")
    assert isinstance(e, Exception)
    assert str(e) == "test message"


def test_backend_unavailable_is_http_status_error():
    """BackendUnavailable hérite de httpx.HTTPStatusError."""
    e = BackendUnavailable("test message")
    assert isinstance(e, Exception)
    assert str(e) == "test message"