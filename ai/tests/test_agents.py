"""Scénarios de l'assistant : LLM simulé, Backend HTTP simulé avec le contrat réel."""
import json
import re
from datetime import datetime, timedelta

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app import backend as backend_module, config, graph, llm, resolver
from app.agents import divergence_agent, planning, questions, rag_agent, scheduling
from app.main import app

client = TestClient(app)
COORD, MEHDI, SOFIA = (f"{n}0000000-0000-4000-8000-000000000000" for n in (1, 2, 3))
OFFER, OTHER_OFFER, OMAR, NADIA, SARAH1, SARAH2 = (
    f"{n}0000000-0000-4000-8000-00000000000a" for n in (1, 2, 3, 4, 5, 6))
IV_OMAR = "70000000-0000-4000-8000-00000000000b"
NOW = datetime.now(planning.LOCAL_TZ).replace(minute=0, second=0, microsecond=0)
ROLES = {COORD: "INTERNAL_EVALUATOR", MEHDI: "OPERATIONAL_EVALUATOR"}


def day(n, hour=0):
    return (NOW + timedelta(days=n)).replace(hour=hour)


class FakeApi(backend_module.HttpBackend):
    """Données en mémoire ; toute écriture est enregistrée dans `writes`."""

    def __init__(self):
        self.writes, self.unavailable, self.patch_fails = [], set(), False
        self.people = [
            {"id": MEHDI, "full_name": "Mehdi Kaci", "skills": ["Architecture logicielle", "Python"]},
            {"id": SOFIA, "full_name": "Sofia Mansouri", "skills": ["PostgreSQL"]},
        ]
        self.offers = [self.offer(OFFER, "Analyste de données", "Python, PostgreSQL"),
                       self.offer(OTHER_OFFER, "Chargé de communication", "Rédaction")]
        self.apps = [self.app(OMAR, "Omar Belkacem", OFFER, "INTERVIEW_SCHEDULED"),
                     self.app(NADIA, "Nadia Cherif", OFFER, "PRESELECTED"),
                     self.app(SARAH1, "Sarah Mansour", OFFER, "RECEIVED"),
                     self.app(SARAH2, "Sarah Mansour", OTHER_OFFER, "PRESELECTED")]
        self.interviews = [{
            "id": IV_OMAR, "application_id": OMAR, "status": "CONFIRMED", "interview_type": "TECHNICAL",
            "start_at": day(3, 10).isoformat(), "end_at": day(3, 11).isoformat(), "proposed_slots": [],
            "candidate_constraint_text": None, "location_or_link": "Salle B2", "candidate_instructions": "CV",
            "evaluators": [{"evaluator_id": MEHDI, "assigned_skills": ["Python"]}],
        }]

    @staticmethod
    def offer(id_, title, qualifications):
        return {"id": id_, "status": "OPEN", "current_version": {
            "title": title, "qualifications": qualifications, "description": "Missions", "version_number": "v1.0"}}

    @staticmethod
    def app(id_, name, offer_id, status):
        return {"id": id_, "offer_id": offer_id, "status": status, "candidate": {"full_name": name},
                "documents": [{"id": "doc", "doc_type": "CV", "is_purged": False}]}

    async def _call(self, user, method, path, params=None, json=None):
        params = params or {}
        if method != "GET" and path != "/ai-tools/scheduling/propose":
            if method == "PATCH" and self.patch_fails:
                raise backend_module.BackendRejected(409, "conflit")
            self.writes.append((method, path, json))
        if path == "/users":
            return self.people
        if path == "/offers":
            return {"items": self.offers}
        if path == "/applications":
            return {"items": [a for a in self.apps if params["q"].casefold() in a["candidate"]["full_name"].casefold()]}
        if path == "/interviews":
            return self.interviews
        if path == "/availability/slots":
            if self.unavailable & set(params["evaluator_ids"].split(",")):
                return []
            start = datetime.fromisoformat(params["date_from"]).astimezone(planning.LOCAL_TZ)
            stop = datetime.fromisoformat(params["date_to"])
            slots = [start.replace(hour=h, minute=0) for h in range(9, 13)]
            return [{"start_at": s.isoformat(), "end_at": (s + timedelta(hours=1)).isoformat()}
                    for s in slots if start <= s and s + timedelta(hours=1) <= stop]
        if path.endswith("/grid"):
            return {"criteria": [{"label": "Communication"}]}
        if path.endswith("/applications"):
            return {"items": [a for a in self.apps if a["offer_id"] in path and a["status"] == params["status"]]}
        if path.endswith("/text"):
            return {"doc_type": "CV", "extracted_text": "Omar Belkacem. Python 2019-2021. 0555 12 34 56."}
        if path == "/ai-tools/scheduling/propose":
            return {"confirmation_token": "jeton", "expires_at": (NOW + timedelta(minutes=75)).isoformat()}
        if path == "/ai-tools/scheduling/commit":
            return {"interviews": [{"id": IV_OMAR} for _ in json["proposals"]]}
        if path.endswith("/reschedule"):
            return {"id": IV_OMAR}
        if path.endswith("/suggested-questions"):
            return {}
        for collection in (self.offers, self.apps, self.interviews):
            for item in collection:
                if path.endswith(item["id"]):
                    return item
        raise backend_module.BackendRejected(404)


