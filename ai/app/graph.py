"""Orchestrateur LangGraph : comprendre -> vérifier les droits -> agent."""
from datetime import UTC, datetime
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from . import llm, guard
from .agents import grill_me, scheduling, questions
from .prompt_registry import load_prompt
from .schemas import Intent

class State(TypedDict, total=False):
    user: object
    history: list[str]
    offer_id: str | None
    skill: str | None
    intent: Intent
    message: str
    action: object

async def understand(state: State):
    today = datetime.now(UTC).strftime("%A %d %B %Y %H:%M UTC")
    prompt_input = f"Date et heure actuelles : {today}\n" + "\n".join(state["history"])
    intent = await llm.structured(
        load_prompt("orchestrator"),
        prompt_input,
        Intent,
    )
    intent.offer_id = intent.offer_id or state.get("offer_id")
    return {"intent": intent}

def entry(state: State) -> str:
    return "grill_me" if state.get("skill") == "grill_me" else "understand"

def route(state: State) -> str:
    kind = state["intent"].intent
    if kind == "OTHER":
        return "other"
    if not guard.allowed(kind, state["user"].role):
        return "denied"
    return "agent4" if kind == "QUESTIONS" else "agent3"

async def agent3(state: State):
    message, action = await scheduling.propose(state["user"], state["intent"])
    return {"message": message, "action": action}

async def agent4(state: State):
    interview_id = state["intent"].interview_id
    if not interview_id:
        return {"message": "Pour quel entretien (identifiant) voulez-vous des questions ?"}
    items = await questions.generate(state["user"], interview_id)
    lines = [f"{i}. [{q['competence']}] {q['question']}\n   À observer : {q['a_observer']}"
             for i, q in enumerate(items, 1)]
    return {"message": "\n".join(lines)}

async def grill_me_agent(state: State):
    return {"message": await grill_me.respond(state["history"])}

g = StateGraph(State)
g.add_node("understand", understand)
g.add_node("agent3", agent3)
g.add_node("agent4", agent4)
g.add_node("grill_me", grill_me_agent)
g.add_node("denied", lambda s: {"message": "Votre rôle n'autorise pas cette action."})
g.add_node("other", lambda s: {"message": "Je peux planifier, reprogrammer ou préparer des questions d'entretien."})
g.add_conditional_edges(START, entry, ["understand", "grill_me"])
g.add_conditional_edges("understand", route, ["agent3", "agent4", "denied", "other"])
for node in ("agent3", "agent4", "denied", "other", "grill_me"):
    g.add_edge(node, END)
graph = g.compile()
