import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "ai")
from app.ingestion.chunker import chunk_pdf

files = sorted(Path("seed/raw").rglob("*.pdf"))
by_section, langs, sizes, no_exp = Counter(), Counter(), [], []

for f in files:
    chunks = chunk_pdf(f)
    sizes.append(len(chunks))
    by_section.update(c.section for c in chunks)
    langs[chunks[0].language if chunks else "?"] += 1
    if not any(c.section == "EXPERIENCE" for c in chunks):
        no_exp.append(f.name)

print("CV :", len(files), "| chunks :", sum(sizes), "| min/max par CV :", min(sizes), max(sizes))
print("Chunks par section :", dict(by_section))
print("Langues :", dict(langs))
print("CV sans section EXPERIENCE :", len(no_exp), no_exp[:5])

target = sys.argv[1] if len(sys.argv) > 1 else "CV-0001"
print(f"\n=== {target} ===")
for c in chunk_pdf(Path(f"seed/raw/{target}.pdf")):
    print(f"[{c.section}] p{c.page} hint={c.duration_hint} | {c.text[:110]!r}")