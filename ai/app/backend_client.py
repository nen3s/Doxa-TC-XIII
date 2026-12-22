from __future__ import annotations

from typing import Any, Dict, List, Optional

import httpx

from .config import settings


# --- Constantes et schémas provisoires ---

# Champs d'un chunk attendus par POST /api/v1/ai-tools/chunks/upsert
# (le Backend déduit application_id/offer_id du document_id).
UPSERT_FIELDS = [
    "section",
    "page",
    "content",
    "embedding",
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


class BackendRejected(httpx.HTTPStatusError):
    """Autre refus 4xx : ressource introuvable, requête invalide ou conflit."""

    def __init__(self, status: int, detail: str = "") -> None:
        self.status = status
        super().__init__(f"Requête refusée ({status}) par le Backend : {detail}", request=None, response=None)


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

    async def chunks_upsert(
        self, document_id: str, chunks: List[Dict[str, Any]]
    ) -> httpx.Response:
        """POST /api/v1/ai-tools/chunks/upsert — corps {"document_id", "chunks": [...]}.

        Chaque chunk est converti au schéma réel du Backend : section, page,
        content et embedding.
        """
        normalized = [
            {
                "section": chunk.get("section"),
                "page": chunk.get("page"),
                "content": (
                    chunk["content"]
                    if chunk.get("content") is not None
                    else chunk.get("text", "")
                ),
                "embedding": chunk.get("embedding", []),
            }
            for chunk in chunks
        ]
        response = await self._client.post(
            "/api/v1/ai-tools/chunks/upsert",
            json={"document_id": document_id, "chunks": normalized},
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

    async def application(self, application_id: str) -> Dict[str, Any]:
        """GET /api/v1/applications/{id} — nom du candidat et des fichiers, absents de rag/search."""
        response = await self._client.get(f"/api/v1/applications/{application_id}")
        response.raise_for_status()
        return response.json()

    # ── Utilitaires de parsing ────────────────────────────────────────────

    @staticmethod
    def parse_hits(response_data: Any) -> List[Dict[str, Any]]:
        """Parser la réponse /rag/search en liste de dicts
        {document_id, application_id, filename, section, page, text}.

        Le Backend réel renvoie une liste de RagHit ; les enveloppes
        {"hits": [...]} / {"results": [...]} restent acceptées.
        """
        backend_list = isinstance(response_data, list)
        if backend_list:
            hits = response_data
        elif isinstance(response_data, dict):
            if "hits" in response_data:
                hits = response_data["hits"]
            elif "results" in response_data:
                hits = response_data["results"]
            else:
                raise BackendUnavailable("Réponse RAG invalide : champ hits absent")
            if not isinstance(hits, list):
                raise BackendUnavailable("Réponse RAG invalide : liste de résultats attendue")
        else:
            raise BackendUnavailable("Réponse RAG invalide : objet JSON attendu")
        parsed: List[Dict[str, Any]] = []
        for hit in hits:
            if not isinstance(hit, dict):
                raise BackendUnavailable("Réponse RAG invalide : résultat non structuré")
            if backend_list:
                document_id = hit.get("document_id")
                if not isinstance(document_id, str) or not document_id.strip():
                    raise BackendUnavailable(
                        "Réponse RAG invalide : champ document_id absent ou vide"
                    )
                content = hit.get("content")
                if not isinstance(content, str) or not content.strip():
                    raise BackendUnavailable(
                        "Réponse RAG invalide : champ content absent ou vide"
                    )
                section = hit.get("section")
                if section is not None and not isinstance(section, str):
                    raise BackendUnavailable(
                        "Réponse RAG invalide : section doit être du texte ou null"
                    )
                filename = hit.get("filename")
                if not isinstance(filename, str) or not filename.strip():
                    filename = document_id
                text = content
            else:
                for field in ("document_id", "filename", "section", "text"):
                    if not isinstance(hit.get(field), str) or not hit[field].strip():
                        raise BackendUnavailable(
                            f"Réponse RAG invalide : champ {field} absent ou vide"
                        )
                document_id = hit["document_id"]
                filename = hit["filename"]
                section = hit["section"]
                text = hit["text"]
            application_id = hit.get("application_id")
            if application_id is not None and not isinstance(application_id, str):
                raise BackendUnavailable("Réponse RAG invalide : application_id doit être du texte")
            page = hit.get("page")
            if page is not None and (not isinstance(page, int) or isinstance(page, bool)):
                raise BackendUnavailable("Réponse RAG invalide : page doit être un entier ou null")
            parsed.append(
                {
                    "document_id": document_id,
                    "application_id": application_id,
                    "filename": filename,
                    "section": section.strip() if isinstance(section, str) and section.strip() else "UNKNOWN",
                    "page": page,
                    "text": text,
                    "distance": hit.get("distance"),
                }
            )
        return parsed

    # ── Fermeture ──────────────────────────────────────────────────────────

    async def close(self) -> None:
        """Fermer le client HTTP."""
        await self._client.aclose()