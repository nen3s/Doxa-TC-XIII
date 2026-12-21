"""Tests pour need_agent.py — LLM simulé, pas d'appels réels."""
import sys
import os
from unittest.mock import patch

# Chemin racine IA pour les imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "ai"))

import pytest

from ai.app.agents.need_agent import (
    draft_request,
    draft_offer,
    draft_offer_from_text,
    normalize_criteria_weights,
    DraftRequestOut,
    DraftOfferOut,
    SuggestedCriteria,
)
from ai.app.exceptions import LLMError


def test_normalize_weights_sum_100():
    """La normalisation doit toujours donner une somme de 100."""
    # Cas : poids inégaux entrants
    result = normalize_criteria_weights([
        {"name": "Python", "weight": 50},
        {"name": "SQL", "weight": 30},
    ])
    total = sum(c.weight for c in result)
    assert total == 100, f"Expected 100, got {total}"

    # Cas : poids égaux
    result2 = normalize_criteria_weights([
        {"name": "A", "weight": 1},
        {"name": "B", "weight": 1},
    ])
    total2 = sum(c.weight for c in result2)
    assert total2 == 100, f"Expected 100, got {total2}"

    # Cas : liste vide
    result3 = normalize_criteria_weights([])
    assert result3 == []

    # Cas : poids zéro → répartition équitable
    result4 = normalize_criteria_weights([
        {"name": "A", "weight": 0},
        {"name": "B", "weight": 0},
    ])
    total4 = sum(c.weight for c in result4)
    # Doit se répartir équitablement
    assert total4 == 100
    result5 = normalize_criteria_weights([
        {"name": "A", "weight": 0},
        {"name": "B", "weight": 0},
        {"name": "C", "weight": 0},
    ])
    assert [c.weight for c in result5] == [34, 33, 33]


def test_draft_request_with_valid_json():
    """Test d'un appel LLM simulé avec JSON valide."""
    # Mock du LLM qui renvoie un JSON valide
    with patch("ai.app.agents.need_agent.chat_json") as mock_chat:
        mock_chat.return_value = {
            "missions": ["Développer des applications web"],
            "must_have_skills": ["Python", "SQL"],
            "learnable_skills": ["TypeScript"],
            "suggested_criteria": [
                {"name": "Python", "weight": 40},
                {"name": "SQL", "weight": 30},
            ]
        }

        result = draft_request("Besoin d'un développeur web")

        assert isinstance(result, DraftRequestOut)
        assert "Développer des applications web" in result.missions
        assert "Python" in result.must_have_skills
        assert "TypeScript" in result.learnable_skills
        # Vérifier que les poids ont été normalisés (40+30=70, donc ajustés)
        # ou que la somme est de 100
        total = sum(c.weight for c in result.suggested_criteria)
        assert total == 100, f"Expected total 100, got {total}"


def test_draft_request_normalizes_incorrect_weights():
    """Les poids incorrects du LLM doivent être normalisés par le code."""
    with patch("ai.app.agents.need_agent.chat_json") as mock_chat:
        # Le LLM renvoie des poids qui ne font pas 100
        mock_chat.return_value = {
            "missions": ["Développer"],
            "must_have_skills": ["Python"],
            "learnable_skills": [],
            "suggested_criteria": [
                {"name": "Python", "weight": 60},
                {"name": "SQL", "weight": 20},
                {"name": "Docker", "weight": 10},
            ]
        }

        result = draft_request("Besoin d'un dev")

        assert isinstance(result, DraftRequestOut)
        total = sum(c.weight for c in result.suggested_criteria)
        assert total == 100, f"Expected total 100 after normalization, got {total}"


def test_draft_request_invalid_json_raises():
    """JSON invalide doit lever une erreur propre."""
    with patch("ai.app.agents.need_agent.chat_json") as mock_chat:
        mock_chat.return_value = "Ce n'est pas du JSON valide"

        with pytest.raises(LLMError):
            draft_request("texte")


def test_draft_offer_from_need():
    """Génération d'une fiche à partir d'un besoin validé."""
    need = DraftRequestOut(
        missions=["Développer des applications web"],
        must_have_skills=["Python", "SQL"],
        learnable_skills=["TypeScript"],
        suggested_criteria=[
            SuggestedCriteria(name="Python", weight=50),
            SuggestedCriteria(name="SQL", weight=50),
        ],
    )

    offer = draft_offer(need, title="Développeur Python", location="Paris")

    assert offer.title == "Développeur Python"
    assert offer.location == "Paris"
    assert "Développer des applications web" in offer.missions
    assert "Python" in offer.qualifications


def test_draft_offer_defaults():
    """Fiche avec valeurs par défaut."""
    need = DraftRequestOut(
        missions=["Mission test"],
        must_have_skills=["Compétence A"],
        learnable_skills=["Compétence B"],
        suggested_criteria=[
            SuggestedCriteria(name="A", weight=60),
            SuggestedCriteria(name="B", weight=40),
        ],
    )

    offer = draft_offer(need)

    assert offer.title == "Poste 1 missions"  # Titre par défaut
    assert offer.missions == ["Mission test"]
    assert "Compétence A" in offer.qualifications


def test_draft_offer_from_text_returns_complete_structured_draft():
    with patch("ai.app.agents.need_agent.chat_json") as mock_chat:
        mock_chat.return_value = {
            "title": "Analyste de données",
            "missions": ["Construire des tableaux de bord"],
            "location": "Lyon",
            "qualifications": ["SQL"],
            "conditions": "CDI",
        }

        result = draft_offer_from_text("Besoin validé : analyste de données à Lyon")

    assert isinstance(result, DraftOfferOut)
    assert result.title == "Analyste de données"
    assert result.location == "Lyon"
    assert result.conditions == "CDI"
    mock_chat.assert_called_once()


def test_draft_offer_from_text_rejects_malformed_result():
    with patch("ai.app.agents.need_agent.chat_json") as mock_chat:
        mock_chat.return_value = {"missions": []}

        with pytest.raises(LLMError, match="brouillon de fiche d'offre est invalide"):
            draft_offer_from_text("Besoin validé")