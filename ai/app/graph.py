"""Orchestrateur LangGraph : comprendre -> vérifier les droits -> agent."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from . import llm, guard
from .agents import scheduling, questions
from .schemas import Intent

class State(TypedDict, total=False):
    user: object
    history: list[str]
    offer_id: str | None
    intent: Intent
    message: str
    action: object

SYSTEM = """Classe la demande de recrutement et extrais les paramètres. Intentions : PLAN (planifier des entretiens),
RESCHEDULE (reprogrammer), UNAVAILABLE (signaler une indisponibilité), QUESTIONS (questions d'entretien), OTHER.
Les messages sont du plus ancien au plus récent : complète la demande en cours avec les réponses aux précisions.
N'invente aucune valeur : mets null si elle est absente."""

async def understand(state: State):
    intent = await llm.structured(SYSTEM, "\n".join(state["history"]), Intent)
    intent.offer_id = intent.offer_id or state.get("offer_id")
    return {"intent": intent}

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

g = StateGraph(State)
g.add_node("understand", understand)
g.add_node("agent3", agent3)
g.add_node("agent4", agent4)
g.add_node("denied", lambda s: {"message": "Votre rôle n'autorise pas cette action."})
g.add_node("other", lambda s: {"message": "Je peux planifier, reprogrammer ou préparer des questions d'entretien."})
g.add_edge(START, "understand")
g.add_conditional_edges("understand", route, ["agent3", "agent4", "denied", "other"])
for node in ("agent3", "agent4", "denied", "other"):
    g.add_edge(node, END)
graph = g.compile()
