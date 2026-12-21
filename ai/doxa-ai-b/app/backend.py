"""Appels Backend (JWT propagé). Les routes marquées HYPOTHÈSE sont à valider avec l'équipe BE."""
from pathlib import Path
import httpx
from . import config

CV_DIR = Path(__file__).parent.parent / "data" / "cvs"

def read_cv(application_id: str) -> str:
    for path in sorted(CV_DIR.glob("*")):
        if path.stem != application_id:
            continue
        ext = path.suffix.lower()
        if ext == ".pdf":
            import pymupdf
            with pymupdf.open(path) as doc:
                return "\n".join(page.get_text() for page in doc)
        if ext == ".docx":
            import docx
            return "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
        if ext == ".txt":
            return path.read_text(encoding="utf-8")
    return ""

class HttpBackend:
    async def _call(self, user, method, path, **kw):
        async with httpx.AsyncClient(base_url=config.BACKEND_URL, timeout=15) as c:
            r = await c.request(method, "/api/v1/ai-tools" + path,
                                headers={"Authorization": f"Bearer {user.token}"}, **kw)
            r.raise_for_status()
            return r.json()

    async def propose(self, user, params):
        return await self._call(user, "POST", "/scheduling/propose", json={**params, "dry_run": True})

    async def commit(self, user, action_id, payload):
        return await self._call(user, "POST", "/scheduling/commit", json={"action_id": action_id, **payload})

    async def interview_context(self, user, interview_id):  # HYPOTHÈSE
        return await self._call(user, "GET", f"/interviews/{interview_id}/context")

    async def save_questions(self, user, interview_id, questions):
        return await self._call(user, "POST", f"/interviews/{interview_id}/suggested-questions",
                                json={"questions": questions})

class MockBackend:
    """Données fictives pour développer sans le Backend."""
    def __init__(self):
        self.commits, self.saved = [], {}

    async def propose(self, user, params):
        return {"slots": [
            {"id": "s1", "label": "Candidat démo 1", "before": "Mardi 14h", "after": "Mercredi 10h", "evaluator": "eval-2"},
            {"id": "s2", "label": "Candidat démo 1", "before": "Mardi 14h", "after": "Jeudi 09h", "evaluator": "eval-2"}]}

    async def commit(self, user, action_id, payload):
        self.commits.append(action_id)
        return {"interview_ids": ["int-1"]}

    async def interview_context(self, user, interview_id):
        files = [p for p in sorted(CV_DIR.glob("*")) if p.suffix.lower() in {".pdf", ".docx", ".txt"}]
        return {"cv_text": read_cv(files[0].stem) if files else "",
                "skills": ["Architecture logicielle"],
                "grid": {"version": "v1.0", "requirements": ["Conception d'API"]}}

    async def save_questions(self, user, interview_id, questions):
        self.saved[interview_id] = questions
        return {"ok": True}

backend = MockBackend() if config.MOCK else HttpBackend()
