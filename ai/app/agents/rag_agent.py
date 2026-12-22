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
import re

import httpx
from pydantic import BaseModel, Field

from .. import llm
from .evidence import build_citations
from ..backend_client import BackendClient, BackendUnavailable
from ..config import settings
from ..llm import embed, LLMError
from ..prompt_registry import load_prompt
from ..schemas import AIResponse


NO_EVIDENCE = "Aucune preuve trouvée dans les dossiers autorisés"


_FUNCTION_WORDS = set("a à au aux avec ce ces dans de des du en et la le les leur ont ou par pour qui quel quels "
                      "quelle quelles que sur un une d l the of and in with for".split())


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


def _excerpt_term(query: str, text: str) -> str | None:
    """Mot de la recherche présent dans l'extrait, pour centrer la citation dessus."""
    words = sorted(re.findall(r"\w{4,}", query), key=len, reverse=True)
    return next((w for w in words if w.casefold() in text.casefold()), None)


async def _add_names(client: BackendClient, hits: list[dict]) -> None:
    """rag/search ne renvoie ni nom de fichier ni candidat : on les lit dans la candidature."""
    unnamed = {h["application_id"] for h in hits if h["filename"] == h["document_id"] and h["application_id"]}
    for application_id in unnamed:
        try:
            application = await client.application(application_id)
        except httpx.HTTPError:
            continue
        files = {d["id"]: d["filename"] for d in application.get("documents", [])}
        for hit in hits:
            if hit["application_id"] == application_id:
                hit["filename"] = files.get(hit["document_id"]) or hit["filename"]
                hit["candidate"] = (application.get("candidate") or {}).get("full_name")


async def answer_rag(
    question: str,
    offer_id: str | None = None,
    token: str | None = None,
    session_id: str = "default",
    application_ids: list[str] | None = None,
) -> AIResponse:
    """Cherche dans les CV autorisés et cite les passages, preuves fortes d'abord."""
    if not token:
        raise ValueError("JWT utilisateur manquant pour la recherche RAG")
    query = await _normalize_query(question)
    # local-hash compare des mots : « de » suffirait à rapprocher n'importe quels textes.
    words = [w for w in query.split() if w.casefold() not in _FUNCTION_WORDS]
    vector = (await asyncio.to_thread(embed, [" ".join(words) or query], input_type="query"))[0]

    client = BackendClient(token=token)
    try:
        response = await client.rag_search(
            query_embedding=vector, offer_id=offer_id, top_k=50 if application_ids else 8
        )
        try:
            hits = BackendClient.parse_hits(response.json())
        except ValueError as exc:
            raise BackendUnavailable("Réponse RAG du Backend non JSON") from exc
        hits = [
            h for h in hits
            if (h.get("distance") is None or h["distance"] <= settings.rag_max_distance)
            and (not application_ids or h["application_id"] in application_ids)
        ][:8]
        await _add_names(client, hits)
    finally:
        await client.close()

    if not hits:
        return AIResponse(session_id=session_id, message=NO_EVIDENCE)

    citations = [c for h in hits for c in build_citations([h], term=_excerpt_term(query, h["text"]))]
    candidates = {h["document_id"]: h.get("candidate") or h["filename"] for h in hits}
    strong = list(dict.fromkeys(candidates[c.document_id] for c in citations if c.warning is None))
    weak = [n for n in dict.fromkeys(candidates[c.document_id] for c in citations) if n not in strong]
    parts = []
    if strong:
        parts.append(f"Expérience professionnelle citée pour {len(strong)} candidat(s) : {', '.join(strong)}.")
    if weak:
        parts.append(f"Preuve à vérifier pour {len(weak)} candidat(s) : {', '.join(weak)}.")
    parts.append("Les passages cités sont ci-dessous. La présélection reste votre décision.")
    # Tri stable : preuves sans avertissement d'abord, puis par proximité.
    citations.sort(key=lambda c: c.warning is not None)
    return AIResponse(session_id=session_id, message="\n".join(parts), citations=citations)
