import re
from collections import Counter
from pathlib import Path

import pymupdf

files = sorted(Path("seed/raw").rglob("*.pdf"))
heads, pages, empty = Counter(), Counter(), []

for f in files:
    doc = pymupdf.open(f)
    pages[len(doc)] += 1
    text = "\n".join(p.get_text() for p in doc)
    if len(text.strip()) < 200:
        empty.append(f.name)
    for line in text.splitlines():
        s = line.strip()
        if (3 <= len(s) <= 40 and len(s.split()) <= 4
                and not s.startswith(("•", "-")) and not re.search(r"\d", s)):
            heads[s] += 1

print("Pages par CV :", dict(pages))
print("PDF sans texte :", len(empty), empty[:10])
print("\nLignes courtes les plus fréquentes (>= 15 CV) :")
for text, n in heads.most_common(80):
    if n >= 15:
        print(f"{n:4d}  {text}")