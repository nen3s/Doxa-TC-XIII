import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "ai")
from app.agents.evidence import assess, build_citations
from app.ingestion.chunker import chunk_pdf

term = sys.argv[1] if len(sys.argv) > 1 else "power bi"
hits, counts = [], Counter()
for f in sorted(Path("seed/raw").rglob("*.pdf")):
    for c in chunk_pdf(f):
        if term.lower() in c.text.lower():
            hits.append({"document_id": c.document_id, "application_id": None,
                         "filename": c.filename, "section": c.section, "text": c.text})
            counts[assess(c.section, c.text)[0]] += 1

print(f"'{term}' -> {len(hits)} chunks | force des preuves : {dict(counts)}")
cits = build_citations(hits, term)
for cit in cits[:3] + cits[-3:]:
    print(f"- [{cit.section}] {cit.filename} | warning={cit.warning}")
    print("   ", cit.excerpt[:110])