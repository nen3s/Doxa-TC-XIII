from __future__ import annotations

import hashlib
import json
import math
import re
import time
import unicodedata
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from .config import settings
from .exceptions import EmbeddingDimensionError, LLMError


def _headers() -> dict[str, str]:
    if not settings.llm_api_key:
        raise LLMError("LLM_API_KEY n'est pas configurée")
    return {"Authorization": f"Bearer {settings.llm_api_key}"}


def extract_json(text: str) -> dict[str, Any]:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("aucun objet JSON dans la réponse")
    result = json.loads(text[start : end + 1])
    if not isinstance(result, dict):
        raise ValueError("un objet JSON était attendu")
    return result


def _sleep(attempt: int) -> None:
    time.sleep(2 ** (attempt - 1))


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


LOCAL_EMBEDDING_MODEL = "local-hash"


def _local_embed(texts: list[str], dim: int) -> list[list[float]]:
    """Embedding lexical déterministe (mots, bigrammes, n-grammes de caractères)."""
    if dim <= 0:
        raise LLMError("embedding_dim doit être strictement positif")
    vectors: list[list[float]] = []
    for text in texts:
        normalized = unicodedata.normalize("NFKD", text.lower())
        normalized = "".join(c for c in normalized if not unicodedata.combining(c))
        words = re.findall(r"[a-z0-9]+", normalized)
        features: dict[str, float] = {}
        for word in words:
            features[word] = features.get(word, 0.0) + 1.0
            for i in range(max(0, len(word) - 3)):
                gram = f"cg:{word[i:i + 4]}"
                features[gram] = features.get(gram, 0.0) + 0.25
        for left, right in zip(words, words[1:]):
            bigram = f"bg:{left}_{right}"
            features[bigram] = features.get(bigram, 0.0) + 0.5
        vector = [0.0] * dim
        if features:
            for feature, weight in features.items():
                digest = hashlib.sha256(feature.encode("utf-8")).digest()
                index = int.from_bytes(digest[:4], "big") % dim
                sign = 1.0 if digest[4] & 1 else -1.0
                vector[index] += sign * weight
            norm = math.sqrt(sum(value * value for value in vector))
            if norm:
                vector = [round(value / norm, 8) for value in vector]
        else:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            vector[int.from_bytes(digest[:4], "big") % dim] = 1.0
        vectors.append(vector)
    return vectors


def embed(texts: list[str], input_type: str = "passage") -> list[list[float]]:
    """Génère des embeddings via le fournisseur LLM ou le fallback lexical local.

    POST {llm_base_url}/embeddings
    Corps : { model, input_type, input: texts }
    Vérifie que chaque vecteur a la dimension attendue.
    """
    base_url = settings.llm_base_url
    model = settings.embedding_model

    if not model:
        raise LLMError("Paramètre embedding_model manquant dans les settings")

    if model.strip().lower() == LOCAL_EMBEDDING_MODEL:
        return _local_embed(texts, settings.embedding_dim)

    url = f"{base_url.rstrip('/')}/embeddings"
    payload = {"model": model, "input_type": input_type, "input": texts}
    headers = _headers()

    for attempt in range(1, 4):  # 3 retries
        try:
            response = httpx.post(
                url,
                json=payload,
                headers=headers,
                timeout=settings.ai_timeout_seconds,
            )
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
        try:
            data = response.json()
        except ValueError as exc:
            raise LLMError("Réponse JSON invalide de l'API d'embedding") from exc
        if not isinstance(data, dict):
            raise LLMError("Réponse invalide de l'API d'embedding")

        # L'API NVIDIA renvoie : {"data": [{"embedding": [...]}], "model": "...", "usage": {...}}
        embeddings = []
        items = data.get("data")
        if not isinstance(items, list):
            raise LLMError("Réponse d'embedding sans liste de vecteurs")
        for item in items:
            if not isinstance(item, dict):
                raise LLMError("Élément de réponse d'embedding invalide")
            vector = item.get("embedding", [])
            if not isinstance(vector, list):
                raise LLMError("Vecteur d'embedding invalide")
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

    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    headers = _headers()

    for attempt in range(1, 3):  # 1 relance max si JSON invalide
        try:
            response = httpx.post(
                url,
                json=payload,
                headers=headers,
                timeout=settings.ai_timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()

            # L'API NVIDIA peut renvoyer la réponse sous forme de texte entourant du JSON
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise LLMError("Réponse du chat LLM sans choix exploitable")
            message = choices[0].get("message")
            if not isinstance(message, dict):
                raise LLMError("Réponse du chat LLM sans message")
            raw_message = message.get("content", "")
            if not isinstance(raw_message, str):
                raise LLMError("Contenu de réponse LLM invalide")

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


async def chat(messages: list[dict[str, str]]) -> str:
    headers = _headers()
    try:
        async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
            response = await client.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json={
                    "model": settings.llm_model,
                    "messages": messages,
                    "temperature": 0.2,
                    "max_tokens": 2000,
                },
            )
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise LLMError("Réponse fournisseur invalide : objet JSON attendu")
            choices = data.get("choices")
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise LLMError("Réponse fournisseur invalide : aucun choix exploitable")
            message = choices[0].get("message")
            if not isinstance(message, dict):
                raise LLMError("Réponse fournisseur invalide : message absent")
            content = message.get("content")
            if content is not None and not isinstance(content, str):
                raise LLMError("Réponse fournisseur invalide : contenu textuel attendu")
            return content or ""
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise LLMError(str(exc)) from exc


async def structured(system: str, user: str, model: type[BaseModel]):
    schema = json.dumps(model.model_json_schema(), ensure_ascii=False)
    messages = [
        {
            "role": "system",
            "content": (
                f"{system}\nRéponds UNIQUEMENT avec un objet JSON conforme "
                f"à ce schéma : {schema}"
            ),
        },
        {"role": "user", "content": user},
    ]
    for _ in range(2):
        raw = await chat(messages)
        try:
            return model.model_validate(extract_json(raw))
        except (ValueError, ValidationError) as exc:
            messages += [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"JSON invalide ({exc}). Corrige."},
            ]
    raise LLMError("réponse JSON invalide")
