import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "ai")
import pymupdf
from app.ingestion.chunker import _heading, chunk_pdf

unknown, n = Counter(), 0
for f in sorted(Path("seed/raw").rglob("*.pdf")):
    if any(c.section == "EXPERIENCE" for c in chunk_pdf(f)):
        continue
    n += 1
    for page in pymupdf.open(f):
        for line in page.get_text().splitlines():
            s = line.strip()
            if (3 <= len(s) <= 35 and len(s.split()) <= 3
                    and not any(ch.isdigit() for ch in s)
                    and not s.startswith(("•", "-")) and not _heading(s)):
                unknown[s] += 1

print("CV sans EXPERIENCE :", n)
for s, c in unknown.most_common(40):
    if c >= 5:
        print(f"{c:4d}  {s}")