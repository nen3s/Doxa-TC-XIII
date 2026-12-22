"""Réindexe les documents déjà présents dans le Backend, à partir de leur texte extrait.

Le seed Backend écrit des vecteurs factices : sans cette étape, la recherche dans les CV ne trouve rien.

    INGEST_JWT=<jeton DRH ou recruteur> python seed/reindex_backend.py
"""
import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai"))

from app.backend import HttpBackend
from app.backend_client import BackendClient
from app.ingestion.chunker import _chunk_items
from app.llm import embed


def split(filename: str, text: str) -> list[dict]:
    """Découpe par section ; un texte sans titre reconnu devient un seul passage « CV »."""
    items = [(None, line.strip()) for line in text.splitlines() if line.strip()]
    chunks = _chunk_items(Path(filename), items, 900) if items else []
    if chunks:
        return [{"section": c.section, "page": c.page, "content": c.text} for c in chunks]
    return [{"section": "CV", "page": None, "content": text}] if text.strip() else []


async def main() -> None:
    token = os.environ.get("INGEST_JWT")
    if not token:
        sys.exit("INGEST_JWT est obligatoire")
    api, user, client = HttpBackend(), SimpleNamespace(token=token), BackendClient(token)
    documents = passages = page = 0
    try:
        while True:
            page += 1
            batch = await api.get(user, "/applications", page=page, size=100)
            for item in batch["items"]:
                application = await api.get(user, f"/applications/{item['id']}")
                for document in application["documents"]:
                    if document["is_purged"]:
                        continue
                    text = await api.get(user, f"/documents/{document['id']}/text")
                    chunks = split(text["filename"], text["extracted_text"] or "")
                    if not chunks:
                        print(f"Ignoré, sans texte : {text['filename']}")
                        continue
                    vectors = embed([c["content"] for c in chunks])
                    await client.chunks_upsert(
                        document["id"], [{**c, "embedding": v} for c, v in zip(chunks, vectors)]
                    )
                    documents, passages = documents + 1, passages + len(chunks)
            if page * 100 >= batch["total"]:
                break
    finally:
        await client.close()
    print(f"{documents} documents réindexés, {passages} passages")


if __name__ == "__main__":
    asyncio.run(main())
