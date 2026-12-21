"""Client LLM : JSON demandé dans le prompt puis validé par Pydantic (1 retry)."""
import json, re
import httpx
from pydantic import BaseModel, ValidationError
from . import config

class LLMError(Exception):
    pass

def extract_json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("aucun JSON dans la réponse")
    return json.loads(text[start:end + 1])

async def chat(messages: list[dict]) -> str:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.post(
                f"{config.LLM_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                json={"model": config.LLM_MODEL, "messages": messages,
                      "temperature": 0.2, "max_tokens": 2000})
            r.raise_for_status()
            data = r.json()
            print("tokens:", data.get("usage", {}).get("total_tokens"))
            return data["choices"][0]["message"]["content"] or ""
    except (httpx.HTTPError, KeyError, ValueError) as e:
        raise LLMError(str(e)) from e

async def structured(system: str, user: str, model: type[BaseModel]):
    schema = json.dumps(model.model_json_schema(), ensure_ascii=False)
    messages = [
        {"role": "system", "content": f"{system}\nRéponds UNIQUEMENT avec un objet JSON conforme à ce schéma : {schema}"},
        {"role": "user", "content": user}]
    for _ in range(2):
        raw = await chat(messages)
        try:
            return model.model_validate(extract_json(raw))
        except (ValueError, ValidationError) as e:
            messages += [{"role": "assistant", "content": raw},
                         {"role": "user", "content": f"JSON invalide ({e}). Corrige."}]
    raise LLMError("réponse JSON invalide")
