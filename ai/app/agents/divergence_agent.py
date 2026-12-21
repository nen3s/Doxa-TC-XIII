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

from typing import Any, Dict, List

from pydantic import BaseModel, Field

from ai.app.llm import chat_json, LLMError
from ai.app.schemas import AIResponse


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
        parts.append(f"AVECT DÉSACCORD : {ranking_data['has_divergence']}")
    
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
    
    system = """Tu es un assistant de recrutement effectuant une synthèse des divergences 
    entre les avis d'évaluateurs et du manager. À partir des scores officiels et des 
    commentaires libres, identifie :
    
    - consensus_points : points sur lesquels tous (ou la plupart) sont d'accord
    - divergence_points : points de désaccord significatifs entre évaluateurs/manager  
    - verification_points : faits ou questions qui doivent être vérifiés avant une décision
    
    IMPORTANT :
    - Ne JAMAIS modifier les scores officiels reçus.
    - Si has_divergence est faux, indiquer qu'il n'y a pas de divergences significatives.
    - Le texte de réponse doit être construit uniquement à partir des informations fournies.
    - Le texte FINAL doit toujours terminer par exactement :
      "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains."
    
    Retourne UNIQUEMENT un JSON structuré avec les champs consensus_points, divergence_points, 
    verification_points et summary_text. Pas de texte explicatif ajouté."""
    
    user = f"Données d'analyse :\n{formatted_input}\n\nSynthèse :"
    
    try:
        result = chat_json(system, user)
    except LLMError as e:
        raise LLMError(f"Impossible d'obtenir la synthèse des divergences : {e}")
    
    if not isinstance(result, dict):
        raise LLMError("La réponse du LLM n'est pas un dictionnaire valide")
    
    # Extraction des champs
    consensus_raw = result.get("consensus_points", [])
    divergence_raw = result.get("divergence_points", [])
    verification_raw = result.get("verification_points", [])
    summary_text = result.get("summary_text", "")
    
    # Construction des objets Pydantic
    consensus_points = []
    for item in (consensus_raw or []):
        if isinstance(item, dict):
            consensus_points.append(ConsensusPoint(
                text=item.get("text", ""),
                authors=item.get("authors", [])
            ))
        elif isinstance(item, str):
            consensus_points.append(ConsensusPoint(text=item))
    
    divergence_points = []
    for item in (divergence_raw or []):
        if isinstance(item, dict):
            divergence_points.append(DivergencePoint(
                text=item.get("text", ""),
                parties=item.get("parties", [])
            ))
        elif isinstance(item, str):
            divergence_points.append(DivergencePoint(text=item))
    
    verification_points = []
    for item in (verification_raw or []):
        if isinstance(item, dict):
            verification_points.append(VerificationPoint(
                text=item.get("text", ""),
                action_needed=item.get("action_needed", "")
            ))
        elif isinstance(item, str):
            verification_points.append(VerificationPoint(text=item))
    
    # Si pas de summary_text fourni ou si la phrase de fin n'est pas présente, on la construit
    required_ending = "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains."
    if not summary_text or required_ending not in summary_text:
        summary_text = required_ending
    
    return DivergenceSummary(
        consensus_points=consensus_points,
        divergence_points=divergence_points,
        verification_points=verification_points,
        summary_text=summary_text,
    )