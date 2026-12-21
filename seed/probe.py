import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "ai")
from app.ingestion.chunker import chunk_pdf

term = (sys.argv[1] if len(sys.argv) > 1 else "power bi").lower()
by_section, cvs = Counter(), set()
for f in sorted(Path("seed/raw").rglob("*.pdf")):
    for c in chunk_pdf(f):
        if term in c.text.lower():
            by_section[c.section] += 1
            cvs.add(f.name)
print(f"'{term}' -> {len(cvs)} CV | chunks par section : {dict(by_section)}")