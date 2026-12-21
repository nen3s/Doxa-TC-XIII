"""Appels Backend (JWT propagé). Contrat réel : backend/docs/CONTRACT.md."""
from datetime import UTC, datetime, timedelta
from pathlib import Path
import uuid

import httpx

from . import config
from .backend_client import BackendForbidden, BackendUnavailable

CV_DIR = Path(__file__).parent.parent / "data" / "cvs"

_WEEKDAYS = {
    "lundi": 0,
    "monday": 0,
    "mardi": 1,
    "tuesday": 1,
    "mercredi": 2,
    "wednesday": 2,
    "jeudi": 3,
    "thursday": 3,
    "vendredi": 4,
    "friday": 4,
    "samedi": 5,
    "saturday": 5,
    "dimanche": 6,
    "sunday": 6,
}
_INTERVIEW_TYPES = {"HR", "TECHNICAL", "PRACTICAL_TEST", "MANAGER"}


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


def _valid_uuid(value) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, AttributeError, TypeError):
        return None


def _parse_dt(value) -> datetime | None:
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        try:
            dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _window(params) -> tuple[datetime, datetime]:
    now = datetime.now(UTC)
    start = _parse_dt(params.get("date_from"))
    end = _parse_dt(params.get("date_to"))
    text = (params.get("date_range") or "").casefold()
    if not start:
        day = None
        for name, index in _WEEKDAYS.items():
            if name in text:
                today = now.date()
                delta = (index - today.weekday()) % 7
                if delta == 0 and now.hour >= 18:
                    delta = 7
                day = today + timedelta(days=delta)
                break
        if day is None and "demain" in text:
            day = now.date() + timedelta(days=1)
        if day is None and ("aujourd" in text or "today" in text):
            day = now.date()
        if day is not None:
            start = datetime(day.year, day.month, day.day, tzinfo=UTC)
            if day == now.date() and not end:
                start = now
            if not end:
                end = datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(days=1)
        else:
            start = now
    if not end:
        end = start + timedelta(days=7)
    if end <= start:
        end = start + timedelta(days=1)
    return start, end


def _slot_label(start, end) -> str:
    start_dt = _parse_dt(start)
    end_dt = _parse_dt(end)
    if not start_dt:
        return "—"
    label = start_dt.strftime("%d/%m %H:%M")
    if end_dt:
        label += "–" + end_dt.strftime("%H:%M UTC")
    return label


