import re

from ..schemas import Citation

STRONG, MEDIUM, WEAK = "STRONG", "MEDIUM", "WEAK"
_ORDER = {STRONG: 0, MEDIUM: 1, WEAK: 2}

# Durées explicitement courtes : une expérience qui n'en est pas vraiment une
SHORT = re.compile(r"\b\d+\s*(?:jours?|days?|semaines?|weeks?)\b|bootcamp", re.I)

_RULES = {
    "EXPERIENCE": (STRONG, None),
    "PROJECTS": (MEDIUM, "Preuve issue d'un projet, pas d'un poste professionnel"),
    "ACTIVITIES": (MEDIUM, "Preuve issue d'une activité associative, pas d'un poste professionnel"),
    "EDUCATION_TRAINING": (WEAK, "Mention dans une formation, pas dans une expérience professionnelle"),
    "CERTIFICATION": (WEAK, "Mention dans une certification, pas dans une expérience professionnelle"),
    "SKILLS": (WEAK, "Mention isolée dans la liste de compétences, sans contexte d'usage"),
    "LANGUAGES": (WEAK, "Mention dans une section sans valeur de preuve (langues)"),
    "INTERESTS": (WEAK, "Mention dans les centres d'int\u00e9r\u00eat, pas dans une exp\u00e9rience"),
    "SUMMARY": (WEAK, "Déclaration dans le profil, non étayée par une expérience"),
}


def assess(section: str, text: str) -> tuple[str, str | None]:
    """Retourne (force de la preuve, warning). Règles déterministes, sans LLM."""
    strength, warning = _RULES.get(section, (WEAK, "Section non reconnue : preuve à vérifier"))
    if strength != WEAK and SHORT.search(text):
        return WEAK, "Mention liée à une activité de très courte durée (quelques jours, bootcamp)"
    return strength, warning


def make_excerpt(text: str, term: str | None = None, width: int = 300) -> str:
    flat = " ".join(text.split())
    if len(flat) <= width:
        return flat
    i = flat.lower().find(term.lower()) if term else -1
    start = max(0, i - width // 3) if i >= 0 else 0
    return flat[start : start + width]


def build_citations(hits: list[dict], term: str | None = None) -> list[Citation]:
    """hits : dicts avec document_id, application_id, filename, section, text. Preuves fortes d'abord."""
    scored = []
    for h in hits:
        strength, warning = assess(h["section"], h["text"])
        scored.append((
            strength,
            Citation(
                document_id=h["document_id"],
                application_id=h.get("application_id"),
                filename=h["filename"],
                section=h["section"],
                page=h.get("page"),
                excerpt=make_excerpt(h["text"], term),
                warning=warning,
            ),
        ))
    scored.sort(key=lambda x: _ORDER[x[0]])
    return [c for _, c in scored]