@pytest.fixture(autouse=True)
def api(monkeypatch):
    fake = FakeApi()
    for module in (graph, scheduling, questions):
        monkeypatch.setattr(module, "backend", fake)
    return fake


@pytest.fixture
def ask(monkeypatch):
    """Envoie un message ; `replies` sont les réponses successives du LLM."""
    prompts = []

    def send(message, *replies, user=COORD, role=None, **body):
        queue = list(replies)

        async def chat(messages):
            prompts.append(messages[-1]["content"])
            return json.dumps(queue.pop(0))

        monkeypatch.setattr(llm, "chat", chat)
        response = client.post("/ai/chat", json={"message": message, **body}, headers=auth(user, role))
        return response.json()

    send.prompts = prompts
    return send


def auth(user, role=None):
    key = config.JWT_SECRET or "cle-de-test-locale-de-32-octets!!"
    return {"Authorization": "Bearer " + jwt.encode({"sub": user, "role": role or ROLES[user]}, key, algorithm="HS256")}


def confirm(response, monkeypatch):
    async def ready(user, interview_id):
        return True
    monkeypatch.setattr(scheduling, "_prepare_questions", ready)
    return client.post(f"/ai/actions/{response['proposed_action']['action_id']}/confirm", headers=auth(COORD))


PLAN = {"intent": "PLAN", "offer_name": "Analyste de données"}


def test_absent_evaluator_moves_the_active_interview(ask, api, monkeypatch):
    """Scénario 1 : l'ancien entretien est remplacé, pas doublé, et jamais replacé pendant l'absence."""
    result = ask("Reprogramme les entretiens de Mehdi, il est absent", {
        "intent": "RESCHEDULE", "evaluator_name": "Mehdi",
        "source_from": day(3).isoformat(), "source_to": day(4).isoformat()})
    row = result["proposed_action"]["diff_rows"][0]
    assert "Omar Belkacem" in row["label"] and "Mehdi Kaci" in row["after"]
    assert f"{day(3):%d/%m}" in row["before"] and f"{day(3):%d/%m}" not in row["after"]
    assert api.writes == []
    assert confirm(result, monkeypatch).status_code == 200
    assert [(m, p) for m, p, _ in api.writes] == [("PATCH", f"/interviews/{IV_OMAR}/reschedule")]
    assert len(api.writes[0][2]["proposed_slots"]) == 3


def test_cancelled_interview_gets_a_competent_replacement(ask, api, monkeypatch):
    api.interviews[0]["status"] = "CANCELLED_EVALUATOR"
    api.unavailable = {MEHDI}
    api.people[1]["skills"].append("Python")
    result = ask("Reprogramme", {"intent": "RESCHEDULE", "evaluator_name": "Mehdi"})
    assert "Sofia Mansouri (remplaçant)" in result["proposed_action"]["diff_rows"][0]["after"]
    confirm(result, monkeypatch)
    method, path, body = api.writes[0]
    assert path == "/ai-tools/scheduling/commit"
    assert body["proposals"][0]["evaluator_assignments"] == [{"evaluator_id": SOFIA, "assigned_skills": ["Python"]}]


