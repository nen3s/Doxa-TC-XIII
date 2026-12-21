"""Stockage durable des propositions HITL en attente de confirmation."""
import json
import logging
import os
import threading
import time
from pathlib import Path

from ..schemas import ProposedAction

logger = logging.getLogger(__name__)


class ActionStore:
    def __init__(self, path: Path | None, ttl_seconds: int = 3600):
        self.path = Path(path) if path else None
        self.ttl_seconds = max(1, int(ttl_seconds))
        self._lock = threading.RLock()

    def load(self) -> dict[str, dict]:
        if self.path is None or not self.path.exists():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("Etat HITL illisible, démarrage avec un état vide")
            return {}
        raw_entries = data.get("entries") if isinstance(data, dict) else None
        if not isinstance(raw_entries, dict):
            return {}
        now = time.time()
        entries: dict[str, dict] = {}
        for action_id, entry in raw_entries.items():
            if not isinstance(entry, dict) or not isinstance(entry.get("action"), dict):
                continue
            if float(entry.get("expires_at") or 0) <= now:
                continue
            try:
                action = ProposedAction.model_validate(entry["action"])
            except ValueError:
                continue
            status = entry.get("status", "pending")
            if status == "processing":
                status = "pending"
            entries[action_id] = {
                "owner": entry.get("owner"),
                "status": status,
                "created_at": entry.get("created_at", now),
                "expires_at": entry.get("expires_at", now + self.ttl_seconds),
                "action": action,
            }
        return entries

    def save(self, pending: dict[str, dict]) -> None:
        if self.path is None:
            return
        with self._lock:
            payload_entries = {}
            for action_id, entry in pending.items():
                action = entry.get("action")
                action_payload = action.model_dump(mode="json") if hasattr(action, "model_dump") else action
                payload_entries[action_id] = {
                    "owner": entry.get("owner"),
                    "status": entry.get("status", "pending"),
                    "created_at": entry.get("created_at"),
                    "expires_at": entry.get("expires_at"),
                    "action": action_payload,
                }
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp_path = self.path.with_name(f".{self.path.name}.{os.getpid()}.tmp")
                tmp_path.write_text(
                    json.dumps({"version": 1, "entries": payload_entries}, ensure_ascii=False),
                    encoding="utf-8",
                )
                os.replace(tmp_path, self.path)
            except OSError:
                logger.exception("Impossible de persister l'état HITL")
