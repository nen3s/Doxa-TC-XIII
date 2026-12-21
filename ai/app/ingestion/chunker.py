import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from docx import Document as open_docx
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

SECTION_ALIASES = {
    "SUMMARY": ["profil", "profile", "resume", "summary", "about me", "a propos"],
    "EXPERIENCE": [
        "experience professionnelle", "experiences professionnelles",
        "professional experience", "work experience", "experience", "experiences",
    ],
    "EDUCATION_TRAINING": ["formation", "formations", "education", "parcours academique", "training", "trainings"],
    "CERTIFICATION": ["certifications", "certification", "certificats"],
    "SKILLS": [
        "competences", "competences techniques", "skills", "technical skills",
        "hard skills", "soft skills", "qualites personnelles",
    ],
    "PROJECTS": ["projets", "projects", "projets universitaires", "projets personnels", "projets academiques", "academic projects"],
    "ACTIVITIES": ["organisations", "hackatons", "hackathons", "vie associative", "extracurricular activities", "benevolat", "volunteering"],
    "LANGUAGES": ["langues", "languages"],
    "INTERESTS": ["centres d'interet", "interests", "loisirs"],
}
SECTION_BY_ALIAS = {a: s for s, aliases in SECTION_ALIASES.items() for a in aliases}

DURATION = re.compile(
    r"\b\d+\s*(?:jours?|days?|semaines?|weeks?|mois|months?|ans?|years?)\b", re.I
)
DATE_RANGE = re.compile(
    r"(?:\d{2}/)?\d{4}\s*[–-]\s*(?:(?:\d{2}/)?\d{4}|Pr.{0,3}sent|Present|Actuel\w*|Current|Today)",
    re.I,
)
SHORT_TRAINING = re.compile(
    r"bootcamp|workshop|atelier|webinaire|mooc|formation courte", re.I
)

FR_WORDS = {"de", "des", "et", "le", "la", "les", "du", "en", "une", "pour", "avec", "au"}
EN_WORDS = {"the", "and", "of", "with", "for", "in", "to", "on", "at", "by"}


@dataclass
class Chunk:
    document_id: str
    filename: str
    section: str
    page: int | None
    chunk_index: int
    text: str
    language: str
    duration_hint: str | None


def norm(s: str) -> str:
    s = s.replace("’", "'").replace("´", "")
    s = unicodedata.normalize("NFKD", s)
    s = re.sub(r"\s+(?=[\u0300-\u036f])", "", s)  # espace avant accent combinant
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z' ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def detect_language(text: str) -> str:
    words = re.findall(r"[a-zà-ÿ']+", text.lower())
    fr = sum(w in FR_WORDS for w in words)
    en = sum(w in EN_WORDS for w in words)
    return "fr" if fr >= en else "en"


def duration_hint(text: str) -> str | None:
    hints = [m.group(0) for rx in (DURATION, DATE_RANGE, SHORT_TRAINING) if (m := rx.search(text))]
    return "; ".join(hints) or None


ENTRY_SECTIONS = {"EXPERIENCE", "PROJECTS", "ACTIVITIES", "EDUCATION_TRAINING", "CERTIFICATION"}


def _heading(line: str) -> str | None:
    if len(line) > 40 or line.startswith(("•", "-")):
        return None
    return SECTION_BY_ALIAS.get(norm(line))


def _size(items) -> int:
    return sum(len(t) + 1 for _, t in items)


def _split(items, max_chars: int):
    groups, cur, size = [], [], 0
    for item in items:
        if cur and size + len(item[1]) > max_chars:
            groups.append(cur)
            cur, size = [], 0
        cur.append(item)
        size += len(item[1]) + 1
    if cur:
        groups.append(cur)
    return groups


def _entries(items):
    """Une entrée = poste / projet / formation, repérée par sa plage de dates."""
    starts = []
    for i, (_, line) in enumerate(items):
        if DATE_RANGE.search(line):
            short_date = len(line) <= 30 and i > 0 and not items[i - 1][1].startswith(("•", "-"))
            s = i - 1 if short_date else i  # le titre précède souvent la date
            if not starts or s - starts[-1] >= 2:
                starts.append(s)
    cuts = sorted({0, *starts})
    return [items[a:b] for a, b in zip(cuts, cuts[1:] + [len(items)]) if items[a:b]]


def _chunk_items(path: Path, items: list[tuple[int | None, str]], max_chars: int) -> list[Chunk]:
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    language = detect_language(" ".join(t for _, t in items))

    blocks, section, cur = [], "HEADER", None
    for pno, line in items:
        sec = _heading(line)
        if sec:
            section, cur = sec, None
            continue
        if cur is None:
            cur = (section, [])
            blocks.append(cur)
        cur[1].append((pno, line))

    chunks, idx = [], 0
    for section, block in blocks:
        if section == "HEADER":  # nom, ville : pas de valeur de preuve, non indexé
            continue
        if section in ENTRY_SECTIONS:
            groups = [
                g
                for e in _entries(block)
                for g in (_split(e, max_chars) if _size(e) > max_chars else [e])
            ]
        else:
            groups = _split(block, max_chars)
        for group in groups:
            text = "\n".join(t for _, t in group)
            if len(text) < 20:
                continue
            chunks.append(
                Chunk(path.stem, path.name, section, group[0][0], idx, text,
                      language, duration_hint(text))
            )
            idx += 1
    return chunks


def chunk_pdf(path: Path, max_chars: int = 900) -> list[Chunk]:
    with pymupdf.open(path) as doc:
        items = [
            (pno, line.strip())
            for pno, page in enumerate(doc, start=1)
            for line in page.get_text().splitlines()
            if line.strip()
        ]
    return _chunk_items(path, items, max_chars)


def chunk_docx(path: Path, max_chars: int = 900) -> list[Chunk]:
    document = open_docx(str(path))
    items: list[tuple[int | None, str]] = []
    for block in document.element.body.iterchildren():
        if isinstance(block, CT_P):
            text = Paragraph(block, document).text
        elif isinstance(block, CT_Tbl):
            table = Table(block, document)
            text = "\n".join(
                "\t".join(cell.text for cell in row.cells)
                for row in table.rows
            )
        else:
            continue
        items.extend((None, line.strip()) for line in text.splitlines() if line.strip())
    return _chunk_items(path, items, max_chars)