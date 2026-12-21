import json
import sys
from pathlib import Path

sys.path.insert(0, "ai")
from app.ingestion.chunker import chunk_pdf

RAW = Path("seed/raw")
OUT = Path("ai/.cache/upsert_dryrun.jsonl")
BATCH = 64


def to_payload(c, application_id=None, offer_id=None):
    return {
        "document_id": c.document_id,
        "application_id": application_id,  # à fournir par le mapping BE-B
        "offer_id": offer_id,              # idem
        "filename": c.filename,
        "section": c.section,
        "page": c.page,
        "chunk_index": c.chunk_index,
        "language": c.language,
        "duration_hint": c.duration_hint,
        "text": c.text,
        # "embedding": [... 1536 floats ...]  ajouté à l'envoi réel
    }


payloads = [to_payload(c) for f in sorted(RAW.rglob("*.pdf")) for c in chunk_pdf(f)]
batches = [payloads[i : i + BATCH] for i in range(0, len(payloads), BATCH)]

OUT.parent.mkdir(parents=True, exist_ok=True)
with OUT.open("w", encoding="utf-8") as fh:
    for b in batches:
        fh.write(json.dumps({"chunks": b}, ensure_ascii=False) + "\n")

print("chunks :", len(payloads), "| batches de", BATCH, ":", len(batches))
print("fichier :", OUT, f"({OUT.stat().st_size // 1024} Ko)")
sample = dict(payloads[2])
sample["text"] = sample["text"][:80] + "..."
print("exemple :", json.dumps(sample, ensure_ascii=False, indent=2))