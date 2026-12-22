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

from pydantic import BaseModel, Field

from .. import llm
from .evidence import build_citations
from ..backend_client import BackendClient, BackendUnavailable
from ..llm import embed, LLMError
from ..prompt_registry import load_prompt
from ..schemas import AIResponse


# --- Constantes ---

# Terme par défaut utilisé pour les extraits quand on cherche un mot-clé
DEFAULT_TERM = "recherche"

class QueryRewrite(BaseModel):
    query: str = Field(min_length=1)

async def _normalize_query(question: str) -> str:
    """Reformule la question en termes de recherche pour l'embedding.

    Garde les technologies et le secteur, mais oriente vers une recherche
    vectorielle plutôt qu'une recherche par mots-clés simples.
    Si le LLM échoue, on retourne la question brute.
    """
    try:
        result = await llm.structured(
            load_prompt("rag_query_rewrite"),
            f"<question>\n{question}\n</question>",
            QueryRewrite,
        )
        return result.query.strip() or question
    except LLMError:
        return question


async def answer_rag(
    question: str,
    offer_id: str | None = None,
    token: str | None = None,
    session_id: str = "default",
) -> AIResponse:
    """Return cited RAG evidence for the user's authorized scope.

    Étapes :
    1. Normaliser la requête avec le LLM.
    2. Embedding de la requête (input_type="query").
    3. Appel BackendClient.rag_search.
    4. Gestion des résultats vides.
    5. Construction des citations et message de réponse.
    """
    # ---- Étape 1 : Normalisation ----
    normalized = await _normalize_query(question)

    # ---- Étape 2 : Embedding de la requête ----
    query_embedding = (
        await asyncio.to_thread(embed, [normalized], input_type="query")
    )[0]

    # ---- Étape 3 : Recherche RAG via Backend ----
    if not token:
        raise ValueError("JWT utilisateur manquant pour la recherche RAG")
    client = BackendClient(token=token)

    try:
        rag_response = await client.rag_search(
            query_embedding=query_embedding,
            offer_id=offer_id,
            top_k=8,
        )
    finally:
        await client.close()

    try:
        hits = BackendClient.parse_hits(rag_response.json())
    except ValueError as exc:
        raise BackendUnavailable("Réponse RAG du Backend non JSON") from exc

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