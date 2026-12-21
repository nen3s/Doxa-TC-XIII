import json
import re
from pathlib import Path

PROMPT_ROOT = Path(__file__).parent / "prompt_versions"


def load_prompt(name: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        raise ValueError(f"Nom de prompt invalide : {name}")

    manifest_path = PROMPT_ROOT / "active.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Impossible de lire le registre de prompts : {manifest_path}") from exc

    version = manifest.get(name)
    if not isinstance(version, str) or not re.fullmatch(r"v[1-9][0-9]*", version):
        raise RuntimeError(f"Aucune version active valide pour le prompt « {name} »")

    prompt_path = PROMPT_ROOT / name / f"{version}.md"
    try:
        prompt = prompt_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise RuntimeError(f"Version de prompt introuvable : {prompt_path}") from exc
    if not prompt:
        raise RuntimeError(f"Le prompt est vide : {prompt_path}")
    return prompt
