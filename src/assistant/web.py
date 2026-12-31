"""Local web app for the Turkish assistant: chat UI with Onayla/Reddet approval for every write.

Run:
    PYTHONPATH=src python -m assistant.web --model build/models/bilge-v7/mlx             # macOS (MLX)
    PYTHONPATH=src python -m assistant.web --backend ollama --ollama-model samettalhatozlu-bilge-9b  # Windows/Linux/macOS

Then open http://127.0.0.1:8765. The server listens on 127.0.0.1 only, uses no third-party
Python packages, and the agent can only touch files inside the sandbox workspace.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import signal
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from assistant import ATTRIBUTION_TEXT, __version__
from assistant.agent import DEFAULT_BASE_MODEL, DEFAULT_WORKSPACE, StdioMCPClient, run_agent_task
from assistant.chats import ChatStore
from assistant.ollama_runner import ModelUnavailable, Stopped
from assistant.sandbox import _FORBIDDEN_ROOTS, MUTATING_TOOLS, SandboxJail

UI_DIST = Path(__file__).resolve().parents[2] / "ui" / "dist"
APPROVAL_TIMEOUT_S = 600
MAX_BODY = 64 * 1024
STREAM_PING_S = 3  # also how soon a closed page is noticed
MAX_CHAT_BODY = 4 * 1024 * 1024  # a whole saved conversation
CHATS_DIR = Path(__file__).resolve().parents[2] / "chats"
MAX_HISTORY = 12
MAX_WORKSPACE_ITEMS = 2000  # larger folders are refused: the model cannot handle such listings


class FolderError(ValueError):
    """A folder that cannot be shown or selected; the message is for the user."""


def _checked_folder(path: str | None) -> Path:
    """Resolve symlinks and allow only visible folders inside the user's home folder."""
    home = Path.home().resolve()
    target = Path(path).resolve() if path else home
    if not target.is_relative_to(home):
        raise FolderError("Yalnızca kendi kullanıcı klasörünüzün içinden seçebilirsiniz.")
    rel = target.relative_to(home).parts
    if any(p.startswith(".") for p in rel) or (rel and rel[0] in ("Library", "AppData")):
        raise FolderError("Gizli klasörler ve sistem klasörleri seçilemez.")
    if not target.is_dir():
        raise FolderError("Klasör bulunamadı.")
    return target


def browse_folder(path: str | None) -> dict[str, Any]:
    """Subfolder names for the folder picker; never file names or contents."""
    home, target = Path.home().resolve(), _checked_folder(path)
    folders = []
    try:
        for item in sorted(target.iterdir(), key=lambda p: p.name.casefold()):
            try:
                _checked_folder(str(item))
            except (FolderError, OSError):
                continue
            if not item.is_symlink():
                folders.append({"name": item.name, "path": str(item)})
    except PermissionError:
        raise FolderError("Bu klasörü okuma izni yok.") from None
    reason = "Bu klasör çok geniş; içinden bir alt klasör seçin." if target in _FORBIDDEN_ROOTS else None
    return {
        "path": str(target),
        "name": "Ana klasör" if target == home else target.name,
        "parent": None if target == home else str(target.parent),
        "selectable": reason is None,
        "reason": reason,
        "folders": folders,
    }


def selectable_folder(path: str) -> Path:
    target = _checked_folder(path)
    if target in _FORBIDDEN_ROOTS:
        raise FolderError("Bu klasör çok geniş; içinden bir alt klasör seçin.")
    count = 0
    for _, dirs, files in os.walk(target):
        count += len(dirs) + len(files)
        if count > MAX_WORKSPACE_ITEMS:
            raise FolderError(f"Bu klasörde {MAX_WORKSPACE_ITEMS} öğeden fazlası var. Daha küçük bir klasör seçin.")
    return target


