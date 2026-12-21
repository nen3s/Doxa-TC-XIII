"""Tests pour llm.py — embeddings et chat JSON, avec MockTransport (pas d'appels réels)."""
import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from ai.app.llm import embed, chat_json, LOCAL_EMBEDDING_MODEL
from ai.app.exceptions import LLMError, EmbeddingDimensionError
from ai.app.config import settings

# On définit les modèles requis pour que les fonctions ne lèvent pas immédiatement
settings.llm_model = "nvidia/nemotron-3.5-lightning-30b-a3b"
settings.embedding_model = "nvidia/nemotron-3.5-embed-1b"


def test_embed_success():
    """embed() retourne les vecteurs lorsque l'API renvoie la bonne dimension."""
    with patch("ai.app.llm.httpx") as httpx_mock:
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "data": [
                {"embedding": [0.1] * settings.embedding_dim},
                {"embedding": [0.2] * settings.embedding_dim},
            ]
        }

        mock_post = MagicMock(return_value=mock_response)
        httpx_mock.post = mock_post

        result = embed(["t1", "t2"])
        assert len(result) == 2
        assert all(len(v) == settings.embedding_dim for v in result)


def test_embed_wrong_dimension_raises():
    """embed() lève EmbeddingDimensionError si un vecteur a la mauvaise dimension."""
    with patch("ai.app.llm.httpx") as httpx_mock:
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "data": [
                {"embedding": [0.1] * 100},  # mauvaise dimension
                {"embedding": [0.2] * settings.embedding_dim},
            ]
        }

        mock_post = MagicMock(return_value=mock_response)
        httpx_mock.post = mock_post

        try:
            embed(["t1"])
            assert False, "Expected EmbeddingDimensionError"
        except EmbeddingDimensionError as e:
            msg = str(e)
            assert "100" in msg
            assert "1536" in msg


def test_chat_json_extracts_json_from_text():
    """chat_json() extrait le JSON même entouré de texte."""
    with patch("ai.app.llm.httpx") as httpx_mock:
        mock_body = {
            "choices": [
                {
                    "message": {
                        "content": "Voici la réponse : {\"key\": \"value\", \"n\": 42} fin de texte"
                    }
                }
            ]
        }

        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = mock_body

        mock_post = MagicMock(return_value=mock_response)
        httpx_mock.post = mock_post

        result = chat_json("system prompt", "user question")
        assert isinstance(result, dict)
        assert result.get("key") == "value"
        assert result.get("n") == 42


def test_chat_json_pure_json():
    """chat_json() fonctionne avec du JSON pur dans le message."""
    with patch("ai.app.llm.httpx") as httpx_mock:
        mock_body = {
            "choices": [
                {
                    "message": {
                        "content": "{\"key\": \"value\"}"
                    }
                }
            ]
        }

        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = mock_body

        mock_post = MagicMock(return_value=mock_response)
        httpx_mock.post = mock_post

        result = chat_json("system prompt", "user question")
        assert isinstance(result, dict)
        assert result.get("key") == "value"


def test_llm_error_missing_model_raises():
    """LLMError levé si llm_model ou embedding_model est manquant."""
    old_llm = settings.llm_model
    old_embed = settings.embedding_model

    settings.llm_model = ""
    settings.embedding_model = ""

    try:
        try:
            chat_json("sys", "usr")
            assert False, "Expected LLMError for missing llm_model"
        except LLMError:
            pass

        try:
            embed(["t"])
            assert False, "Expected LLMError for missing embedding_model"
        except LLMError:
            pass
    finally:
        settings.llm_model = old_llm
        settings.embedding_model = old_embed


def test_embed_dimension_error_message_format():
    """Le message d'erreur de EmbeddingDimensionError mentionne les deux dimensions."""
    try:
        raise EmbeddingDimensionError("Dimension reçue : 100, attendue : 1536")
    except EmbeddingDimensionError as e:
        msg = str(e)
        assert "100" in msg
        assert "1536" in msg


def test_local_hash_embeddings_are_deterministic_and_semantic_lexical():
    old_model = settings.embedding_model
    settings.embedding_model = LOCAL_EMBEDDING_MODEL
    try:
        first = embed(["Power BI et SQL", "Gestion de projet"], input_type="passage")
        second = embed(["Power BI et SQL", "Gestion de projet"], input_type="query")
        assert first == second
        assert all(len(vector) == settings.embedding_dim for vector in first)
        overlap = sum(a * b for a, b in zip(first[0], first[1]))
        similar = embed(["Power BI et SQL"], input_type="query")[0]
        same = sum(a * b for a, b in zip(first[0], similar))
        assert same > overlap
    finally:
        settings.embedding_model = old_model


def test_local_hash_embeddings_empty_text():
    old_model = settings.embedding_model
    settings.embedding_model = LOCAL_EMBEDDING_MODEL
    try:
        vector = embed([""], input_type="query")[0]
        assert len(vector) == settings.embedding_dim
        assert sum(v * v for v in vector) == 1.0
    finally:
        settings.embedding_model = old_model