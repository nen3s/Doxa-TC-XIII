r"""Chunk local CV PDFs and optionally send them to the Backend.

Dry-run:
    python seed\ingest_chunks.py --input-dir seed\raw

Real upload (requires a reviewed mapping and INGEST_JWT):
    python seed\ingest_chunks.py --send --mapping seed\mapping.csv
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
AI_ROOT = ROOT / "ai"
sys.path.insert(0, str(AI_ROOT))

from app.backend_client import BackendClient
from app.config import settings
from app.ingestion.chunker import chunk_docx, chunk_pdf
from app.ingestion.embeddings import EmbeddingCache, embed_texts
from app.llm import embed as llm_embed

DEFAULT_INPUT_DIR = ROOT / "seed" / "raw"
OUT_DRY = AI_ROOT / ".cache" / "upsert_dryrun.jsonl"
BATCH_SIZE = 64


def to_payload(chunk: Any, application_id: str | None, offer_id: str | None) -> dict[str, Any]:
    return {
        "document_id": chunk.document_id,
        "application_id": application_id,
        "offer_id": offer_id,
        "filename": chunk.filename,
        "section": chunk.section,
        "page": chunk.page,
        "chunk_index": chunk.chunk_index,
        "language": chunk.language,
        "duration_hint": chunk.duration_hint,
        "text": chunk.text,
    }


def parse_mapping(mapping_path: Path) -> dict[str, dict[str, str]]:
    """Load CSV rows keyed by CV filename; the Backend document UUID is required."""
    if not mapping_path.is_file():
        raise FileNotFoundError(f"Fichier de mapping introuvable : {mapping_path}")

    mapping: dict[str, dict[str, str]] = {}
    with mapping_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "document_id" not in reader.fieldnames:
            raise ValueError("Le mapping doit contenir document_id (UUID du document Backend)")
        for row in reader:
            filename = (row.get("cv_file") or row.get("filename") or "").strip()
            document_id = (row.get("document_id") or "").strip()
            if not filename or not document_id:
                raise ValueError("Chaque ligne du mapping doit définir le CV et document_id")
            if filename in mapping:
                raise ValueError(f"CV présent plusieurs fois dans le mapping : {filename}")
            entry = {"document_id": document_id}
            for optional in ("application_id", "offer_id"):
                value = (row.get(optional) or "").strip()
                if value:
                    entry[optional] = value
            mapping[filename] = entry
    return mapping


def discover_documents(input_dir: Path, limit: int | None = None) -> list[Path]:
    if limit is not None and limit < 1:
        raise ValueError("--limit doit être un entier positif")
    if not input_dir.is_dir():
        raise FileNotFoundError(f"Dossier de CV introuvable : {input_dir}")
    files = sorted(
        path
        for path in input_dir.rglob("*")
        if path.is_file() and path.suffix.casefold() in {".pdf", ".docx"}
    )
    if limit is not None:
        files = files[:limit]
    if not files:
        raise ValueError(f"Aucun fichier PDF ou DOCX trouvé dans : {input_dir}")
    return files


def build_payloads(
    input_dir: Path,
    mapping: dict[str, dict[str, str]] | None = None,
    limit: int | None = None,
    require_mapping: bool = False,
) -> list[dict[str, Any]]:
    files = discover_documents(input_dir, limit)
    mapping = mapping or {}
    if require_mapping:
        unmapped = [
            path.name
            for path in files
            if not mapping.get(path.name, {}).get("document_id")
        ]
        if unmapped:
            raise ValueError(
                "Upload refusé : mapping document_id manquant pour "
                + ", ".join(unmapped[:10])
            )

    payloads: list[dict[str, Any]] = []
    for path in files:
        row = mapping.get(path.name, {})
        chunker = chunk_pdf if path.suffix.casefold() == ".pdf" else chunk_docx
        for chunk in chunker(path):
            payload = to_payload(
                chunk,
                application_id=row.get("application_id"),
                offer_id=row.get("offer_id"),
            )
            if row.get("document_id"):
                payload["document_id"] = row["document_id"]
            payloads.append(payload)
    if not payloads:
        raise ValueError("Aucun chunk exploitable n'a été extrait des PDF")
    return payloads


def write_dry_run(
    payloads: list[dict[str, Any]], output: Path | None = None
) -> Path:
    if output is None:
        output = OUT_DRY
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as stream:
        for start in range(0, len(payloads), BATCH_SIZE):
            stream.write(
                json.dumps(
                    {"chunks": payloads[start : start + BATCH_SIZE]},
                    ensure_ascii=False,
                )
                + "\n"
            )
    return output


async def upload_batches(payloads: list[dict[str, Any]], token: str) -> int:
    """Upload all chunks of each Backend document in a single upsert call.

    Le Backend remplace les chunks existants du document à chaque appel :
    regrouper par document_id évite d'effacer un lot précédent.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    for payload in payloads:
        document_id = str(payload.get("document_id") or "").strip()
        if not document_id:
            raise ValueError("Chaque chunk doit avoir un document_id Backend")
        grouped.setdefault(document_id, []).append(payload)
    client = BackendClient(token=token)
    try:
        for document_id, chunks in grouped.items():
            if len(chunks) > 500:
                raise ValueError(
                    f"Trop de chunks pour le document {document_id} (max 500 par appel)"
                )
            await client.chunks_upsert(document_id, chunks)
    finally:
        await client.close()
    return len(payloads)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingestion des CV PDF et DOCX")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--mapping", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--send", action="store_true", help="Uploader vers le Backend réel")
    args = parser.parse_args()

    token = os.getenv("INGEST_JWT")
    if args.send and not token:
        parser.error("--send exige INGEST_JWT")
    if args.send and not args.mapping:
        parser.error("--send exige --mapping pour limiter les chunks à une offre autorisée")

    mapping = parse_mapping(args.mapping) if args.mapping else {}
    payloads = build_payloads(
        args.input_dir,
        mapping=mapping,
        limit=args.limit,
        require_mapping=args.send,
    )
    print(f"{len(payloads)} chunks extraits de {args.input_dir}")

    if not args.send:
        output = write_dry_run(payloads)
        print(f"Dry-run écrit dans {output}")
        return

    cache = EmbeddingCache(path=AI_ROOT / ".cache" / "embeddings.sqlite3")
    try:
        vectors = embed_texts(
            [payload["text"] for payload in payloads],
            embed_fn=lambda texts: llm_embed(texts, input_type="passage"),
            model=settings.embedding_model,
            cache=cache,
        )
    finally:
        cache.close()

    if len(vectors) != len(payloads):
        raise ValueError("Le fournisseur d'embeddings n'a pas renvoyé un vecteur par chunk")
    payloads = [
        {**payload, "embedding": vector}
        for payload, vector in zip(payloads, vectors)
    ]
    uploaded = asyncio.run(upload_batches(payloads, token))
    print(f"{uploaded} chunks envoyés au Backend")


if __name__ == "__main__":
    main()