def test_no_competent_replacement_is_said_and_can_be_chosen(ask, api):
    api.interviews[0]["status"] = "CANCELLED_EVALUATOR"
    api.unavailable = {MEHDI}
    intent = {"intent": "RESCHEDULE", "evaluator_name": "Mehdi"}
    refused = ask("Reprogramme", intent)
    assert refused["proposed_action"] is None
    assert "Aucun autre évaluateur" in refused["message"] and "Sofia Mansouri" in refused["message"]
    accepted = ask("avec Sofia", {**intent, "with_evaluator_names": ["Sofia"]})
    assert "Sofia Mansouri" in accepted["proposed_action"]["diff_rows"][0]["after"]


def test_active_interview_cannot_change_evaluator(ask, api):
    result = ask("Remplace Mehdi par Sofia", {
        "intent": "RESCHEDULE", "evaluator_name": "Mehdi", "with_evaluator_names": ["Sofia"]})
    assert result["proposed_action"] is None
    assert "indisponibilité" in result["message"]


def test_reschedule_without_date_asks_for_it(ask):
    """Scénario 2."""
    result = ask("Reprogramme l'entretien d'Omar", {"intent": "RESCHEDULE", "candidate_names": ["Omar"]})
    assert result["message"] == "Vers quelle période faut-il reprogrammer ?"


def test_plan_by_offer_name_assigns_each_evaluator_his_skills(ask, api, monkeypatch):
    """Scénarios 3 et 10."""
    result = ask("Organise les entretiens", PLAN)
    row = result["proposed_action"]["diff_rows"][0]
    assert "Nadia Cherif" in row["label"]
    assert len(set(re.findall(r"\d\d/\d\d", row["after"]))) == 3
    confirm(result, monkeypatch)
    proposal = api.writes[0][2]["proposals"][0]
    assert {a["evaluator_id"]: a["assigned_skills"] for a in proposal["evaluator_assignments"]} == {
        MEHDI: ["Python"], SOFIA: ["PostgreSQL"]}


def test_two_candidates_never_share_a_slot(ask, api):
    api.apps.append(api.app(OTHER_OFFER.replace("2", "8", 1), "Lina Haddad", OFFER, "PRESELECTED"))
    ask("Organise", PLAN)
    action = next(reversed(scheduling.PENDING.values()))["action"]
    slots = [s["start_at"] for p in action.payload["commit"]["proposals"] for s in p["proposed_slots"]]
    assert len(slots) == len(set(slots)) == 6


def test_candidate_with_active_interview_is_not_planned_twice(ask, api):
    api.interviews[0]["application_id"] = NADIA
    result = ask("Organise", PLAN)
    assert result["proposed_action"] is None and "déjà un entretien" in result["message"]


def test_no_competent_evaluator(ask):
    """Scénario 4."""
    result = ask("Planifie avec un expert Kubernetes", {**PLAN, "required_skills": ["Kubernetes"]})
    assert result["proposed_action"] is None
    assert "Aucun évaluateur n'a déclaré ces compétences : Kubernetes" in result["message"]


def test_constraint_only_keeps_slots_known_to_the_backend(ask, api):
    result = ask("jeudi matin", {**PLAN, "candidate_constraint": "le matin"}, {"slot_ids": ["c2", "c3", "c4", "inventé"]})
    assert "10:00" in result["proposed_action"]["diff_rows"][0]["after"]
    assert "09:00" not in result["proposed_action"]["diff_rows"][0]["after"]


QUESTION = {"question": "Q", "a_observer": "O"}


