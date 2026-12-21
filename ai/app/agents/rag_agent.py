"""Agent 2 — RAG & Présélection.

Fonction principale : answer_rag(question, offer_id, token, session_id) -> AIResponse.

Responsabilités :
- Normaliser la requête via le LLM (reformulation en termes de recherche).
- Recherche vectorielle via BackendClient.rag_search.
- Construction de citations via evidence.build_citations.
- Message de réponse en français, avec distinction preuves fortes (EXPERIENCE)
  et preuves faibles (warning).
- Gestion d'erreurs : 403 -> "Accès refusé", timeout/5xx -> message de repli.
- Aucun accès direct à la BDD ; tout passe par le Backend.
"""

from __future__ import annotations

import asyncio
from typing import Optional

from ai.app.agents.evidence import build_citations, assess
from ai.app.backend_client import BackendClient, BackendForbidden, BackendUnavailable
from ai.app.llm import chat_json, embed, LLMError, EmbeddingDimensionError
from ai.app.schemas import AIResponse


# --- Constantes ---

# Terme par défaut utilisé pour les extraits quand on cherche un mot-clé
DEFAULT_TERM = "recherche"


def _normalize_query(question: str, llm) -> str:
    """Reformule la question en termes de recherche pour l'embedding.

    Garde les technologies et le secteur, mais oriente vers une recherche
    vectorielle plutôt qu'une recherche par mots-clés simples.
    Si le LLM échoue, on retourne la question brute.
    """
    system = """Tu es un assistant de recherche sémantique. Reformule la question de l'utilisateur
    en une requête de recherche adaptée aux embeddings vectoriels. Garde les technologies,
    le secteur d'activité et les concepts clés. Retire les mots de remplissage.
    Retourne UNIQUEMENT la requête reformulée, sans aucune explication, sans guillemets."""
    user = f"Question originale : {question}\n\nRequête de recherche optimisée :"

    try:
        result = chat_json(system, user)
        # Le LLM peut répondre sous différents formats ; extraire le texte
        if isinstance(result, dict):
            # Essayer de récupérer la valeur du premier champ de valeur
            for v in result.values():
                if isinstance(v, str) and v.strip():
                    return v.strip()
            # Sinon retourner la valeur par défaut
            return question
        elif isinstance(result, str):
            return result.strip()
        return question
    except (LLMError, Exception):
        # En cas d'échec LLM, on utilise la question brute
        return question


async def answer_rag(
    question: str,
    offer_id: str | None = None,
    token: str | None = None,
    session_id: str = "default",
) -> AIResponse:
    """Réponse RAG (Recherche Adressée par Garbage) pour un candidat/offre.

    Étapes :
    1. Normaliser la requête avec le LLM.
    2. Embedding de la requête (input_type="query").
    3. Appel BackendClient.rag_search.
    4. Gestion des cas vides/erreurs.
    5. Construction des citations et message de réponse.
    """
    from ai.app.config import settings

    # ---- Étape 1 : Normalisation ----
    normalized = _normalize_query(question, None)

    # ---- Étape 2 : Embedding de la requête ----
    try:
        # La fonction embed() de llm.py gère les retries et la vérification de dimension
        # Avec input_type="query" pour une requête de recherche
        query_embedding = embed([normalized], input_type="query")[0]
    except LLMError:
        # Si le LLM est indisponible, on utilise la question brute telle quelle
        # et on essaie quand même la recherche (peut échouer plus tard)
        query_embedding = [0.0] * settings.embedding_dim

    # ---- Étape 3 : Recherche RAG via Backend ----
    client = BackendClient(token=token) if token else BackendClient(token="")

    try:
        rag_response = await client.rag_search(
            query_embedding=query_embedding,
            offer_id=offer_id,
            top_k=settings.embedding_dim,  # ou une valeur par défaut comme 8
        )
    except BackendForbidden:
        # 401/403 propagée depuis le Backend
        return AIResponse(
            session_id=session_id,
            message="Accès refusé pour ce périmètre.",
            citations=[],
            proposed_action=None,
        )
    except BackendUnavailable:
        # Timeout ou 5xx du Backend -> message de repli
        return AIResponse(
            session_id=session_id,
            message="Service temporairement indisponible. Veuillez réessayer plus tard.",
            citations=[],
            proposed_action=None,
        )
    except Exception:
        # Toute autre exception brute ne doit pas remonter vers le front
        return AIResponse(
            session_id=session_id,
            message="Erreur interne lors de la recherche.",
            citations=[],
            proposed_action=None,
        )

    # Parser les hits depuis la réponse du Backend (utilisation directe de .json())
    hits = BackendClient.parse_hits(rag_response.json())

    # Vérifier s'il y a des résultats
    if not hits:
        return AIResponse(
            session_id=session_id,
            message="Aucune preuve trouvée dans les dossiers autorisés",
            citations=[],
            proposed_action=None,
        )

    # ---- Étape 4 : Construction des citations ----
    # On cherche un terme clé dans la question pour les extraits
    term = question.split()[0] if question.split() else DEFAULT_TERM
    citations = build_citations(hits, term=term)

    # ---- Étape 5 : Construction du message français ----
    # Distinguir les preuves fortes (section EXPERIENCE) des faibles (warning)
    strong_citations = [c for c in citations if c.warning is None and c.section == "EXPERIENCE"]
    weak_citations = [c for c in citations if c.warning is not None or c.section != "EXPERIENCE"]

    # Construction du message
    parts = []
    if strong_citations:
        parts.append(
            f"J'ai trouvé {len(strong_citations)} profil(s) avec une expérience "
            "concernante correspondante :"
        )
        for cit in strong_citations[:3]:  # Max 3 citations fortes
            parts.append(f"- [{cit.section}] {cit.filename} : {cit.excerpt}")
        if len(strong_citations) > 3:
            parts.append(f"... et {len(strong_citations) - 3} autre(s) profil(s).")

    if weak_citations:
        if parts:
            parts.append("")  # ligne vide
        warnings_noted = False
        for cit in weak_citations[:3]:  # Max 3 citations faibles
            if cit.warning:
                if not warnings_noted:
                    parts.append("⚠️  Avertissements (preuves faibles) :")
                    warnings_noted = True
                parts.append(f"- [{cit.section}] {cit.filename} : {cit.excerpt} "
                              f"({cit.warning})")
            else:
                parts.append(f"- [{cit.section}] {cit.filename} : {cit.excerpt}")
        if len(weak_citations) > 3:
            parts.append(f"... et {len(weak_citations) - 3} autre(s) citation(s) avec avertissement.")

    # Si aucune citation n'a pu être extraite (cas edge)
    if not parts:
        parts.append("Aucune preuve trouvée dans les dossiers autorisés")

    message = " ".join(parts)

    return AIResponse(
        session_id=session_id,
        message=message,
        citations=citations,
        proposed_action=None,
    )