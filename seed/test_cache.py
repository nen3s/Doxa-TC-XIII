import sys
from pathlib import Path

sys.path.insert(0, "ai")
from app.ingestion.chunker import chunk_pdf
from app.ingestion.embeddings import EmbeddingCache, embed_texts, fake_embed

calls = {"n": 0}


def counting(texts):
    calls["n"] += len(texts)
    return fake_embed(texts)


cache = EmbeddingCache(Path("ai/.cache/test_embeddings.sqlite3"))
texts = [c.text for c in chunk_pdf(Path("seed/raw/CV-0001.pdf"))]

v1 = embed_texts(texts, counting, "fake", cache)
first = calls["n"]
v2 = embed_texts(texts, counting, "fake", cache)

print("textes :", len(texts))
print("appels 1er passage :", first)
print("appels 2e passage :", calls["n"] - first)
print("résultats identiques :", v1 == v2, "| dimension :", len(v1[0]))