def test_operational_evaluator_gets_questions_on_his_skills(ask, api):
    """Scénario 5 : le candidat est nommé, les compétences hors sujet sont rejetées."""
    result = ask("Questions pour Omar", {"intent": "QUESTIONS", "candidate_names": ["Omar"]},
                 {"questions": [{**QUESTION, "competence": "Cuisine"}] * 5},
                 {"questions": [{**QUESTION, "competence": "python"}] * 5}, user=MEHDI)
    assert result["message"].count("[Python]") == 5
    prompt = ask.prompts[-1]
    assert "2019-2021" in prompt and "Omar" not in prompt and "0555" not in prompt
    assert "Analyste de données" in prompt
    assert {q["skill"] for q in api.writes[0][2]["questions"]} == {"Python"}


def test_unreadable_cv_is_explained(ask, api, monkeypatch):
    async def empty(user, interview_id):
        return {"cv_text": "", "skills": ["Python"], "grid": {}}
    monkeypatch.setattr(api, "interview_context", empty)
    assert "illisible" in ask("Questions", {"intent": "QUESTIONS", "interview_id": IV_OMAR}, user=MEHDI)["message"]


def test_out_of_scope_and_ambiguous_messages(ask):
    """Scénarios 6 et 7 : la réponse ne cite que les actions du rôle."""
    other = ask("Capitale du Japon ?", {"intent": "OTHER"}, role="MANAGER")["message"]
    assert "hors" in other or "périmètre" in other
    assert "brouillon" in other and "planifier" not in other
    unclear = ask("Occupe-toi de Sarah", {"intent": "CLARIFY", "clarification": "Que faire pour Sarah ?"})
    assert unclear["message"].startswith("Que faire pour Sarah ?")


def test_homonymous_applications_need_an_offer(ask):
    result = ask("Planifie Sarah", {"intent": "PLAN", "candidate_names": ["Sarah"]})
    assert "Analyste de données" in result["message"] and "Chargé de communication" in result["message"]


@pytest.mark.parametrize("role", ["MANAGER", "DRH", "RECRUITER", "OPERATIONAL_EVALUATOR"])
def test_planning_is_refused_before_any_call(ask, api, role, monkeypatch):
    """Scénario 8."""
    async def forbidden(*args, **kwargs):
        raise AssertionError("aucun appel Backend attendu")
    monkeypatch.setattr(api, "_call", forbidden)
    assert "réservé à l'évaluateur interne" in ask("Planifie", PLAN, role=role)["message"]


def test_open_offer_is_used_when_none_is_named(ask):
    assert ask("Organise", {"intent": "PLAN"}, offer_id=OFFER)["proposed_action"]


def test_follow_up_sees_the_assistant_question(ask):
    ask("Reprogramme", {"intent": "RESCHEDULE"}, session_id="suite")
    ask("Omar", {"intent": "RESCHEDULE", "candidate_names": ["Omar"]}, session_id="suite")
    assert "Assistant : Quels entretiens faut-il déplacer ?" in ask.prompts[-1]


def test_failed_message_does_not_pollute_history(ask, monkeypatch):
    async def broken(messages):
        raise llm.LLMError("panne")
    send = ask("Bonjour", {"intent": "OTHER"}, session_id="panne")
    assert send
    monkeypatch.setattr(llm, "chat", broken)
    client.post("/ai/chat", json={"message": "perdu", "session_id": "panne"}, headers=auth(COORD))
    ask("Encore", {"intent": "OTHER"}, session_id="panne")
    assert "perdu" not in ask.prompts[-1]


def test_unknown_interview_is_not_reported_as_an_outage(ask):
    result = ask("Questions", {"intent": "QUESTIONS", "interview_id": COORD})
    assert result["detail"] == "Élément introuvable dans le Backend."


def test_proposal_expires_with_the_backend_token(ask, monkeypatch):
    result = ask("Organise", PLAN)
    entry = scheduling.PENDING[result["proposed_action"]["action_id"]]
    assert entry["expires_at"] <= (NOW + timedelta(minutes=75)).timestamp()
    entry["expires_at"] = 1
    expired = confirm(result, monkeypatch)
    assert expired.status_code == 404 and "expirée" in expired.json()["detail"]


def test_failed_reschedule_stays_confirmable(ask, api, monkeypatch):
    result = ask("Déplace Omar", {"intent": "RESCHEDULE", "candidate_names": ["Omar"], "date_range": "demain"})
    api.patch_fails = True
    assert confirm(result, monkeypatch).status_code == 409
    api.patch_fails = False
    assert confirm(result, monkeypatch).status_code == 200


