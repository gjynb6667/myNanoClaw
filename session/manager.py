from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any


class SessionManager:
    def __init__(self, sessions_dir: str = "workspace/sessions") -> None:
        sessions_dir_abs = os.path.abspath(sessions_dir)

        normalized = os.path.normcase(os.path.normpath(sessions_dir_abs))
        parts = [p.lower() for p in normalized.split(os.path.sep) if p]
        if "workspace" not in parts:
            sessions_dir_abs = os.path.abspath(os.path.join("workspace", "sessions"))

        self.sessions_dir = sessions_dir_abs
        os.makedirs(self.sessions_dir, exist_ok=True)

    def _get_session_path(self, session_key: str) -> str:
        safe_key = session_key.replace(":", "_").replace("/", "_").replace("\\", "_")
        return os.path.join(self.sessions_dir, f"{safe_key}.jsonl")

    def save_message(self, session_key: str, message: dict) -> None:
        path = self._get_session_path(session_key)
        record: dict[str, Any] = dict(message)
        record["timestamp"] = datetime.now().isoformat()

        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def get_history(self, session_key: str) -> list[dict]:
        path = self._get_session_path(session_key)
        if not os.path.exists(path):
            return []

        messages: list[dict] = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                obj.pop("timestamp", None)
                messages.append(obj)

        return messages

    def clear(self, session_key: str) -> None:
        path = self._get_session_path(session_key)
        if os.path.exists(path):
            os.remove(path)

    def list_sessions(self) -> list[str]:
        if not os.path.isdir(self.sessions_dir):
            return []

        session_keys: list[str] = []
        for name in sorted(os.listdir(self.sessions_dir)):
            if not name.endswith(".jsonl"):
                continue
            key = name[: -len(".jsonl")].replace("_", ":")
            session_keys.append(key)
        return session_keys
