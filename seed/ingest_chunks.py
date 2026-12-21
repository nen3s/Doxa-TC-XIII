"""Script d'ingestion des CV : dry-run par défaut, mode --send pour uploader vers le Backend.

Usage :
    python seed\ingest_chunks.py               # dry-run (comportement actuel)
    python seed\ingest_chunks.py --send        # envoi réel vers le Backend (nécessite INGEST_JWT)
    python seed\ingest_chunks.py --send --limit 10   # limité à 10 CV
    python seed\ingest_chunks.py --mapping seed\mapping.csv  # avec mapping
"""

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, "ai")

from app.ingestion.chunker import chunk_pdf
from app.ingestion.embeddings import EmbeddingCache, embed_texts, fake_embed
from app.llm import embed as llm_embed
from app.backend_client import BackendClient

# Chemins
RAW = Path("seed/raw")
OUT_DRY = Path("ai/.cache/upsert_dryrun.jsonl")
BATCH = 64


def to_payload(c, application_id=None, offer_id=None):
    return {
        "document_id": c.document_id,
        "application_id": application_id,  # fourni par le mapping
        "offer_id": offer_id,              # fourni par le mapping
        "filename": c.filename,
        "section": c.section,
        "page": c.page,
        "chunk_index": c.chunk_index,
        "language": c.language,
        "duration_hint": c.duration_hint,
        "text": c.text,
    }


def parse_mapping(mapping_path: Path) -> dict:
    """Lit le mapping CSV et retourne {cv_file: {application_id, offer_id}}.

    Colonnes attendues : cv_file, application_id, offer_id
    Si une ligne manque application_id ou offer_id, la valeur vaut None.
    """
    mapping = {}
    if not mapping_path.exists():
        print(f"⚠️  Mapping introuvable : {mapping_path}, application_id et offer_id valent None pour tous les CV")
        return mapping

    import csv
    with open(mapping_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cv_file = row.get("cv_file") or row.get("filename") or ""
            if not cv_file:
                continue
            app_id = row.get("application_id") or None
            offer_id = row.get("offer_id") or None
            mapping[cv_file] = {"application_id": app_id, "offer_id": offer_id}
    return mapping


def main():
    parser = argparse.ArgumentParser(description="Ingestion des CV")
    parser.add_argument(
        "--send",
        action="store_true",
        help="Envoi réel vers le Backend (nécessite INGEST_JWT dans l'env)",
    )
    parser.add_argument(
        "--mapping",
        type=Path,
        default=None,
        help="Chemin vers seed\mapping.csv (colonnes cv_file, application_id, offer_id)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Nombre maximal de CV à traiter",
    )
    args = parser.parse_args()

    # Si --send sans INGEST_JWT, refuser
    if args.send and not os.getenv("INGEST_JWT"):
        print("❌  Erreur : variable d'environnement INGEST_JWT introuvable. Définie-la avant de lancer --send.")
        sys.exit(1)

    # Chargement du mapping si fourni
    mapping = {}
    if args.mapping:
        mapping = parse_mapping(args.mapping)

    # Récupérer le token si --send
    token = os.getenv("INGEST_JWT") if args.send else None

    # Step 1 : Chunking (même logique que le dry-run actuel)
    print("(1/4) Parcours des CV dans", RAW)
    payloads = []
    cv_files_processed = 0

    for pdf_path in sorted(RAW.rglob("*.pdf")):
        if args.limit and cv_files_processed >= args.limit:
            print(f"(2) Arrêt après {args.limit} CVs demandés.")
            break

        filename = pdf_path.name
        chunks = chunk_pdf(pdf_path)

        # Récupérer les infos du mapping si disponible
        mapping_info = mapping.get(filename, {})
        application_id = mapping_info.get("application_id")
        offer_id = mapping_info.get("offer_id")

        if application_id is None:
            print(f"  (3) Aucun application_id pour {filename} (via mapping)")
        if offer_id is None:
            print(f"  (3) Aucun offer_id pour {filename} (via mapping)")

        for c in chunks:
            payload = to_payload(
                c,
                application_id=application_id,
                offer_id=offer_id,
            )
            payloads.append(payload)

        cv_files_processed += 1
        print(f"  (4) {filename} : {len(chunks)} chunks")

    total_chunks = len(payloads)
    print(f"(5) Total chunks : {total_chunks} sur {cv_files_processed} CVs")

    # Step 2 : Mode dry-run (comportement actuel)
    if not args.send:
        print("(6) Mode dry-run : generation du fichier local")
        OUT_DRY.parent.mkdir(parents=True, exist_ok=True)
        batches = [payloads[i : i + BATCH] for i in range(0, len(payloads), BATCH)]
        with OUT_DRY.open("w", encoding="utf-8") as fh:
            for b in batches:
                fh.write(json.dumps({"chunks": b}, ensure_ascii=False) + "\n")
        print(f"(7) Fichier ecrit : {OUT_DRY} ({OUT_DRY.stat().st_size // 1024} Ko)")
        sample = dict(payloads[2]) if len(payloads) > 2 else {}
        sample["text"] = sample.get("text", "")[:80] + "..."
        print("(8) Exemple :", json.dumps(sample, ensure_ascii=False, indent=2))
        return

    # Step 3 : Mode envoi reel --send
    print("(9) Mode envoi vers le Backend...")
    client = BackendClient(token=token)

    # Step 3a : Generer les embeddings
    print("(10) Generation des embeddings (input_type='passage')...")
    texts = [p["text"] for p in payloads]

    # Utiliser EmbeddingCache + embed_texts avec llm.embed comme fn
    cache = EmbeddingCache(path=Path("ai/.cache/embeddings.sqlite3"))
    # llm.embed est notre fonction qui POST vers NVIDIA et verifie la dimension
    # Elle accepte input_type="passage" pour les chunks de CV
    embeddings = embed_texts(
        texts,
        embed_fn=llm_embed,
        model=settings.embedding_model,
        cache=cache,
        batch_size=64,
    )

    print(f"  (11) {len(embeddings)} embeddings pret (dimension={len(embeddings[0]) if embeddings else 0})")

    # Step 4 : Associer les embeddings aux payloads
    for i, payload in enumerate(payloads):
        if i < len(embeddings):
            payload["embedding"] = embeddings[i]
        else:
            payload["embedding"] = [0.0] * settings.embedding_dim

    # Step 5 : Envoi par batch via BackendClient.chunks_upsert
    batches = [payloads[i : i + BATCH] for i in range(0, len(payloads), BATCH)]
    print(f"(12) {len(batches)} batches de {BATCH} chunks a envoyer...")

    success_count = 0
    error_count = 0

    for idx, batch in enumerate(batches, start=1):
        try:
            response = client.chunks_upsert(batch)
            if response.status_code == 200:
                success_count += len(batch)
                print(f"  (13) Batch {idx}/{len(batches)} : OK ({len(batch)} chunks)")
            else:
                print(f"  (14) Batch {idx}/{len(batches)} : {response.status_code}")
                error_count += len(batch)
        except Exception as e:
            print(f"  (15) Batch {idx}/{len(batches)} : Erreur - {e}")
            error_count += len(batch)

    client.close()
    print(f"\n(16) Resume : {success_count} envoyes avec succes, {error_count} en erreur")


if __name__ == "__main__":
    main()