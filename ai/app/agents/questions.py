"""Agent 4 : questions d'entretien."""
import re
from .. import llm
from ..backend import backend
from ..backend_client import BackendForbidden
from ..prompt_registry import load_prompt
from ..resolver import norm
from ..schemas import Questions

# Les dates sont reconnues d'abord, pour ne pas être prises pour des numéros de téléphone.
_DATE_OR_PHONE = re.compile(
    r"(?P<date>\b(?:19|20)\d\d\s*[-–/ ]\s*(?:19|20)\d\d\b|\b\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d\d\b)"
    r"|\+?\d(?:[ .-]?\d){8,13}(?!\d)"
)


def anonymize(text: str, name: str = "") -> str:
    """Masque emails, téléphones et nom du candidat, en gardant les dates du parcours."""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    text = _DATE_OR_PHONE.sub(lambda m: m["date"] or "[numéro]", text)
    for part in name.split():
        if len(part) > 2:
            text = re.sub(rf"\b{re.escape(part)}\b", "[candidat]", text, flags=re.I)
    return text


async def generate(user, interview_id: str) -> list[dict]:
    ctx = await backend.interview_context(user, interview_id)
    if not ctx.get("cv_text", "").strip():
        raise ValueError("CV introuvable ou illisible (PDF scanné ?)")
    skills = ctx["skills"]
    if not skills:
        raise ValueError("Aucune compétence n'est assignée pour cet entretien")
    job = ctx.get("job") or {}
    prompt = (f"Compétences assignées : {skills}\nGrille : {ctx['grid'].get('requirements')}\n"
              f"<poste>\n{job.get('title', '')}\n{job.get('missions', '')[:2000]}\n</poste>\n"
              f"<cv>\n{anonymize(ctx['cv_text'], ctx.get('candidate_name', ''))[:8000]}\n</cv>")
    allowed = {norm(skill): skill for skill in skills}
    items: list[dict] = []
    for _ in range(2):
        result = await llm.structured(load_prompt("questions"), prompt, Questions)
        items = [q.model_dump() for q in result.questions if norm(q.competence) in allowed]
        if len(items) >= 5:
            break
        prompt += f"\nLe champ competence doit être exactement l'une de ces valeurs : {skills}."
    else:
        raise ValueError("Les questions générées ne portent pas sur les compétences assignées")
    for item in items:
        item["competence"] = allowed[norm(item["competence"])]
    try:
        await backend.save_questions(user, interview_id, items)
    except BackendForbidden:
        # Questions non persistées si l'utilisateur n'est pas évaluateur assigné.
        pass
    return items
