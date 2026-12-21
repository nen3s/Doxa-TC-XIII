from __future__ import annotations

import json
import time
from typing import Any, List

import httpx

from .config import settings
from .exceptions import LLMError, EmbeddingDimensionError


def _sleep(attempt: int) -> None:
    """Attente croissante : 1s, 2s, 4s..."""
    delay = 2 ** (attempt - 1)
    time.sleep(delay)


def _extract_json(response_text: str) -> Any:
    """Extrait un JSON du texte de réponse, même entouré de texte."""
    text = response_text.strip()

    # Essayer de parser le texte entier d'abord
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Chercher un bloc JSON {...} ou [...]
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidate = text[start : end + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Aucune extraction possible
    raise LLMError(f"Impossible d'extraire du JSON de la réponse : {response_text[:100]!r}")


def embed(texts: List[str], input_type: str = "passage") -> List[List[float]]:
    """Génère des embeddings via le fournisseur LLM (NVIDIA API compatible OpenAI).

    POST {llm_base_url}/embeddings
    Corps : { model, input_type, inputs: texts }
    Vérifie que chaque vecteur a la dimension attendue.
    """
    base_url = settings.llm_base_url
    model = settings.embedding_model

    if not model:
        raise LLMError("Paramètre embedding_model manquant dans les settings")

    url = f"{base_url}/embeddings"
    payload = {"model": model, "input_type": input_type, "input": texts}

    for attempt in range(1, 4):  # 3 retries
        try:
            response = httpx.post(url, json=payload, timeout=settings.ai_timeout_seconds)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                _sleep(attempt)
                continue
            raise LLMError(f"Erreur HTTP de l'API d'embedding : {e}") from e
        except httpx.RequestError as e:
            if attempt < 3:
                _sleep(attempt)
                continue
            raise LLMError(f"Erreur de connexion pour l'embedding : {e}") from e

        # Traitement de la réponse réussie
        data = response.json()

        # L'API NVIDIA renvoie : {"data": [{"embedding": [...]}], "model": "...", "usage": {...}}
        embeddings = []
        for item in data.get("data", []):
            vector = item.get("embedding", [])
            if len(vector) != settings.embedding_dim:
                raise EmbeddingDimensionError(
                    f"Dimension reçue : {len(vector)}, attendue : {settings.embedding_dim}"
                )
            embeddings.append(vector)

        if len(embeddings) != len(texts):
            raise LLMError(
                f"Nombre d'embeddings reçus ({len(embeddings)}) différent du nombre de requêtes ({len(texts)})"
            )

        return embeddings

    # Si on sort de la boucle sans succès
    raise LLMError("Toutes les tentatives d'embedding ont échoué")


def chat_json(system: str, user: str) -> dict:
    """Appelle le LLM via chat/completions et retourne le dictionnaire JSON parsé.

    POST {llm_base_url}/chat/completions
    Corps : { model, temperature, messages: [{role: "system", content}, {role: "user", content}] }
    Sortie : dict parsé depuis la réponse JSON.
    """
    base_url = settings.llm_base_url
    model = settings.llm_model

    if not model:
        raise LLMError("Paramètre llm_model manquant dans les settings")

    url = f"{base_url}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }

    for attempt in range(1, 3):  # 1 relance max si JSON invalide
        try:
            response = httpx.post(url, json=payload, timeout=settings.ai_timeout_seconds)
            response.raise_for_status()
            data = response.json()

            # L'API NVIDIA peut renvoyer la réponse sous forme de texte entourant du JSON
            choice = data.get("choices", [{}])[0]
            raw_message = choice.get("message", {}).get("content", "")

            result = _extract_json(raw_message)
            if not isinstance(result, dict):
                raise LLMError("La réponse extraite n'est pas un dictionnaire")

            return result

        except (json.JSONDecodeError, LLMError):
            if attempt < 2:
                continue
            raise LLMError("Impossible d'extraire un JSON valide de la réponse LLM")
        except httpx.HTTPStatusError as e:
            if e.response.status_code in (500, 502, 503, 504) and attempt < 2:
                continue
            raise LLMError(f"Erreur HTTP de l'API chat : {e}") from e
        except httpx.RequestError as e:
            if attempt < 2:
                continue
            raise LLMError(f"Erreur de connexion pour le chat LLM : {e}") from e

    raise LLMError("Toutes les tentatives d'appel LLM ont échoué")