"""Orchestrateur LangGraph : comprendre -> vérifier les droits -> résoudre les noms -> agent."""
import asyncio
from datetime import datetime
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from . import llm, guard
from .agents import grill_me, scheduling, questions
from .agents.divergence_agent import summarize_application
from .agents.need_agent import draft_offer_from_text, draft_request
from .agents.planning import DAYS, LOCAL_TZ
from .agents.rag_agent import answer_rag
from .backend import backend
from .prompt_registry import load_prompt
from .resolver import Clarification, candidate_name, offer_title, resolve
from .schemas import Intent

class State(TypedDict, total=False):
    user: object
    history: list[str]
    offer_id: str | None
    skill: str | None
    intent: Intent
    message: str
    action: object
    citations: list
    divergence_summary: dict

async def understand(state: State):
    now = datetime.now(LOCAL_TZ)
    prompt_input = (
        f"Date et heure actuelles : {DAYS[now.weekday()]} {now.isoformat(timespec='minutes')}\n"
        + "\n".join(state["history"])
    )
    return {"intent": await llm.structured(load_prompt("orchestrator"), prompt_input, Intent)}

def entry(state: State) -> str:
    return "grill_me" if state.get("skill") == "grill_me" else "understand"

def check_rights(state: State) -> str:
    kind = state["intent"].intent
    if kind in ("OTHER", "CLARIFY"):
        return kind.lower()
    return "resolve" if guard.allowed(kind, state["user"].role) else "denied"

async def resolve_names(state: State):
    try:
        return {"intent": await resolve(backend, state["user"], state["intent"], state.get("offer_id"))}
    except Clarification as question:
        return {"message": str(question)}

AGENTS = {
    "PLAN": "planning", "RESCHEDULE": "planning", "UNAVAILABLE": "planning",
    "QUESTIONS": "questions", "SEARCH_CV": "search_cv", "DRAFT": "draft", "DIVERGENCE": "divergence",
}

def route(state: State) -> str:
    return END if state.get("message") else AGENTS[state["intent"].intent]

async def planning_agent(state: State):
    try:
        message, action = await scheduling.propose(state["user"], state["intent"])
    except Clarification as question:
        return {"message": str(question)}
    return {"message": message, "action": action}

async def questions_agent(state: State):
    try:
        items = await questions.generate(state["user"], state["intent"].interview_id)
    except ValueError as exc:
        return {"message": f"Questions impossibles à préparer : {exc}."}
    lines = [f"{i}. [{q['competence']}] {q['question']}\n   À observer : {q['a_observer']}"
             for i, q in enumerate(items, 1)]
    return {"message": "\n".join(lines)}

async def search_agent(state: State):
    intent = state["intent"]
    result = await answer_rag(
        intent.search_query or state["history"][-1].removeprefix("Utilisateur : "),
        offer_id=intent.offer_id,
        token=state["user"].token,
        application_ids=intent.application_ids,
    )
    return {"message": result.message, "citations": result.citations}

def _section(title: str, values: list[str]) -> str:
    return f"{title} :\n" + "\n".join(f"- {v}" for v in values) if values else ""

