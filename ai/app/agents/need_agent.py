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

from pydantic import BaseModel, Field, validator

from ai.app.llm import chat_json, LLMError
from ai.app.schemas import AIResponse


# --- Modèles Pydantic ---


class SuggestedCriteria(BaseModel):
    """Critères de notation avec poids."""
    name: str
    weight: int

    @validator("weight")
    def weight_must_be_positive(cls, v):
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

    total_weight = sum(c["weight"] for c in crit_list)

    if total_weight == 0:
        # Répartition équitable si aucun poids n'est fourni
        n = len(crit_list)
        return [SuggestedCriteria(name=c["name"], weight=100 // n if n > 0 else 0) for c in crit_list]

    # Normalisation : chaque poids est mis à l'échelle pour que la somme fasse 100
    result = []
    for c in crit_list:
        normalized_weight = round(c["weight"] * 100 / total_weight)
        # Ajustement pour que la somme fasse exactement 100
        result.append(SuggestedCriteria(name=c["name"], weight=normalized_weight))

    # Ajustement final : la différence entre la somme actuelle et 100 est reportée sur le dernier critère
    current_sum = sum(c.weight for c in result)
    diff = 100 - current_sum
    if result:
        result[-1].weight += diff

    return result


# --- Appel LLM unique ---


def draft_request(text: str) -> DraftRequestOut:
    """Génère une structuration de besoin à partir d'un texte libre.

    N'effectue qu'un seul appel au LLM via chat_json, puis valide la sortie
    avec Pydantic. Les poids de suggested_criteria sont normalisés par code.
    """
    system = """Tu es un assistant de recrutement. À partir du texte libre du gestionnaire,
    structure une demande de recrutement en identifiant :
    - missions: les grandes missions du poste
    - must_have_skills: compétences obligatoires (requises impérativement)
    - learnable_skills: compétences acquises sur le terrain (apprentissables)
    - suggested_criteria: critères de notation avec des poids (somme = 100)

    Retourne UNIQUEMENT un objet JSON valide avec ces champs, sans aucun texte ajouté.
    Le format JSON attendu :
    {
        "missions": ["..."],
        "must_have_skills": ["..."],
        "learnable_skills": ["..."],
        "suggested_criteria": [{"name": "...", "weight": N}]
    }"""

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
    suggested_criteria = normalize_criteria_weights(suggested_criteria_raw)

    # Création du modèle Pydantic (validation automatiquedu format)
    return DraftRequestOut(
        missions=missions,
        must_have_skills=must_have_skills,
        learnable_skills=learnable_skills,
        suggested_criteria=suggested_criteria,
    )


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