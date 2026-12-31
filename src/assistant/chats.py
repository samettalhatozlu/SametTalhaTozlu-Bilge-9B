"""Saved conversations of the web UI: one JSON file per chat, kept only on this computer."""

from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

_ID_RE = re.compile(r"[0-9a-f]{32}")


class ChatStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._lock = threading.Lock()

    def _path(self, chat_id: str) -> Path:
        if not isinstance(chat_id, str) or not _ID_RE.fullmatch(chat_id):  # ids become file names
            raise ValueError("geçersiz sohbet")
        return self.folder / f"{chat_id}.json"

    def list(self) -> list[dict[str, Any]]:
        chats = []
        for path in self.folder.glob("*.json"):
            try:
                chat = json.loads(path.read_text(encoding="utf-8"))
                chats.append({k: chat[k] for k in ("id", "title", "workspace", "updated")})
            except (OSError, ValueError, KeyError, TypeError):
                continue  # one damaged file must not hide the others
        return sorted(chats, key=lambda c: c["updated"], reverse=True)

    def get(self, chat_id: str) -> dict[str, Any]:
        return json.loads(self._path(chat_id).read_text(encoding="utf-8"))

    def save(self, chat_id: str, workspace: str, turns: list[Any]) -> None:
        path = self._path(chat_id)
        if not turns or not all(isinstance(t, dict) and isinstance(t.get("user"), str) for t in turns):
            raise ValueError("geçersiz sohbet")
        title = " ".join(turns[0]["user"].split())[:80]
        chat = {"id": chat_id, "title": title, "workspace": workspace, "updated": time.time(), "turns": turns}
        with self._lock:
            self.folder.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(chat, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, path)  # a crash never leaves a half-written chat

    def delete(self, chat_id: str) -> None:
        with self._lock:
            self._path(chat_id).unlink(missing_ok=True)
