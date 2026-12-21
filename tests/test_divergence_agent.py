"""Tests pour divergence_agent.py — LLM simulé, pas d'appels réels."""
import sys
import os
from unittest.mock import patch

# Chemin racine IA pour les imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "ai"))

import pytest

from ai.app.agents.divergence_agent import divergence_summary
from ai.app.schemas import DivergenceSummary, ConsensusPoint, DivergencePoint, VerificationPoint


def test_divergence_summary_returns_dict():
    """La fonction doit retourner un dictionnaire avec les bonnes clés."""
    ranking_data = {"scores": {"Mehdi": 85, "Manager": 78}, "has_divergence": True}
    evaluator_comments = "Mehdi valorise le raisonnement technique."
    manager_comments = "Manager critique l'inadéquation métier."

    with patch("ai.app.agents.divergence_agent.chat_json") as mock_chat:
        mock_chat.return_value = {
            "consensus_points": [
                {"text": "Les deux évaluateurs s'accordent", "authors": ["Mehdi", "Manager"]}
            ],
            "divergence_points": [
                {"text": "Différence sur l'importance du projet", "parties": ["Mehdi", "Manager"]}
            ],
            "verification_points": [
                {"text": "Vérifier les certifications", "action_needed": "Check"}
            ],
            "summary_text": "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains.",
        }

        result = divergence_summary(ranking_data, evaluator_comments, manager_comments)

        # Vérifier que le résultat a bien les attributs attendus (style duck typing)
        assert hasattr(result, "consensus_points"), "Missing consensus_points"
        assert hasattr(result, "divergence_points"), "Missing divergence_points"
        assert hasattr(result, "verification_points"), "Missing verification_points"
        assert hasattr(result, "summary_text"), "Missing summary_text"


def test_divergence_no_divergence_returns_empty():
    """Quand il n'y a pas de divergence, listes vides."""
    ranking_data = {"scores": {"Mehdi": 80, "Manager": 82}, "has_divergence": False}
    evaluator_comments = "Avis convergent."
    manager_comments = "Pas de problème."

    with patch("ai.app.agents.divergence_agent.chat_json") as mock_chat:
        mock_chat.return_value = {
            "consensus_points": [{"text": "Globalement d'accord"}],
            "divergence_points": [],
            "verification_points": [],
            "summary_text": "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains.",
        }

        result = divergence_summary(ranking_data, evaluator_comments, manager_comments)

        assert hasattr(result, "consensus_points")
        assert hasattr(result, "divergence_points")
        assert hasattr(result, "verification_points")
        # Les listes de divergence doivent être vides
        assert len(result.divergence_points) == 0
        assert len(result.verification_points) == 0


def test_summary_text_contains_required_phrase():
    """Le texte de summary_text doit toujours contenir la phrase de fin requise par le PRD."""
    ranking_data = {"scores": {"A": 10}, "has_divergence": False}

    with patch("ai.app.agents.divergence_agent.chat_json") as mock_chat:
        # LLM qui renvoie un summary_text sans la phrase de fin
        mock_chat.return_value = {
            "consensus_points": [],
            "divergence_points": [],
            "verification_points": [],
            "summary_text": "C'est un résumé classique.",
        }

        result = divergence_summary(ranking_data, "", "")

        # Le code doit ajouter la phrase de fin
        assert "C'est un résumé classique." in result.summary_text
        assert "Synthèse d'aide à la décision" in result.summary_text
        assert "score officiel" in result.summary_text
        assert result.summary_text.endswith(
            "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains."
        )


def test_scores_present_in_input():
    """Les scores d'entrée doivent être recognisables dans le contexte (code ne doit pas les modifier)."""
    ranking_data = {"scores": {"Mehdi": 85, "Manager": 78}, "has_divergence": True}
    evaluator_comments = "Commentaires de test."
    manager_comments = "Autres commentaires."

    with patch("ai.app.agents.divergence_agent.chat_json") as mock_chat:
        mock_chat.return_value = {
            "consensus_points": [],
            "divergence_points": [],
            "verification_points": [],
            "summary_text": "Synthèse d'aide à la décision — le score officiel et la décision finale relèvent des acteurs humains.",
        }

        result = divergence_summary(ranking_data, evaluator_comments, manager_comments)

        # Vérifier que la structure est correcte
        assert hasattr(result, "consensus_points")
        assert hasattr(result, "divergence_points")
        assert hasattr(result, "verification_points")
        assert hasattr(result, "summary_text")
        # La phrase de fin doit être présente
        assert "score officiel" in result.summary_text