class Task:
    """One user message being processed by the agent; holds its event log and approval state."""

    def __init__(self) -> None:
        self.id = uuid.uuid4().hex
        self.events: list[dict[str, Any]] = []
        self.cond = threading.Condition()
        self.done = False
        self.stopped = False
        self._decision: bool | None = None
        self._pending: str | None = None

    def emit(self, event: dict[str, Any]) -> None:
        with self.cond:
            event = {**event, "seq": len(self.events), "ts": time.time()}
            self.events.append(event)
            if event["type"] in ("final", "error", "stopped"):
                self.done = True
            self.cond.notify_all()
        if self.stopped and not self.done:
            raise Stopped  # tool_call events come before the tool runs, so nothing new starts after a stop

    def wait_for_approval(self, name: str, args: dict[str, Any], overwrites: bool = False) -> bool:
        approval_id = uuid.uuid4().hex
        with self.cond:
            self._pending, self._decision = approval_id, None
        self.emit({"type": "approval_required", "approval_id": approval_id, "name": name, "arguments": args,
                   "overwrites": overwrites})
        with self.cond:
            self.cond.wait_for(lambda: self._decision is not None, timeout=APPROVAL_TIMEOUT_S)
            ok = bool(self._decision)
            self._pending = None
        self.emit({"type": "approval_result", "approval_id": approval_id, "approved": ok})
        return ok

    def stop(self) -> None:
        self.stopped = True
        self.abandon()

    def abandon(self) -> None:
        """The page showing this task is gone: count a pending approval as "no" instead of blocking the agent."""
        with self.cond:
            if self._pending and self._decision is None:
                self._decision = False
                self.cond.notify_all()

    def decide(self, approval_id: str, approved: bool) -> bool:
        with self.cond:
            if self._pending != approval_id or self._decision is not None:
                return False
            self._decision = approved
            self.cond.notify_all()
            return True


class SingleThreadRunner:
    """Loads and runs a model on one dedicated thread (MLX streams only work on the thread that created them)."""

    def __init__(self, factory: Callable[[], Any]) -> None:
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="model")
        self._model = self._pool.submit(factory).result()

    @property
    def stopped(self) -> Callable[[], bool]:
        return self._model.stopped

    @stopped.setter
    def stopped(self, check: Callable[[], bool]) -> None:
        self._model.stopped = check

    def generate_text(self, *args: Any, **kwargs: Any) -> str:
        return self._pool.submit(self._model.generate_text, *args, **kwargs).result()


