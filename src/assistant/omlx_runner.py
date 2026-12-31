"""oMLX backend (Macs with Apple Silicon) for the assistant.

The app runs its own oMLX server with its own settings folder, so the user's oMLX settings, models and
access key stay untouched. The LoRA adapter is kept separate from the 4-bit base model, exactly as in
training and in the tests; merging it into 4-bit weights would round part of it away.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from assistant.ollama_runner import RETRY_WAIT_S, ModelUnavailable, Stopped
from assistant.prompting import IM_END, IM_START

MODEL_NAME = "assistant"
DEFAULT_PORT = 8766
CONTEXT_TOKENS = 4096
START_TIMEOUT_S = 90
NO_MEMORY = (
    "Model yanıt veremedi; büyük olasılıkla bellek yetmiyor. "
    "Açık olan diğer yapay zeka modellerini ve ağır programları kapatıp yeniden deneyin."
)
APP_CLI = Path("/Applications/oMLX.app/Contents/MacOS/omlx-cli")


class OmlxModel:
    """Sends the exact training prompt as a plain completion, so no chat template is applied."""

    def __init__(self, url: str, api_key: str, model: str = MODEL_NAME, timeout: int = 600) -> None:
        self.url = url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.stopped: Callable[[], bool] = lambda: False  # asked after every token

    def generate_text(self, prompt: str, max_tokens: int = 384, temp: float = 0.0) -> str:
        body = {
            "model": self.model, "prompt": prompt, "max_tokens": max_tokens, "temperature": temp,
            "top_p": 1.0, "repetition_penalty": 1.0, "stop": [IM_END, IM_START], "stream": True,
        }
        for attempt in range(3):
            if self.stopped():
                raise Stopped
            try:
                text, finished = self._post(body)
            except urllib.error.HTTPError as exc:
                # oMLX answers 400 when its memory guard refuses the prompt; that can pass once memory is free.
                if exc.code < 500 and not re.search(rb"memory|prefill", exc.read(), re.I):
                    raise
                text, finished = "", False
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                text, finished = "", False
            if finished:
                return text.split(IM_END)[0].strip()
            time.sleep(RETRY_WAIT_S * (attempt + 1))
        raise ModelUnavailable(NO_MEMORY)

    def _post(self, body: dict[str, Any]) -> tuple[str, bool]:
        """The text and whether the server finished it; closing the connection stops the model."""
        request = urllib.request.Request(
            f"{self.url}/v1/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        text, finished = [], False
        with urllib.request.urlopen(request, timeout=self.timeout) as reply:
            for raw in reply:
                if self.stopped():
                    raise Stopped
                line = raw.decode("utf-8").strip()
                if not line.startswith("data:"):
                    continue
                data = line[len("data:"):].strip()
                if data == "[DONE]":
                    break
                event = json.loads(data)
                if event.get("error"):
                    return "", False
                for choice in event.get("choices") or []:
                    text.append(choice.get("text") or "")
                    finished = finished or bool(choice.get("finish_reason"))
        return "".join(text), finished


def find_omlx() -> str | None:
    return str(APP_CLI) if APP_CLI.exists() else shutil.which("omlx")


def prepare_home(home: Path, base_model: Path, adapter: Path | None) -> None:
    """Writes the private settings folder. The model files are linked, not copied."""
    for part in ("config.json", "tokenizer.json"):
        if not (base_model / part).exists():
            raise FileNotFoundError(f"Model dosyası bulunamadı: {base_model / part}")
    if adapter and not (adapter / "adapters.safetensors").exists():
        raise FileNotFoundError(f"Model eki bulunamadı: {adapter / 'adapters.safetensors'}")
    folder = home / "models" / MODEL_NAME
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    for file in base_model.iterdir():
        if file.is_file() and file.name != "tokenizer.json" and file.suffix in {".json", ".safetensors"}:
            (folder / file.name).symlink_to(file.resolve())
    (folder / "tokenizer.json").write_text(
        json.dumps(plain_tokenizer(json.loads((base_model / "tokenizer.json").read_text(encoding="utf-8"))), ensure_ascii=False),
        encoding="utf-8",
    )
    model: dict[str, Any] = {"max_context_window": CONTEXT_TOKENS, "temperature": 0.0, "is_default": True}
    if adapter:
        model["lora_adapter"] = str(adapter.resolve())
    _write(home / "model_settings.json", {"version": 4, "models": {MODEL_NAME: model}})
    # Conversations stay in memory: the disk cache would keep parts of them after the app is closed.
    _write(home / "settings.json", {
        "version": "1.0",
        "cache": {"enabled": True, "hot_cache_only": True, "hot_cache_max_size": "1GB"},
        "scheduler": {"max_concurrent_requests": 1},
        # One small model on a personal Mac: the default guard refuses prompts that still fit on 16 GB.
        "memory": {"prefill_memory_guard": True, "memory_guard_tier": "aggressive"},
        "huggingface": {"hf_cache_enabled": False},
    })


def plain_tokenizer(tokenizer: dict[str, Any]) -> dict[str, Any]:
    """The prompt already holds every marker: no extra start marker, and tool-call markers stay in the text."""
    changed = {**tokenizer, "post_processor": None}
    changed["added_tokens"] = [
        {**t, "special": False} if "tool" in t["content"] else t for t in tokenizer.get("added_tokens", [])
    ]
    return changed


def _write(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")


class OmlxServer:
    """The app's own oMLX process; it ends with the app."""

    def __init__(self, home: Path, base_model: Path, adapter: Path | None, port: int = DEFAULT_PORT) -> None:
        cli = find_omlx()
        if cli is None:
            raise ModelUnavailable("oMLX bulunamadı. https://omlx.ai adresinden kurup yeniden deneyin.")
        self.url = f"http://127.0.0.1:{port}"
        self.api_key = secrets.token_urlsafe(24)
        home.mkdir(parents=True, exist_ok=True)
        prepare_home(home, base_model, adapter)
        env = {**os.environ, "OMLX_BASE_PATH": str(home), "OMLX_API_KEY": self.api_key}  # not on the command line
        self._log = (home / "server.log").open("w", encoding="utf-8")
        self._process = subprocess.Popen(
            [cli, "serve", "--base-path", str(home), "--model-dir", str(home / "models"),
             "--host", "127.0.0.1", "--port", str(port)],
            env=env, stdout=self._log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        )
        try:
            self._wait(home)
        except BaseException:
            self.close()
            raise

    def _wait(self, home: Path) -> None:
        end = time.monotonic() + START_TIMEOUT_S
        while time.monotonic() < end:
            if self._process.poll() is not None:
                break
            request = urllib.request.Request(f"{self.url}/v1/models", headers={"Authorization": f"Bearer {self.api_key}"})
            try:
                with urllib.request.urlopen(request, timeout=5) as reply:
                    if any(m.get("id") == MODEL_NAME for m in json.load(reply).get("data", [])):
                        return
            except (OSError, ValueError):
                pass
            time.sleep(0.5)
        raise ModelUnavailable(f"oMLX başlatılamadı. Ayrıntı: {home / 'server.log'}")

    def model(self) -> OmlxModel:
        return OmlxModel(self.url, self.api_key)

    def close(self) -> None:
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self._process.kill()
        self._log.close()