def test_search_ignores_off_topic_passages(ask, monkeypatch):
    def hit(distance, section, text):
        return {"document_id": f"doc-{distance}", "application_id": OMAR, "section": section,
                "page": 1, "content": text, "distance": distance}

    class Client:
        parse_hits = staticmethod(rag_agent.BackendClient.parse_hits)

        def __init__(self, token):
            pass

        async def rag_search(self, **kwargs):
            return httpx.Response(200, json=[hit(0.5, "EXPERIENCE", "Python en banque"), hit(0.97, "SKILLS", "Cuisine")])

        async def application(self, application_id):
            return {"candidate": {"full_name": "Omar Belkacem"}, "documents": [{"id": "doc-0.5", "filename": "omar.pdf"}]}

        async def close(self):
            pass

    monkeypatch.setattr(rag_agent, "BackendClient", Client)
    monkeypatch.setattr(rag_agent, "embed", lambda texts, input_type: [[0.0]])
    result = ask("Qui connaît Python ?", {"intent": "SEARCH_CV"}, {"query": "Python"}, role="RECRUITER")
    assert [c["filename"] for c in result["citations"]] == ["omar.pdf"]
    assert "Omar Belkacem" in result["message"]


def test_name_matching():
    people = [{"n": "Mehdi Kaci"}, {"n": "Inès Khélifi"}]
    assert resolver.match("ines khelifi", people, lambda p: p["n"]) == [people[1]]
    assert resolver.match("mehdi", people, lambda p: p["n"]) == [people[0]]
    assert resolver.match("offre", people, lambda p: p["n"]) == []


def test_skills_do_not_match_on_generic_words():
    assert not planning.covers({"skills": ["Bases de données"]}, "Analyse de données")
    assert planning.covers({"skills": ["Architecture logicielle"]}, "Architecture et conception")


@pytest.mark.parametrize("text, expected", [
    ("BEA 2019-2021 puis 2021 - 2024", "BEA 2019-2021 puis 2021 - 2024"),
    ("du 01/09/2019 au 30/06/2021", "du 01/09/2019 au 30/06/2021"),
    ("2019-2021. 0555 12 34 56", "2019-2021. [numéro]"),
    ("+213 555 12 34 56, a.b@x.dz", "[numéro], [email]"),
    ("Tel 0555123456 Amine Haddad", "Tel [numéro] [candidat] [candidat]"),
])
def test_anonymize_masks_contacts_and_keeps_dates(text, expected):
    assert questions.anonymize(text, "Amine Haddad") == expected


def test_unknown_evaluator_wording_asks_instead_of_crashing(ask):
    """Le modèle peut prendre « un expert Kubernetes » pour un nom d'évaluateur."""
    result = ask("Planifie avec un expert Kubernetes", {**PLAN, "with_evaluator_names": ["expert Kubernetes"]})
    assert result["proposed_action"] is None
    assert "Je ne trouve pas l'évaluateur « expert Kubernetes »" in result["message"]
    assert "Mehdi Kaci" in result["message"]


def test_unexpected_error_keeps_a_readable_response(ask, api, monkeypatch):
    async def broken(*args, **kwargs):
        raise RuntimeError("imprévu")
    monkeypatch.setattr(api, "_call", broken)
    result = ask("Organise", PLAN)
    assert result["detail"] == "Erreur inattendue de l'assistant. Réessayez ou reformulez."


def test_divergence_accepts_points_written_as_plain_text(monkeypatch):
    monkeypatch.setattr(divergence_agent, "chat_json", lambda system, user: {
        "consensus_points": ["Python solide"], "divergence_points": [{"text": "Conception"}],
        "verification_points": None, "summary_text": "Avis partagés."})
    summary = divergence_agent.divergence_summary({"has_divergence": True}, "", "")
    assert summary.consensus_points[0].text == "Python solide"
    assert summary.divergence_points[0].text == "Conception"
    assert summary.verification_points == []
