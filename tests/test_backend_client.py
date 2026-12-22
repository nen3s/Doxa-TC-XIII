"""Tests pour backend_client.py — Mock httpx (pas d'appels réels)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx
import pytest

from ai.app.backend_client import (
    BackendClient,
    BackendForbidden,
    BackendUnavailable,
    UPSERT_FIELDS,
)
from ai.app.config import settings


@pytest.fixture
def sample_chunks() -> List[Dict[str, Any]]:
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
def sample_embedding() -> List[float]:
    return [0.1] * settings.embedding_dim


@pytest.fixture
def client() -> BackendClient:
    # On utilise un token factice ; les tests mockent les appels HTTP
    return BackendClient(token="fake-jwt-token")


# --- Tests chunks_upsert ---


def test_chunks_upsert_success(client: BackendClient, sample_chunks: List[Dict[str, Any]], mocker):
    """chunks_upsert retourne 200 lorsque le Backend répond OK."""
    from unittest.mock import MagicMock

    # On mock la méthode post du client _client via mocker
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"status": "ok"}

    # Patch la méthode post du client interne
    mocker.patch.object(client._client, "post", return_value=mock_response)

    import asyncio

    result = asyncio.run(client.chunks_upsert("doc-001", sample_chunks))
    assert result.status_code == 200
    client._client.post.assert_awaited_once()
    call_kwargs = client._client.post.call_args
    body = call_kwargs[1]["json"]
    assert body["document_id"] == "doc-001"
    assert len(body["chunks"]) == 2
    assert body["chunks"][0]["content"] == sample_chunks[0]["text"]
    assert set(body["chunks"][0]) == {"section", "page", "content", "embedding"}


def test_chunks_upsert_403_forbidden(client: BackendClient, mocker):
    """chunks_upsert lève BackendForbidden en cas de 403."""
    import httpx

    # Simuler une réponse 403 avec raise_for_status qui lève HTTPStatusError
    mock_response = mocker.MagicMock()
    mock_response.status_code = 403
    error = httpx.HTTPStatusError(
        "403",
        request=mocker.MagicMock(),
        response=mocker.MagicMock(),
    )
    mock_response.raise_for_status.side_effect = error

    # Patch de manière à ce que raise_for_status lève l'erreur
    mocker.patch.object(client._client, "post", return_value=mock_response)

    import asyncio

    try:
        asyncio.run(client.chunks_upsert("doc-001", [{"text": "data"}]))
        assert False, "Expected BackendForbidden"
    except BackendForbidden:
        pass


# --- Tests rag_search ---


def test_rag_search_success(client: BackendClient, sample_embedding: List[float], mocker):
    """rag_search retourne 200 avec le bon corps."""
    from unittest.mock import MagicMock

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "hits": [
            {
                "document_id": "doc-001",
                "application_id": "app-001",
                "filename": "CV-0001.pdf",
                "section": "EXPERIENCE",
                "page": 2,
                "text": "Power BI dashboard experience",
            }
        ]
    }

    mocker.patch.object(client._client, "post", return_value=mock_response)

    import asyncio

    result = asyncio.run(
        client.rag_search(sample_embedding, offer_id="offer-001", top_k=5)
    )
    assert result.status_code == 200
    client._client.post.assert_awaited_once()
    # Vérifier le corps de la requête
    call_kwargs = client._client.post.call_args
    body = call_kwargs[1]["json"]
    assert body["query_embedding"] == sample_embedding
    assert body["offer_id"] == "offer-001"
    assert body["top_k"] == 5


def test_rag_search_empty_offer_id(client: BackendClient, sample_embedding: List[float], mocker):
    """rag_search avec offer_id=None."""
    from unittest.mock import MagicMock

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"hits": []}

    mocker.patch.object(client._client, "post", return_value=mock_response)

    import asyncio

    result = asyncio.run(client.rag_search(sample_embedding, offer_id=None))
    assert result.status_code == 200
    call_kwargs = client._client.post.call_args
    body = call_kwargs[1]["json"]
    assert body["offer_id"] is None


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
                "page": 2,
                "text": "Power BI dashboard experience",
            }
        ]
    }

    result = BackendClient.parse_hits(data)
    assert len(result) == 1
    assert result[0]["document_id"] == "doc-001"
    assert result[0]["filename"] == "CV-0001.pdf"
    assert result[0]["section"] == "EXPERIENCE"
    assert result[0]["page"] == 2
    assert "Power BI" in result[0]["text"]


def test_parse_hits_accepts_real_backend_rag_hit_list():
    from ai.app.backend_client import BackendClient

    data = [
        {
            "chunk_id": "chunk-1",
            "document_id": "doc-1",
            "application_id": "app-1",
            "offer_id": "offer-1",
            "section": None,
            "page": 2,
            "content": "Expérience Power BI en banque.",
            "distance": 0.12,
        }
    ]

    result = BackendClient.parse_hits(data)

    assert result == [
        {
            "document_id": "doc-1",
            "application_id": "app-1",
            "filename": "doc-1",
            "section": "UNKNOWN",
            "page": 2,
            "text": "Expérience Power BI en banque.",
            "distance": 0.12,
        }
    ]


def test_parse_hits_rejects_malformed_real_backend_hit():
    from ai.app.backend_client import BackendClient

    with pytest.raises(BackendUnavailable, match="content absent ou vide"):
        BackendClient.parse_hits(
            [{"chunk_id": "c1", "document_id": "doc-1", "content": "  "}]
        )
    with pytest.raises(BackendUnavailable, match="document_id absent ou vide"):
        BackendClient.parse_hits([{"content": "texte"}])


def test_parse_hits_empty():
    """parse_hits retourne une liste vide si pas de hits."""
    from ai.app.backend_client import BackendClient

    result = BackendClient.parse_hits({"hits": []})
    assert result == []


def test_parse_hits_rejects_missing_citation_fields():
    from ai.app.backend_client import BackendClient

    data = {"hits": [{"document_id": "doc-001"}]}  # seules document_id présentes
    with pytest.raises(BackendUnavailable, match="filename absent ou vide"):
        BackendClient.parse_hits(data)


def test_parse_hits_rejects_malformed_backend_payloads():
    assert BackendClient.parse_hits([]) == []
    with pytest.raises(BackendUnavailable, match="objet JSON attendu"):
        BackendClient.parse_hits("not-a-payload")
    with pytest.raises(BackendUnavailable, match="liste de résultats attendue"):
        BackendClient.parse_hits({"hits": {}})
    with pytest.raises(BackendUnavailable, match="résultat non structuré"):
        BackendClient.parse_hits({"hits": ["invalid"]})
    with pytest.raises(BackendUnavailable, match="content absent ou vide"):
        BackendClient.parse_hits([{"document_id": "doc-1", "content": ""}])
    with pytest.raises(BackendUnavailable, match="page doit être un entier"):
        BackendClient.parse_hits(
            {
                "hits": [
                    {
                        "document_id": "doc-1",
                        "filename": "CV.pdf",
                        "section": "EXPERIENCE",
                        "text": "Expérience avec données.",
                        "page": "1",
                    }
                ]
            }
        )
    with pytest.raises(BackendUnavailable, match="champ hits absent"):
        BackendClient.parse_hits({})


# --- Tests erreurs ---


def test_backend_forbidden_is_http_status_error():
    """BackendForbidden hérite de httpx.HTTPStatusError."""
    e = BackendForbidden("test message")
    assert isinstance(e, httpx.HTTPStatusError)
    assert str(e) == "test message"


def test_backend_unavailable_is_http_status_error():
    """BackendUnavailable hérite de httpx.HTTPStatusError."""
    e = BackendUnavailable("test message")
    assert isinstance(e, httpx.HTTPStatusError)
    assert str(e) == "test message"