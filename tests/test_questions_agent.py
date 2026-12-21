import asyncio

from ai.app.agents import questions
from ai.app.backend_client import BackendForbidden
from ai.app.schemas import Questions


def test_question_generation_uses_assigned_skills_and_saves_structured_output(monkeypatch):
    seen = {}
    saved = []

    async def interview_context(user, interview_id):
        return {
            "cv_text": "Candidat test, contact test@example.invalid, +33 6 12 34 56 78.",
            "skills": ["Architecture logicielle"],
            "grid": {"version": "v1.0", "requirements": ["Conception d'API"]},
        }

    async def structured(system, user, model):
        seen["system"] = system
        seen["user"] = user
        return model(
            questions=[
                {
                    "competence": "Architecture logicielle",
                    "question": f"Question {index}",
                    "a_observer": "Clarté du raisonnement",
                }
                for index in range(5)
            ]
        )

    async def save_questions(user, interview_id, items):
        saved.append((interview_id, items))

    monkeypatch.setattr(questions.backend, "interview_context", interview_context)
    monkeypatch.setattr(questions.backend, "save_questions", save_questions)
    monkeypatch.setattr(questions.llm, "structured", structured)

    result = asyncio.run(
        questions.generate(
            user=object(),
            interview_id="interview-1",
        )
    )

    assert len(result) == 5
    assert "Architecture logicielle" in seen["user"]
    assert "test@example.invalid" not in seen["user"]
    assert "+33 6 12 34 56 78" not in seen["user"]
    assert saved[0][0] == "interview-1"
    assert saved[0][1] == result


def test_question_generation_returns_items_when_persistence_forbidden(monkeypatch):
    async def interview_context(user, interview_id):
        return {
            "cv_text": "Expérience SQL.",
            "skills": ["SQL"],
            "grid": {"version": "v1.0", "requirements": ["SQL"]},
        }

    async def structured(system, user, model):
        return model(questions=[
            {"competence": "SQL", "question": f"Question {index}", "a_observer": "Rigueur"}
            for index in range(5)
        ])

    async def save_questions(user, interview_id, items):
        raise BackendForbidden()

    monkeypatch.setattr(questions.backend, "interview_context", interview_context)
    monkeypatch.setattr(questions.backend, "save_questions", save_questions)
    monkeypatch.setattr(questions.llm, "structured", structured)

    result = asyncio.run(questions.generate(user=object(), interview_id="interview-1"))

    assert len(result) == 5
    assert result[0]["competence"] == "SQL"