class AgentService:
    def __init__(self, runner: Any, workspace: Path, allow_writes: bool, model_label: str, backend: str) -> None:
        self.runner = runner
        self.workspace = workspace
        self.allow_writes = allow_writes
        self.model_label = model_label
        self.backend = backend
        self.tasks: dict[str, Task] = {}
        self.chats = ChatStore(CHATS_DIR)
        self.busy = threading.Lock()
        self.mcp = self._open_tools(workspace)
        self.jail = SandboxJail(workspace, allow_writes=False)  # read-only view for the file panel

    def _open_tools(self, workspace: Path) -> StdioMCPClient:
        cmd = [sys.executable, "-m", "assistant.mcp_server", "--workspace", str(workspace)]
        if self.allow_writes:
            cmd.append("--allow-writes")
        return StdioMCPClient(cmd).__enter__()

    def change_workspace(self, path: str) -> None:
        """Switch to another folder. The old tool process stays in use if the new one cannot start."""
        target = selectable_folder(path)
        if not self.busy.acquire(blocking=False):
            raise RuntimeError("Ajan şu anda bir isteği işliyor; bitince tekrar deneyin.")
        try:
            jail = SandboxJail(target, allow_writes=False)
            new, old = self._open_tools(target), self.mcp
            self.workspace, self.jail, self.mcp = target, jail, new
            old.__exit__(None, None, None)
        finally:
            self.busy.release()

    def close(self) -> None:
        self.mcp.__exit__(None, None, None)

    def info(self) -> dict[str, Any]:
        return {
            "name": "SametTalhaTozlu-Bilge-9B",
            "version": __version__,
            "attribution": ATTRIBUTION_TEXT,
            "backend": self.backend,
            "model": self.model_label,
            "workspace": str(self.workspace),
            "writes_enabled": self.allow_writes,
            "mutating_tools": sorted(MUTATING_TOOLS),
            "busy": self.busy.locked(),
        }

    def files(self) -> dict[str, Any]:
        return self.jail.list_files(".", recursive=True)

    def _overwrites(self, name: str, args: dict[str, Any]) -> bool:
        """True if an approved write would replace an existing file; decided from the disk, not the browser's list."""
        try:
            return name == "write_note" and self.jail.resolve_safe_path(str(args.get("path", ""))).is_file()
        except (OSError, ValueError):
            return False  # the tool itself refuses such a path

    def start(self, message: str, history: list[dict[str, Any]], online: bool = False) -> Task:
        if not self.busy.acquire(blocking=False):
            raise RuntimeError("Ajan şu anda başka bir isteği işliyor.")
        task = Task()
        self.tasks[task.id] = task
        if len(self.tasks) > 50:
            for old in list(self.tasks)[:-50]:
                self.tasks.pop(old, None)

        self.runner.stopped = lambda: task.stopped

        def work() -> None:
            try:
                run_agent_task(
                    message,
                    self.runner,
                    self.mcp,
                    dry_run=not self.allow_writes,
                    verbose=False,
                    approve=lambda name, args: task.wait_for_approval(name, args, self._overwrites(name, args)),
                    on_event=task.emit,
                    history=history[-MAX_HISTORY:],
                    online=online,
                )
                if not task.done:
                    task.emit({"type": "final", "text": ""})
            except Stopped:
                task.emit({"type": "stopped"})
            except Exception as exc:  # surfaced to the UI, never swallowed
                known = isinstance(exc, ModelUnavailable)
                task.emit({"type": "error", "message": str(exc) if known else f"{type(exc).__name__}: {exc}"})
            finally:
                self.busy.release()

        threading.Thread(target=work, daemon=True).start()
        return task


