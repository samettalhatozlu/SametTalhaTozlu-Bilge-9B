"""Ollama backend (Windows / Linux / macOS) for SametTalhaTozlu-Bilge-9B.

Sends the exact training prompt (``build_prompt``) in raw mode, so Ollama's own chat
template is bypassed and the model sees the same format it was fine-tuned on.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from assistant.prompting import IM_END

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
RETRY_WAIT_S = 3


class ModelUnavailable(RuntimeError):
    """The message is written for the user."""


class Stopped(Exception):
    """The user pressed stop."""


class OllamaModel:
    def __init__(self, model: str, url: str = DEFAULT_OLLAMA_URL, timeout: int = 600) -> None:
        self.model = model
        self.url = url.rstrip("/")
        self.timeout = timeout
        self.stopped: Callable[[], bool] = lambda: False  # asked after every token

    def generate_text(self, prompt: str, max_tokens: int = 384, temp: float = 0.0) -> str:
        body = {
            "model": self.model,
            "prompt": prompt,
            "raw": True,
            "stream": True,  # lets a stopped answer end at once: Ollama quits when the connection closes
            "options": {
                "temperature": temp, "num_predict": max_tokens, "stop": [IM_END], "num_ctx": 4096,
                "repeat_penalty": 1.0,  # the default (1.1) punishes copying values from the request
            },
        }
        for attempt in range(3):
            if self.stopped():
                raise Stopped
            try:
                reply = self._post(body)
            except urllib.error.HTTPError as exc:
                if exc.code < 500:
                    raise
                reply = {}
            # With the GPU out of memory Ollama may answer 200 with no text at all; the model itself always
            # produces at least one token. The runner stays broken until the model is loaded again.
            if reply.get("response") or (reply.get("done_reason") == "stop" and reply.get("eval_count")):
                return str(reply.get("response") or "").split(IM_END)[0].strip()
            self._unload()
            time.sleep(RETRY_WAIT_S * (attempt + 1))
        raise ModelUnavailable(
            "Model yanıt veremedi; büyük olasılıkla bellek yetmiyor. Açık olan diğer yapay zeka modellerini ve ağır programları kapatıp yeniden deneyin."
        )

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{self.url}/api/generate",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            text, reply = [], {}
            for line in r:
                if self.stopped():
                    raise Stopped
                reply = json.loads(line)
                text.append(reply.get("response") or "")
            return {**reply, "response": "".join(text)}

    def _unload(self) -> None:
        """Unloads only this model; other models of the user are left alone."""
        try:
            self._post({"model": self.model, "keep_alive": 0})
        except (OSError, ValueError):
            pass  # the next attempt reports the problem
