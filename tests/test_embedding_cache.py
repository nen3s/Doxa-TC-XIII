import pytest

from ai.app.config import settings
from ai.app.ingestion.embeddings import EmbeddingCache, embed_texts


def test_embedding_cache_reuses_embeddings_for_duplicate_text(tmp_path):
    cache = EmbeddingCache(tmp_path / "embeddings.sqlite3")
    calls = []

    def embed(texts):
        calls.extend(texts)
        return [[0.1] * settings.embedding_dim for _ in texts]

    try:
        first = embed_texts(["same", "same", "other"], embed, "test-model", cache)
        second = embed_texts(["same", "same", "other"], embed, "test-model", cache)
    finally:
        cache.close()

    assert calls == ["same", "other"]
    assert first == second


def test_embedding_cache_rejects_wrong_vector_count(tmp_path):
    cache = EmbeddingCache(tmp_path / "embeddings.sqlite3")
    try:
        with pytest.raises(ValueError, match="nombre de vecteurs incorrect"):
            embed_texts(["one", "two"], lambda texts: [[0.1]], "test-model", cache)
    finally:
        cache.close()
