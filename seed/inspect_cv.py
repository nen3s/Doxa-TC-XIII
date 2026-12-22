import sys
from pathlib import Path

import pymupdf as fitz
files = sorted(Path("seed/raw").rglob("*.pdf"))
print("Nombre de PDF :", len(files))
print("Exemples de noms :", [f.name for f in files[:8]])

path = Path(sys.argv[1]) if len(sys.argv) > 1 else files[0]
doc = fitz.open(path)
print("\nFichier :", path.name, "| pages :", len(doc))
for i, page in enumerate(doc):
    print(f"\n--- page {i + 1} ---")
    print(page.get_text()[:2500])