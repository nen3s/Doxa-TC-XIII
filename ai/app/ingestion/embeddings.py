import hashlib
import json
import sqlite3
from collections.abc import Callable
from pathlib import Path

from ..config import settings


class EmbeddingCache:
    """Cache disque (SQLite) : un texte + un modèle ne sont payés qu'une fois."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path or settings.embedding_cache_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.execute("CREATE TABLE IF NOT EXISTS emb (key TEXT PRIMARY KEY, vec TEXT NOT NULL)")

    @staticmethod
    def key(model: str, text: str) -> str:
        return hashlib.sha256(f"{model}\n{text}".encode()).hexdigest()

    def get_many(self, keys: set[str]) -> dict[str, list[float]]:
        keys = list(keys)
        out: dict[str, list[float]] = {}
        for i in range(0, len(keys), 500):
            part = keys[i : i + 500]
            marks = ",".join("?" * len(part))
            for k, v in self.db.execute(f"SELECT key, vec FROM emb WHERE key IN ({marks})", part):
                out[k] = json.loads(v)
        return out

    def put_many(self, items: dict[str, list[float]]) -> None:
        self.db.executemany(
            "INSERT OR REPLACE INTO emb VALUES (?, ?)",
            [(k, json.dumps(v)) for k, v in items.items()],
        )
        self.db.commit()

    def close(self) -> None:
        self.db.close()


def embed_texts(
    texts: list[str],
    embed_fn: Callable[[list[str]], list[list[float]]],
    model: str,
    cache: EmbeddingCache,
    batch_size: int = 64,
) -> list[list[float]]:
    """Retourne un vecteur par texte. N'appelle embed_fn que pour les textes absents du cache."""
    keys = [cache.key(model, t) for t in texts]
    found = cache.get_many(set(keys))
    missing = {k: t for k, t in zip(keys, texts) if k not in found}

    items = list(missing.items())
    for i in range(0, len(items), batch_size):
        batch = items[i : i + batch_size]
        vecs = embed_fn([t for _, t in batch])
        if len(vecs) != len(batch):
            raise ValueError("Le fournisseur a renvoyé un nombre de vecteurs incorrect")
        if any(len(v) != settings.embedding_dim for v in vecs):
            raise ValueError(f"Dimension attendue : {settings.embedding_dim}")
        new = {k: v for (k, _), v in zip(batch, vecs)}
        cache.put_many(new)  # sauvegarde à chaque batch : une coupure ne perd rien
        found.update(new)
    return [found[k] for k in keys]


def fake_embed(texts: list[str], dim: int | None = None) -> list[list[float]]:
    """Faux embeddings déterministes pour tester la plomberie sans clé API (aucun sens sémantique)."""
    dim = dim or settings.embedding_dim
    out = []
    for t in texts:
        h = hashlib.sha256(t.encode()).digest()
        out.append([h[i % 32] / 255 - 0.5 for i in range(dim)])
    return out