def make_handler(service: AgentService, port: int) -> type[BaseHTTPRequestHandler]:
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        server_version = f"bilge-9b-yerel-uygulama/{__version__}"

        def log_message(self, fmt: str, *args: Any) -> None:  # keep the console quiet
            return

        # ---------------------------------------------------------------- helpers
        def _send_json(self, obj: Any, status: int = 200) -> None:
            data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _host_ok(self) -> bool:
            # Blocks DNS-rebinding: only requests addressed to this local server are served.
            return self.headers.get("Host", "") in allowed_hosts

        def _origin_ok(self) -> bool:
            origin = self.headers.get("Origin")
            return origin is None or urlparse(origin).netloc in allowed_hosts

        def _read_json(self, limit: int = MAX_BODY) -> dict[str, Any] | None:
            if "application/json" not in self.headers.get("Content-Type", ""):
                return None
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > limit:
                return None
            try:
                body = json.loads(self.rfile.read(n))
            except (ValueError, UnicodeDecodeError):
                return None
            return body if isinstance(body, dict) else None

        # ---------------------------------------------------------------- routes
        def do_GET(self) -> None:
            if not self._host_ok():
                return self._send_json({"error": "forbidden host"}, HTTPStatus.FORBIDDEN)
            url = urlparse(self.path)
            path = url.path
            if path == "/api/folders":
                try:
                    return self._send_json(browse_folder(parse_qs(url.query).get("path", [None])[0]))
                except (FolderError, OSError, ValueError) as exc:
                    return self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            if path == "/api/info":
                return self._send_json(service.info())
            if path == "/api/chats":
                return self._send_json({"chats": service.chats.list()})
            if path.startswith("/api/chats/"):
                try:
                    return self._send_json(service.chats.get(path.split("/")[3]))
                except (OSError, ValueError):
                    return self._send_json({"error": "Bu sohbet bulunamadı."}, HTTPStatus.NOT_FOUND)
            if path == "/api/files":
                return self._send_json(service.files())
            if path.startswith("/api/tasks/") and path.endswith("/events"):
                return self._stream(path.split("/")[3])
            if path.startswith("/api/"):
                return self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return self._static(path)

        def do_POST(self) -> None:
            if not (self._host_ok() and self._origin_ok()):
                return self._send_json({"error": "forbidden"}, HTTPStatus.FORBIDDEN)
            path = urlparse(self.path).path
            body = self._read_json(MAX_CHAT_BODY if path == "/api/chats" else MAX_BODY)
            if body is None:
                return self._send_json({"error": "JSON gövde bekleniyor"}, HTTPStatus.BAD_REQUEST)
            if path == "/api/chat":
                msg = body.get("message")
                hist = body.get("history") or []
                if not isinstance(msg, str) or not msg.strip() or len(msg) > 4000 or not isinstance(hist, list):
                    return self._send_json({"error": "geçersiz mesaj"}, HTTPStatus.BAD_REQUEST)
                try:
                    task = service.start(msg.strip(), hist, online=body.get("online") is True)
                except RuntimeError as exc:
                    return self._send_json({"error": str(exc)}, HTTPStatus.CONFLICT)
                return self._send_json({"task_id": task.id})
            if path == "/api/chats" or (path.startswith("/api/chats/") and path.endswith("/delete")):
                try:
                    if path == "/api/chats":
                        turns = body.get("turns")
                        service.chats.save(body.get("id"), str(body.get("workspace") or ""), turns if isinstance(turns, list) else [])
                    else:
                        service.chats.delete(path.split("/")[3])
                except ValueError as exc:
                    return self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                except OSError:
                    return self._send_json({"error": "Sohbet diske yazılamadı."}, HTTPStatus.INTERNAL_SERVER_ERROR)
                return self._send_json({"ok": True})
            if path == "/api/workspace":
                if not isinstance(body.get("path"), str) or not body["path"]:
                    return self._send_json({"error": "geçersiz klasör"}, HTTPStatus.BAD_REQUEST)
                try:
                    service.change_workspace(body["path"])
                except RuntimeError as exc:
                    return self._send_json({"error": str(exc)}, HTTPStatus.CONFLICT)
                except (OSError, ValueError) as exc:
                    return self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return self._send_json(service.info())
            if path.startswith("/api/tasks/") and path.endswith("/approval"):
                task = service.tasks.get(path.split("/")[3])
                if task is None:
                    return self._send_json({"error": "görev bulunamadı"}, HTTPStatus.NOT_FOUND)
                ok = task.decide(str(body.get("approval_id")), body.get("approved") is True)
                return self._send_json({"ok": ok}, HTTPStatus.OK if ok else HTTPStatus.CONFLICT)
            if path.startswith("/api/tasks/") and path.endswith("/stop"):
                task = service.tasks.get(path.split("/")[3])
                if task is None:
                    return self._send_json({"error": "görev bulunamadı"}, HTTPStatus.NOT_FOUND)
                task.stop()
                return self._send_json({"ok": True})
            return self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

        def _stream(self, task_id: str) -> None:
            task = service.tasks.get(task_id)
            if task is None:
                return self._send_json({"error": "görev bulunamadı"}, HTTPStatus.NOT_FOUND)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            sent = 0
            try:
                while True:
                    with task.cond:
                        task.cond.wait_for(lambda: len(task.events) > sent or task.done, timeout=STREAM_PING_S)
                        new = task.events[sent:]
                        finished = task.done
                    if not new:
                        self.wfile.write(b": keep-alive\n\n")
                    for ev in new:
                        self.wfile.write(f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    sent += len(new)
                    if finished and sent == len(task.events):
                        return
            except ConnectionError:  # Windows reports a closed page as ConnectionAbortedError
                task.abandon()

        def _static(self, path: str) -> None:
            if not UI_DIST.exists():
                msg = "Arayüz derlenmemiş. 'cd ui && npm install && npm run build' çalıştırın."
                return self._send_json({"error": msg}, HTTPStatus.SERVICE_UNAVAILABLE)
            rel = path.lstrip("/") or "index.html"
            target = (UI_DIST / rel).resolve()
            if not target.is_relative_to(UI_DIST.resolve()) or not target.is_file():
                target = UI_DIST / "index.html"  # single-page app fallback
            data = target.read_bytes()
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(data)

    return Handler


def main() -> None:
    ap = argparse.ArgumentParser(description="Türkçe Sohbet Asistanı, yerel web arayüzü")
    ap.add_argument("--backend", choices=["omlx", "mlx", "ollama"], default="mlx",
                    help="omlx: Apple Silicon Mac; ollama: Windows ve Linux; mlx: geliştirme")
    ap.add_argument("--model", default=DEFAULT_BASE_MODEL, help="MLX taban model yolu")
    ap.add_argument("--adapter", default=None, help="MLX LoRA adaptör klasörü")
    ap.add_argument("--ollama-model", default="samettalhatozlu-bilge-9b", help="Ollama model adı")
    ap.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    ap.add_argument("--omlx-home", default=str(Path.home() / ".assistant" / "omlx"), help="Uygulamanın kendi oMLX ayar klasörü")
    ap.add_argument("--omlx-port", type=int, default=8766)
    ap.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))
    ap.add_argument("--read-only", action="store_true", help="Yazma araçlarını tamamen kapat (yalnızca önizleme)")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--open", action="store_true", help="Tarayıcıda arayüzü otomatik aç")
    args = ap.parse_args()

    def leave(*_: Any) -> None:
        raise SystemExit(0)

    # Closing the terminal window must also end the model server, or it keeps gigabytes of memory.
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), leave)

    engine: Any = None
    if args.backend == "omlx":
        from assistant.omlx_runner import OmlxServer

        print("Model hazırlanıyor (oMLX)...", flush=True)
        try:
            engine = OmlxServer(Path(args.omlx_home), Path(args.model), Path(args.adapter) if args.adapter else None, args.omlx_port)
        except (ModelUnavailable, FileNotFoundError) as exc:
            raise SystemExit(str(exc)) from None
        runner: Any = engine.model()
        label = "SametTalhaTozlu-Bilge-9B (oMLX)" if not args.adapter and Path(args.model).name == "mlx" else f"omlx:{Path(args.model).name}" + (f" + {args.adapter}" if args.adapter else "")
    elif args.backend == "mlx":
        from assistant.agent import AssistantModel

        print("Model yükleniyor (MLX)...", flush=True)
        runner = SingleThreadRunner(lambda: AssistantModel(model_path=args.model, adapter_path=args.adapter))
        label = f"{Path(args.model).name} + {args.adapter}" if args.adapter else Path(args.model).name
    else:
        from assistant.ollama_runner import OllamaModel

        runner = OllamaModel(args.ollama_model, url=args.ollama_url)
        label = f"ollama:{args.ollama_model}"

    workspace = Path(args.workspace).resolve()
    service = AgentService(runner, workspace, allow_writes=not args.read_only, model_label=label, backend=args.backend)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(service, args.port))
    print(ATTRIBUTION_TEXT)
    print(f"Çalışma klasörü: {workspace}")
    print(f"Arayüz: http://127.0.0.1:{args.port}  (kapatmak için Ctrl+C)", flush=True)
    if args.open:
        import webbrowser

        threading.Timer(0.8, webbrowser.open, args=(f"http://127.0.0.1:{args.port}",)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        service.close()
        if engine:
            engine.close()


if __name__ == "__main__":
    main()