async def draft_agent(state: State):
    intent, user = state["intent"], state["user"]
    if user.role == "MANAGER":
        if not intent.need_text:
            return {"message": "Décrivez le poste en une ou deux phrases : missions, contexte et compétences attendues."}
        need = await asyncio.to_thread(draft_request, intent.need_text)
        parts = [
            _section("Missions", need.missions),
            _section("Compétences indispensables", need.must_have_skills),
            _section("Compétences à acquérir après l'embauche", need.learnable_skills),
            _section("Critères d'évaluation suggérés", [f"{c.name} : {c.weight} %" for c in need.suggested_criteria]),
        ]
        closing = "Brouillon à vérifier. Rien n'est enregistré : reportez-le dans « Exprimer un besoin »."
    else:
        text = intent.need_text or ""
        if intent.offer_id:
            offer = await backend.get(user, f"/offers/{intent.offer_id}")
            version = offer.get("current_version") or {}
            text = "\n".join([
                f"Intitulé : {offer_title(offer)}", f"Missions : {version.get('description', '')}",
                f"Lieux : {', '.join(version.get('locations') or [])}",
                f"Qualifications : {version.get('qualifications', '')}",
                f"Conditions : {version.get('conditions', '')}", text,
            ])
        if not text.strip():
            return {"message": "Pour quelle offre faut-il rédiger un brouillon ? Indiquez son intitulé."}
        offer = await asyncio.to_thread(draft_offer_from_text, text)
        parts = [
            offer.title, _section("Missions", offer.missions), _section("Qualifications", offer.qualifications),
            f"Lieu : {offer.location or 'à préciser'}", f"Conditions : {offer.conditions or 'à préciser'}",
        ]
        closing = "Brouillon à vérifier. Rien n'est enregistré : reportez-le dans « Fiche & Stratégie »."
    return {"message": "\n\n".join([p for p in parts if p] + [closing])}

async def divergence_agent(state: State):
    intent, user = state["intent"], state["user"]
    application_ids = intent.application_ids
    if not application_ids:
        if not intent.offer_id:
            return {"message": "Sur quel candidat, ou sur quelle offre, porte la comparaison ?"}
        ranking = await backend.get(user, f"/offers/{intent.offer_id}/ranking")
        divergent = [c for c in ranking["candidates"] if c["has_divergence"]]
        if not divergent:
            return {"message": "Le Backend ne signale aucune divergence sur cette offre."}
        if len(divergent) > 1:
            names = ", ".join(c["candidate_name"] for c in divergent)
            return {"message": f"Avis divergents pour {names}. Lequel faut-il analyser ?"}
        application_ids = [divergent[0]["application_id"]]
    summary = await summarize_application(backend, user, application_ids[0])
    if summary is None:
        return {"message": "Aucune évaluation n'a encore été soumise pour ce candidat."}
    name = candidate_name(await backend.get(user, f"/applications/{application_ids[0]}"))
    parts = [
        f"Avis sur {name}",
        _section("Accords", [p.text for p in summary.consensus_points]),
        _section("Désaccords", [p.text for p in summary.divergence_points]),
        _section("À vérifier avant de décider", [p.text for p in summary.verification_points]),
        summary.summary_text,
    ]
    return {"message": "\n\n".join(p for p in parts if p), "divergence_summary": summary.model_dump()}

async def grill_me_agent(state: State):
    return {"message": await grill_me.respond(state["history"])}

def denied(state: State):
    return {"message": guard.denied_message(state["intent"].intent, state["user"].role)}

def clarify(state: State):
    question = state["intent"].clarification or "Pouvez-vous préciser votre demande ?"
    return {"message": f"{question} Je peux {guard.capabilities(state['user'].role)}."}

def other(state: State):
    return {"message": "Cette demande sort de mon périmètre. "
                       f"Avec votre rôle, je peux {guard.capabilities(state['user'].role)}."}

g = StateGraph(State)
for name, node in {
    "understand": understand, "resolve": resolve_names, "planning": planning_agent,
    "questions": questions_agent, "search_cv": search_agent, "draft": draft_agent,
    "divergence": divergence_agent, "grill_me": grill_me_agent,
    "denied": denied, "clarify": clarify, "other": other,
}.items():
    g.add_node(name, node)
g.add_conditional_edges(START, entry, ["understand", "grill_me"])
g.add_conditional_edges("understand", check_rights, ["resolve", "denied", "clarify", "other"])
g.add_conditional_edges("resolve", route, [*dict.fromkeys(AGENTS.values()), END])
for name in (*dict.fromkeys(AGENTS.values()), "denied", "clarify", "other", "grill_me"):
    g.add_edge(name, END)
graph = g.compile()
