"""Agent 4 — Synthèse des divergences.

Spécifications du PRD (section 3.4, F20) :
- Entrée : résultat déterministe /ranking du Backend (scores officiels + has_divergence)
  + commentaires libres des évaluateurs & du Manager.
- Sortie pydantic : consensus_points[], divergence_points[], verification_points[].
- Le texte final se termine toujours par :
  "Synthèse d'aide à la décision — le score officiel et la décision finale
  relèvent des acteurs humains."
- Le code ne modifie JAMAIS un score reçu.
- Si has_divergence est faux, dis-le sans inventer de désaccord.
- Un seul appel llm.chat_json par requête, sortie validée par pydantic.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List

from pydantic import BaseModel, Field, ValidationError, field_validator

from ..llm import chat_json, LLMError
from ..prompt_registry import load_prompt


# --- Modèles Pydantic ---


class ConsensusPoint(BaseModel):
    """Points de consensus identifiés par les évaluateurs."""
    text: str
    authors: List[str] = Field(default_factory=list)  # Qui est d'accord


class DivergencePoint(BaseModel):
    """Points de divergence entre les évaluateurs."""
    text: str
    parties: List[str] = Field(default_factory=list)  # Ex. ["Mehdi", "Manager"]


class VerificationPoint(BaseModel):
    """Points qui doivent être vérifiés avant décision."""
    text: str
    action_needed: str = ""  # Ex. "Vérifier les certifications"


class DivergenceSummary(BaseModel):
    """Sortie JSON de l'Agent 4 — synthèse des divergences."""
    consensus_points: List[ConsensusPoint] = Field(default_factory=list)
    divergence_points: List[DivergencePoint] = Field(default_factory=list)
    verification_points: List[VerificationPoint] = Field(default_factory=list)
    summary_text: str = ""  # Texte complet incluant le rappel final

    @field_validator("consensus_points", "divergence_points", "verification_points", mode="before")
    @classmethod
    def accept_plain_text(cls, points: Any) -> Any:
        """Le modèle écrit parfois une simple liste de phrases, ou null."""
        if isinstance(points, list):
            return [{"text": p} if isinstance(p, str) else p for p in points]
        return [] if points is None else points


# --- Appel LLM unique ---


def _format_ranking_input(ranking_data: Dict[str, Any], evaluator_comments: str,
                          manager_comments: str) -> str:
    """Formate les entrées LLM sous un texte structuré."""
    parts = []

    # Scores officiels
    if "scores" in ranking_data:
        parts.append(f"SCORES OFFICIELS : {ranking_data['scores']}")

    # has_divergence
    if "has_divergence" in ranking_data:
        parts.append(f"DÉSACCORD OFFICIEL : {ranking_data['has_divergence']}")

    if ranking_data.get("divergence_reasons"):
        parts.append(f"ÉCARTS CALCULÉS PAR LE BACKEND : {ranking_data['divergence_reasons']}")

    # Commentaires libres
    if evaluator_comments:
        parts.append(f"COMMENTAIRES ÉVALUATEURS : {evaluator_comments}")
    if manager_comments:
        parts.append(f"COMMENTAIRES MANAGER : {manager_comments}")

    return "\n".join(parts)


def divergence_summary(ranking_data: Dict[str, Any], evaluator_comments: str,
                       manager_comments: str) -> DivergenceSummary:
    """Génère une synthèse des divergences à partir des données ranking et des commentaires.

    Un seul appel au LLM via chat_json, sortie validée par Pydantic.
    Le code ne modifie jamais les scores reçus.
    """
    # Formatage des entrées
    formatted_input = _format_ranking_input(
        ranking_data, evaluator_comments, manager_comments
    )

    system = load_prompt("divergence_summary")

    user = f"Données d'analyse :\n{formatted_input}\n\nSynthèse :"

    try:
        result = chat_json(system, user)
    except LLMError as e:
        raise LLMError(f"Impossible d'obtenir la synthèse des divergences : {e}")

    if not isinstance(result, dict):
        raise LLMError("La réponse du LLM n'est pas un dictionnaire valide")

    required_ending = "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains."
    try:
        summary = DivergenceSummary.model_validate(result)
    except ValidationError as exc:
        raise LLMError(f"La réponse du LLM n'a pas le format de synthèse attendu : {exc}") from exc

    if ranking_data.get("has_divergence") is False:
        summary.divergence_points = []
        if "pas de divergence" not in summary.summary_text.casefold():
            summary.summary_text = (
                "Aucune divergence significative n'est signalée dans les données.\n\n"
                + summary.summary_text
            )
    if not summary.summary_text.rstrip().endswith(required_ending):
        summary.summary_text = (
            f"{summary.summary_text.rstrip()}\n\n{required_ending}"
            if summary.summary_text.strip()
            else required_ending
        )
    return summary


async def summarize_application(api, user, application_id: str) -> DivergenceSummary | None:
    """Synthèse à partir du classement et des avis du Backend ; None sans évaluation soumise."""
    application = await api.get(user, f"/applications/{application_id}")
    ranking = await api.get(user, f"/offers/{application['offer_id']}/ranking")
    row = next((c for c in ranking["candidates"] if c["application_id"] == application_id), None)
    if row is None:
        return None
    data = {
        "scores": {e["evaluator_name"]: e["score"] for e in row["evaluations"]},
        "has_divergence": row["has_divergence"],
        "divergence_reasons": row["divergence_reasons"],
    }
    comments = "\n".join(
        f"{e['evaluator_name']} ({e['recommendation']}) : {e['overall_comment']}" for e in row["evaluations"]
    )
    opinion = application.get("manager_opinion") or ""
    if application.get("manager_stance"):
        opinion = f"{application['manager_stance']} : {opinion}"
    return await asyncio.to_thread(divergence_summary, data, comments, opinion)