class HttpBackend:
    async def _call(self, user, method, path, **kw):
        headers = {"Authorization": f"Bearer {user.token}"}
        async with httpx.AsyncClient(
            base_url=config.BACKEND_URL,
            timeout=config.settings.ai_timeout_seconds,
        ) as client:
            response = await client.request(method, "/api/v1" + path, headers=headers, **kw)
        if response.status_code in (401, 403):
            raise BackendForbidden(f"Accès refusé ({response.status_code}) par le Backend")
        if response.status_code >= 500:
            raise BackendUnavailable(f"Erreur serveur ({response.status_code}) du Backend")
        response.raise_for_status()
        return response.json()

    async def _propose_unavailability(self, user, params):
        date_from, date_to = _window(params)
        target = _valid_uuid(params.get("evaluator_id")) or getattr(user, "id", None)
        if not target:
            return {"slots": [], "clarification": "Évaluateur introuvable pour signaler l'indisponibilité."}
        reason = params.get("reason") or "Indisponibilité signalée via l'assistant IA"
        unavailability = {
            "evaluator_id": target,
            "start_at": date_from.isoformat(),
            "end_at": date_to.isoformat(),
            "reason": reason,
        }
        label = _slot_label(date_from, date_to)
        return {
            "slots": [{
                "id": f"unavail-{date_from.date().isoformat()}",
                "label": "Indisponibilité",
                "before": "Disponible",
                "after": f"{label} — {reason}",
                "evaluator": target,
            }],
            "unavailability": unavailability,
        }

    async def propose(self, user, params):
        kind = params.get("intent")
        if kind == "UNAVAILABLE":
            return await self._propose_unavailability(user, params)

        raw_app_ids = params.get("application_ids") or []
        app_ids = [valid for valid in (_valid_uuid(v) for v in raw_app_ids) if valid]
        if raw_app_ids and not app_ids:
            return {"slots": [], "clarification": "Identifiant(s) de candidature invalide(s)."}

        offer_id = _valid_uuid(params.get("offer_id")) if params.get("offer_id") else None
        if params.get("offer_id") and not offer_id:
            return {"slots": [], "clarification": "Identifiant d'offre invalide."}
        interview_id = _valid_uuid(params.get("interview_id")) if params.get("interview_id") else None
        if params.get("interview_id") and not interview_id:
            return {"slots": [], "clarification": "Identifiant d'entretien invalide."}

        previous: dict[str, dict] = {}
        try:
            if kind == "RESCHEDULE":
                if interview_id:
                    iv = await self._call(user, "GET", f"/interviews/{interview_id}")
                    app_id = str(iv["application_id"])
                    if app_id not in app_ids:
                        app_ids.append(app_id)
                    previous[app_id] = iv
                if offer_id and not app_ids:
                    interviews = await self._call(
                        user, "GET", "/interviews", params={"offer_id": offer_id}
                    )
                    for iv in interviews:
                        if iv.get("status") in ("PROPOSED", "CONFIRMED"):
                            app_id = str(iv["application_id"])
                            if app_id not in app_ids:
                                app_ids.append(app_id)
                            previous[app_id] = iv
            elif offer_id and not app_ids:
                query = {"size": 100}
                if kind == "PLAN":
                    query["status"] = "PRESELECTED"
                page = await self._call(
                    user, "GET", f"/offers/{offer_id}/applications", params=query
                )
                app_ids = [str(item["id"]) for item in page.get("items", [])]
        except (BackendForbidden, BackendUnavailable):
            raise
        except (KeyError, TypeError, ValueError) as exc:
            return {"slots": [], "clarification": f"Réponse Backend inexploitable : {exc}"}

        app_ids = list(dict.fromkeys(app_ids))
        if not app_ids:
            return {"slots": [], "clarification": "Aucune candidature éligible trouvée pour cette offre."}

        required_skills = params.get("required_skills")
        if required_skills is None:
            required_skills = params.get("skills")
        if required_skills is None:
            required_skills = []
            if offer_id:
                grid = await self._call(user, "GET", f"/offers/{offer_id}/grid")
                required_skills = [c["label"] for c in grid.get("criteria", []) if c.get("label")]
        if not isinstance(required_skills, list):
            required_skills = [str(required_skills)] if required_skills else []
        required_skills = [str(skill) for skill in required_skills]

        date_from, date_to = _window(params)
        duration_min = int(params.get("duration_min") or 60)
        body = {
            "application_ids": app_ids,
            "required_skills": required_skills,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "duration_min": duration_min,
        }
        result = await self._call(user, "POST", "/ai-tools/scheduling/propose", json=body)

        slots = []
        commit_items = []
        interview_type = str(params.get("interview_type") or "").upper()
        if interview_type not in _INTERVIEW_TYPES:
            interview_type = "TECHNICAL"
        for proposal in result.get("proposals", []):
            app_id = str(proposal["application_id"])
            proposed_slots = proposal.get("proposed_slots") or []
            evaluator_ids = [str(e) for e in proposal.get("evaluator_ids", [])]
            if not proposed_slots or not evaluator_ids:
                continue
            old_iv = previous.get(app_id)
            if kind == "RESCHEDULE":
                before = (
                    _slot_label(old_iv.get("start_at"), old_iv.get("end_at"))
                    if old_iv
                    else "Créneau actuel"
                )
            else:
                before = "—"
            after = " | ".join(
                _slot_label(slot.get("start_at"), slot.get("end_at"))
                for slot in proposed_slots
            )
            slots.append({
                "id": app_id,
                "label": f"Candidature {app_id[:8]}",
                "before": before,
                "after": f"{len(proposed_slots)} créneau(x) : {after}",
                "evaluator": ", ".join(evaluator_ids),
                "application_id": app_id,
                "proposed_slots": proposed_slots,
                "evaluator_ids": evaluator_ids,
                "is_fallback": bool(proposal.get("is_fallback")),
            })
            commit_items.append({
                "application_id": app_id,
                "interview_type": interview_type,
                "evaluator_assignments": [
                    {"evaluator_id": evaluator_id, "assigned_skills": list(required_skills)}
                    for evaluator_id in evaluator_ids
                ],
                "proposed_slots": proposed_slots[:5],
                "location_or_link": params.get("location_or_link")
                or "Lien visioconférence envoyé par email",
                "candidate_instructions": params.get("candidate_instructions")
                or "Choisissez le créneau qui vous convient parmi les propositions reçues par email.",
            })

        out = {
            "slots": slots,
            "unschedulable_application_ids": result.get("unschedulable_application_ids", []),
        }
        if commit_items and result.get("confirmation_token"):
            out["commit"] = {
                "confirmation_token": result["confirmation_token"],
                "proposals": commit_items,
            }
        if not slots:
            out["clarification"] = "Aucun créneau compatible n'a été trouvé pour les candidatures éligibles."
        return out

    async def commit(self, user, action_id, payload):
        if payload.get("commit"):
            result = await self._call(
                user, "POST", "/ai-tools/scheduling/commit", json=payload["commit"]
            )
            return {"interview_ids": [str(iv["id"]) for iv in result.get("interviews", [])]}
        if payload.get("unavailability"):
            result = await self._call(
                user, "POST", "/evaluators/unavailability", json=payload["unavailability"]
            )
            return {
                "interview_ids": [],
                "cancelled_interview_ids": result.get("cancelled_interview_ids", []),
            }
        return await self._call(
            user,
            "POST",
            "/ai-tools/scheduling/commit",
            json={"action_id": action_id, **payload},
        )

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
