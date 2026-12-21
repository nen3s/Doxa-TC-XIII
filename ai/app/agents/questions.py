"""Agent 4 : questions d'entretien."""
import re
from .. import llm
from ..backend import backend
from ..backend_client import BackendForbidden
from ..prompt_registry import load_prompt
from ..schemas import Questions

def anonymize(text: str) -> str:
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    return re.sub(r"\+?\d[\d .-]{7,}\d", "[numéro]", text)

async def generate(user, interview_id: str) -> list[dict]:
    ctx = await backend.interview_context(user, interview_id)
    if not ctx.get("cv_text", "").strip():
        raise ValueError("CV introuvable ou illisible (PDF scanné ?)")
    prompt = (f"Compétences assignées : {ctx['skills']}\nGrille : {ctx['grid']}\n"
              f"<cv>\n{anonymize(ctx['cv_text'])[:8000]}\n</cv>")
    result = await llm.structured(load_prompt("questions"), prompt, Questions)
    items = [q.model_dump() for q in result.questions]
    try:
        await backend.save_questions(user, interview_id, items)
    except BackendForbidden:
        # Questions non persistées si l'utilisateur n'est pas évaluateur assigné.
        pass
    return items
