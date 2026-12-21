from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from .config import settings


# --- Constantes et schémas provisoires ---

# Champ(s) requis pour l'upsert de chunks (à compléter selon le schéma réel du Backend)
# TODO : compléter les noms de champs exacts tels que définis par l'API Backend
UPSERT_FIELDS = [
    "document_id",
    "application_id",
    "offer_id",
    "filename",
    "section",
    "text",
    "page",
    "chunk_index",
]


# --- Exceptions ---


class BackendForbidden(httpx.HTTPStatusError):
    """Lève 401/403 — le service IA ne contourne jamais un refus du Backend."""

    def __init__(self, message: str = "Accès refusé par le Backend (401/403)") -> None:
        super().__init__(message, request=None, response=None)


class BackendUnavailable(httpx.HTTPStatusError):
    """Lève sur timeout ou erreur 5xx du Backend."""

    def __init__(self, message: str = "Backend indisponible (timeout ou 5xx)") -> None:
        super().__init__(message, request=None, response=None)


# --- Client Backend ---


class BackendClient:
    """Client HTTP async vers le Backend IA, avec propagation JWT."""

    def __init__(self, token: str) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.backend_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=settings.ai_timeout_seconds,
        )

    # ── Chunks ──────────────────────────────────────────────────────────────

    async def chunks_upsert(self, chunks: List[Dict[str, Any]]) -> httpx.Response:
        """POST /api/v1/ai-tools/chunks/upsert  —  corps {"chunks": [...]}.

        Le schéma des chunks est provisoire : les noms de champs sont définis
        dans la constante UPSERT_FIELDS (avec TODO ci-dessus).
        """
        response = await self._client.post(
            "/api/v1/ai-tools/chunks/upsert",
            json={"chunks": chunks},
        )
        # Lever des exceptions personnalisées selon le code statut
        if response.status_code in (401, 403):
            raise BackendForbidden(
                f"Accès refusé ({response.status_code}) par le Backend"
            )
        if response.status_code >= 500:
            raise BackendUnavailable(
                f"Erreur serveur ({response.status_code}) du Backend"
            )
        response.raise_for_status()  # pour les autres codes 4xx
        return response

    # ── RAG search ────────────────────────────────────────────────────────

    async def rag_search(
        self,
        query_embedding: List[float],
        offer_id: Optional[str],
        top_k: int = 8,
    ) -> httpx.Response:
        """POST /api/v1/ai-tools/rag/search  —  corps {"query_embedding", "offer_id", "top_k"}."""
        payload = {
            "query_embedding": query_embedding,
            "offer_id": offer_id,
            "top_k": top_k,
        }
        response = await self._client.post("/api/v1/ai-tools/rag/search", json=payload)
        # Lever des exceptions personnalisées selon le code statut
        if response.status_code in (401, 403):
            raise BackendForbidden(
                f"Accès refusé ({response.status_code}) par le Backend"
            )
        if response.status_code >= 500:
            raise BackendUnavailable(
                f"Erreur serveur ({response.status_code}) du Backend"
            )
        response.raise_for_status()  # pour les autres codes 4xx
        return response

    # ── Utilitaires de parsing ────────────────────────────────────────────

    @staticmethod
    def parse_hits(response_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Parser la réponse /rag/search en liste de dicts {document_id, application_id, filename, section, text}.

        TODO : adapter selon le format JSON réel renvoyé par le Backend.
        """
        if not isinstance(response_data, dict):
            raise BackendUnavailable("Réponse RAG invalide : objet JSON attendu")
        if "hits" in response_data:
            hits = response_data["hits"]
        elif "results" in response_data:
            hits = response_data["results"]
        else:
            raise BackendUnavailable("Réponse RAG invalide : champ hits absent")
        if not isinstance(hits, list):
            raise BackendUnavailable("Réponse RAG invalide : liste de résultats attendue")
        parsed: List[Dict[str, Any]] = []
        for hit in hits:
            if not isinstance(hit, dict):
                raise BackendUnavailable("Réponse RAG invalide : résultat non structuré")
            for field in ("document_id", "filename", "section", "text"):
                if not isinstance(hit.get(field), str) or not hit[field].strip():
                    raise BackendUnavailable(
                        f"Réponse RAG invalide : champ {field} absent ou vide"
                    )
            application_id = hit.get("application_id")
            if application_id is not None and not isinstance(application_id, str):
                raise BackendUnavailable("Réponse RAG invalide : application_id doit être du texte")
            page = hit.get("page")
            if page is not None and (not isinstance(page, int) or isinstance(page, bool)):
                raise BackendUnavailable("Réponse RAG invalide : page doit être un entier ou null")
            parsed.append(
                {
                    "document_id": hit["document_id"],
                    "application_id": application_id,
                    "filename": hit["filename"],
                    "section": hit["section"],
                    "page": page,
                    "text": hit["text"],
                }
            )
        return parsed

    # ── Fermeture ──────────────────────────────────────────────────────────

    async def close(self) -> None:
        """Fermer le client HTTP."""
        await self._client.aclose()