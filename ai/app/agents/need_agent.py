"""Agent 1 — Besoin & Fiche de poste.

Spécifications du PRD (section 3.5) :
- En 30 h : 1 seul appel LLM avec structured output JSON (pas de multi-tours complexe).
- Entrée : texte libre court du Manager (ex. "développeur polyvalent") ou besoin validé (pour le Recruteur).
- Sortie JSON : missions[], must_have_skills[], learnable_skills[], suggested_criteria[]
  (somme poids = 100), ou brouillon structuré d'annonce (intitulé, missions, lieu, qualifications, conditions).
- Les poids de suggested_criteria sont normalisés par du code pour que la somme fasse exactement 100 (jamais par le LLM).
- UN SEUL appel llm.chat_json par requête, sortie validée par pydantic.
"""

from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field, ValidationError, field_validator

from ..llm import chat_json, LLMError
from ..prompt_registry import load_prompt


# --- Modèles Pydantic ---


class SuggestedCriteria(BaseModel):
    """Critères de notation avec poids."""
    name: str
    weight: int

    @field_validator("weight")
    @classmethod
    def weight_must_be_positive(cls, v: int) -> int:
        if v < 0:
            raise ValueError("Le poids doit être positif")
        return v


class DraftRequestOut(BaseModel):
    """Sortie de l'Agent 1 pour une demande de besoin."""
    missions: List[str] = Field(default_factory=list)
    must_have_skills: List[str] = Field(default_factory=list)
    learnable_skills: List[str] = Field(default_factory=list)
    suggested_criteria: List[SuggestedCriteria] = Field(default_factory=list)


class DraftOfferOut(BaseModel):
    """Sortie de l'Agent 1 pour une fiche d'offre."""
    title: str
    missions: List[str] = Field(default_factory=list)
    location: str = ""
    qualifications: List[str] = Field(default_factory=list)
    conditions: str = ""


# --- Normalisation des poids ---


def normalize_criteria_weights(criteria: List[Dict[str, Any]]) -> List[SuggestedCriteria]:
    """Normalise une liste de critères pour que la somme des poids fasse exactement 100.

    Le LLM peut renvoyer des poids quelconques ; on les normalise côté code.
    Si la somme est 0, on répartit équitablement.
    """
    if not criteria:
        return []

    # Conversion en dicts si nécessaire
    crit_list = []
    for c in criteria:
        if isinstance(c, dict):
            crit_list.append({"name": c.get("name", "Compétence"), "weight": c.get("weight", 0)})
        elif isinstance(c, SuggestedCriteria):
            crit_list.append({"name": c.name, "weight": c.weight})
        else:
            crit_list.append({"name": str(c), "weight": 0})

    if any(not isinstance(c["weight"], int) or c["weight"] < 0 for c in crit_list):
        raise ValueError("Les poids doivent être des entiers non négatifs")
    total_weight = sum(c["weight"] for c in crit_list)

    if total_weight == 0:
        # Répartir le reste pour garantir une somme de 100.
        n = len(crit_list)
        base, remainder = divmod(100, n)
        return [
            SuggestedCriteria(name=c["name"], weight=base + (i < remainder))
            for i, c in enumerate(crit_list)
        ]

    scaled = [c["weight"] * 100 / total_weight for c in crit_list]
    weights = [int(value) for value in scaled]
    remainder = 100 - sum(weights)
    order = sorted(
        range(len(crit_list)),
        key=lambda index: (scaled[index] - weights[index], -index),
        reverse=True,
    )
    for index in order[:remainder]:
        weights[index] += 1
    return [
        SuggestedCriteria(name=c["name"], weight=weights[index])
        for index, c in enumerate(crit_list)
    ]


# --- Appel LLM unique ---


def draft_request(text: str) -> DraftRequestOut:
    """Génère une structuration de besoin à partir d'un texte libre.

    N'effectue qu'un seul appel au LLM via chat_json, puis valide la sortie
    avec Pydantic. Les poids de suggested_criteria sont normalisés par code.
    """
    system = load_prompt("need_request")

    user = f"Texte du gestionnaire : {text}\n\nStructure JSON :"

    try:
        result = chat_json(system, user)
    except LLMError as e:
        raise LLMError(f"Impossible d'obtenir une structuration du besoin : {e}")

    if not isinstance(result, dict):
        raise LLMError("La réponse du LLM n'est pas un dictionnaire valide")

    # Extraction sécurisée des champs
    missions = result.get("missions", []) or []
    must_have_skills = result.get("must_have_skills", []) or []
    learnable_skills = result.get("learnable_skills", []) or []
    suggested_criteria_raw = result.get("suggested_criteria", []) or []

    # Normalisation des poids (code, pas LLM)
    try:
        suggested_criteria = normalize_criteria_weights(suggested_criteria_raw)
        return DraftRequestOut(
            missions=missions,
            must_have_skills=must_have_skills,
            learnable_skills=learnable_skills,
            suggested_criteria=suggested_criteria,
        )
    except (ValidationError, TypeError, ValueError) as exc:
        raise LLMError(f"La structuration du besoin est invalide : {exc}") from exc


def draft_offer(validated_need: DraftRequestOut, title: str = "", location: str = "",
                missions: List[str] | None = None, qualifications: List[str] | None = None,
                conditions: str = "") -> DraftOfferOut:
    """Génère une fiche d'offre à partir d'un besoin validé.

    Combine le besoin structuré avec les informations supplémentaires (titre, lieu, etc.).
    """
    all_missions = missions or validated_need.missions

    return DraftOfferOut(
        title=title or f"Poste {len(validated_need.missions)} missions",
        missions=all_missions,
        location=location,
        qualifications=validated_need.must_have_skills,  # On peut utiliser must_have_skills comme qualifications
        conditions=conditions,
    )


def draft_offer_from_text(text: str) -> DraftOfferOut:
    """Create a validated offer draft from the supplied recruitment need in one LLM call."""
    result = chat_json(
        load_prompt("need_offer"),
        f"Besoin validé fourni :\n<need>\n{text}\n</need>\n\nBrouillon JSON :",
    )
    if not isinstance(result, dict):
        raise LLMError("La réponse du LLM n'est pas un objet JSON valide")
    try:
        return DraftOfferOut.model_validate(result)
    except ValidationError as exc:
        raise LLMError(f"Le brouillon de fiche d'offre est invalide : {exc}") from exc