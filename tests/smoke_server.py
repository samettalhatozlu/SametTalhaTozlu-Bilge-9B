"""Starts the real server in an empty folder with a stand-in model and walks one approved write through the HTTP API."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import assistant.web as web  # noqa: E402

CALL = '<tool_call>\n{"name": "write_note", "arguments": {"path": "not.txt", "content": "çay, şeker"}}\n</tool_call>'


class StandInModel:
    def generate_text(self, prompt: str, *_args: object, **_kwargs: object) -> str:
        return "Yazıldı." if "<|im_start|>tool" in prompt else CALL


def main() -> None:
    home = Path.home() / "assistant_smoke"
    home.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        work = Path(tmp) / "calisma"
        work.mkdir()
        web.CHATS_DIR = Path(tmp) / "chats"
        service = web.AgentService(StandInModel(), work, allow_writes=True, model_label="stand-in", backend="test")
        server = ThreadingHTTPServer(("127.0.0.1", 0), None)  # type: ignore[arg-type]
        port = server.server_address[1]
        server.RequestHandlerClass = web.make_handler(service, port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"

        def post(path: str, body: dict) -> dict:
            req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
            return json.loads(urllib.request.urlopen(req, timeout=20).read())

        try:
            assert b'id="root"' in urllib.request.urlopen(base + "/", timeout=20).read()
            task = post("/api/chat", {"message": "not.txt oluştur, içine çay, şeker yaz", "history": []})["task_id"]
            for line in urllib.request.urlopen(f"{base}/api/tasks/{task}/events", timeout=60):
                event = json.loads(line[6:]) if line.startswith(b"data: ") else {}
                if event.get("type") == "approval_required":
                    assert not (work / "not.txt").exists(), "written before approval"
                    post(f"/api/tasks/{task}/approval", {"approval_id": event["approval_id"], "approved": True})
            assert (work / "not.txt").read_text(encoding="utf-8").strip() == "çay, şeker"
        finally:
            server.shutdown()
            server.server_close()
            service.close()
    home.rmdir()
    print("smoke test passed")


if __name__ == "__main__":
    main()
