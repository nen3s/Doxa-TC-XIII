"""Appels Backend (JWT propagé). Contrat réel : backend/docs/CONTRACT.md."""
from pathlib import Path

import httpx

from . import config
from .agents import planning
from .backend_client import BackendForbidden, BackendRejected, BackendUnavailable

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
        headers = {"Authorization": f"Bearer {user.token}"}
        try:
            async with httpx.AsyncClient(
                base_url=config.BACKEND_URL,
                timeout=config.settings.ai_timeout_seconds,
            ) as client:
                response = await client.request(method, "/api/v1" + path, headers=headers, **kw)
        except httpx.RequestError as exc:
            raise BackendUnavailable(f"Backend injoignable : {exc}") from exc
        if response.status_code in (401, 403):
            raise BackendForbidden(f"Accès refusé ({response.status_code}) par le Backend")
        if response.status_code >= 500:
            raise BackendUnavailable(f"Erreur serveur ({response.status_code}) du Backend")
        if response.status_code >= 400:
            raise BackendRejected(response.status_code, response.text[:300])
        return response.json()

    async def get(self, user, path, **params):
        query = {k: v for k, v in params.items() if v is not None}
        return await self._call(user, "GET", path, params=query)

    async def post(self, user, path, body):
        return await self._call(user, "POST", path, json=body)

    def _propose_unavailability(self, user, params):
        start, end = planning.window(params)
        reason = params.get("reason") or "Indisponibilité signalée via l'assistant IA"
        return {
            "slots": [{
                "label": "Votre disponibilité",
                "before": "Disponible",
                "after": f"Indisponible du {planning.slot_label(start)} au {planning.slot_label(end)} — {reason}",
            }],
            "notes": ["Vos entretiens confirmés sur cette période seront annulés et l'évaluateur interne prévenu."],
            "unavailability": {
                "evaluator_id": user.id,
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "reason": reason,
            },
        }

    async def propose(self, user, params, choose=None):
        if params.get("intent") == "UNAVAILABLE":
            return self._propose_unavailability(user, params)
        return await planning.build(self, user, params, choose)

    async def commit(self, user, action_id, payload):
        """Exécute une proposition confirmée. Un échec partiel est signalé, jamais rejoué."""
        if payload.get("unavailability"):
            result = await self.post(user, "/evaluators/unavailability", payload["unavailability"])
            return {
                "interview_ids": [],
                "cancelled_interview_ids": result.get("cancelled_interview_ids", []),
            }
        done, failed, error = [], [], None
        if payload.get("commit"):
            try:
                result = await self.post(user, "/ai-tools/scheduling/commit", payload["commit"])
                done += [str(iv["id"]) for iv in result["interviews"]]
            except httpx.HTTPError as exc:
                failed.append("nouveaux entretiens")
                error = exc
        for item in payload.get("reschedules", []):
            try:
                result = await self._call(
                    user, "PATCH", f"/interviews/{item['interview_id']}/reschedule", json=item["body"]
                )
                done.append(str(result["id"]))
            except httpx.HTTPError as exc:
                failed.append(item["label"])
                error = exc
        if error and not done:
            raise error
        return {"interview_ids": done, "failed": failed}

    async def interview_context(self, user, interview_id):
        iv = await self._call(user, "GET", f"/interviews/{interview_id}")
        app = await self._call(user, "GET", f"/applications/{iv['application_id']}")
        offer = await self._call(user, "GET", f"/offers/{app['offer_id']}")
        grid = await self._call(user, "GET", f"/offers/{app['offer_id']}/grid")

        documents = [d for d in app.get("documents", []) if not d.get("is_purged")]
        documents.sort(key=lambda d: 0 if d.get("doc_type") == "CV" else 1)
        cv_text = ""
        for document in documents:
            text = await self._call(user, "GET", f"/documents/{document['id']}/text")
            if text.get("doc_type") == "CV" or not cv_text:
                cv_text = text.get("extracted_text") or ""
            if cv_text.strip():
                break

        evaluators = iv.get("evaluators", [])
        own = [e for e in evaluators if str(e.get("evaluator_id")) == str(user.id)]
        skills = list(dict.fromkeys(
            skill
            for assignment in (own or evaluators)
            for skill in (assignment.get("assigned_skills") or [])
        ))

        current_version = offer.get("current_version") or {}
        criteria = grid.get("criteria", [])
        return {
            "cv_text": cv_text,
            "skills": skills,
            "grid": {
                "version": current_version.get("version_number") or "",
                "requirements": [c["label"] for c in criteria if c.get("label")],
                "criteria": criteria,
            },
            "job": {
                "title": current_version.get("title") or "",
                "missions": current_version.get("description") or "",
            },
            "candidate_name": (app.get("candidate") or {}).get("full_name") or "",
        }

    async def save_questions(self, user, interview_id, questions):
        payload = {
            "questions": [
                {
                    "skill": q.get("competence") or q.get("skill") or "Général",
                    "question": q.get("question", ""),
                    "rationale": q.get("a_observer") or q.get("rationale") or "",
                }
                for q in questions
            ]
        }
        return await self._call(
            user,
            "POST",
            f"/ai-tools/interviews/{interview_id}/suggested-questions",
            json=payload,
        )


class MockBackend:
    """Données fictives pour développer sans le Backend."""
    def __init__(self):
        self.commits, self.saved = [], {}

    async def get(self, user, path, **params):
        return {"items": []} if path in ("/offers", "/applications") else []

    async def propose(self, user, params, choose=None):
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
