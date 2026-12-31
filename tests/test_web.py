"""Web server: approval gate, rejection, host/origin checks (scripted model, temporary workspace)."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from assistant import web  # noqa: E402
from assistant.agent import NO_CHANGE_NOTE, truthful_answer  # noqa: E402


class ScriptedModel:
    """Asks to create a folder once, then answers in plain text."""

    def generate_text(self, prompt: str, max_tokens: int = 384, temp: float = 0.0) -> str:
        last_turn = prompt.rsplit("<|im_start|>user\n", 1)[-1]
        if "<|im_start|>tool" in last_turn:
            return "Tamam."
        return '<tool_call>\n{"name": "create_folder", "arguments": {"path": "yeni"}}\n</tool_call>'


class SingleThreadRunnerTest(unittest.TestCase):
    def test_load_and_generate_share_one_thread(self) -> None:
        class ThreadBound:
            def __init__(self) -> None:
                self.owner = threading.get_ident()

            def generate_text(self, prompt: str) -> str:
                return str(threading.get_ident() == self.owner)

        runner = web.SingleThreadRunner(ThreadBound)
        results: list[str] = []
        workers = [threading.Thread(target=lambda: results.append(runner.generate_text("x"))) for _ in range(3)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        self.assertEqual(results, ["True"] * 3)


class TruthfulAnswerTest(unittest.TestCase):
    def test_false_claim_gets_a_note(self) -> None:
        claim = "Klasör başarıyla oluşturuldu."
        done = {"tool": "create_folder", "arguments": {"path": "foto"}, "is_error": False, "output": json.dumps({"dry_run": False, "created": True})}
        preview = {"tool": "create_folder", "arguments": {"path": "foto"}, "is_error": False, "output": json.dumps({"dry_run": True})}
        self.assertIn(NO_CHANGE_NOTE, truthful_answer(claim, []))
        self.assertIn(NO_CHANGE_NOTE, truthful_answer(claim, [preview]))
        self.assertEqual(truthful_answer("İçinde 10 fotoğraf olan klasör oluşturuldu.", [done]), "Tamamlandı: 'foto' klasörü oluşturuldu.")
        self.assertEqual(truthful_answer("Bütçe 45.000 TL.", []), "Bütçe 45.000 TL.")


class WebApprovalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="assistant_web_test_")) / "ws"
        cls.tmp.mkdir()
        cls.service = web.AgentService(ScriptedModel(), cls.tmp, allow_writes=True, model_label="test", backend="mlx")
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(cls.service, 0))
        port = cls.httpd.server_address[1]
        cls.httpd.RequestHandlerClass = web.make_handler(cls.service, port)
        cls.base = f"http://127.0.0.1:{port}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.service.close()
        shutil.rmtree(cls.tmp.parent, ignore_errors=True)

    def _post(self, path: str, body: dict, headers: dict | None = None) -> tuple[int, dict]:
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def _run(self, approve: bool) -> list[dict]:
        status, body = self._post("/api/chat", {"message": "yeni klasör aç", "history": []})
        self.assertEqual(status, 200)
        tid = body["task_id"]
        events: list[dict] = []
        with urllib.request.urlopen(f"{self.base}/api/tasks/{tid}/events", timeout=20) as stream:
            for raw in stream:
                line = raw.decode().strip()
                if not line.startswith("data: "):
                    continue
                ev = json.loads(line[6:])
                events.append(ev)
                if ev["type"] == "approval_required":
                    s, _ = self._post(f"/api/tasks/{tid}/approval", {"approval_id": ev["approval_id"], "approved": approve})
                    self.assertEqual(s, 200)
                if ev["type"] in ("final", "error"):
                    break
        return events

    def test_reject_then_approve(self) -> None:
        events = self._run(approve=False)
        self.assertIn("approval_required", [e["type"] for e in events])
        self.assertFalse((self.tmp / "yeni").exists(), "rejected write must not touch the disk")
        self.assertEqual(events[-1]["type"], "final")
        self.assertIn("hiçbir değişiklik yapılmadı", events[-1]["text"])

        events = self._run(approve=True)
        self.assertTrue((self.tmp / "yeni").is_dir())
        self.assertEqual(events[-1]["type"], "final")

    def test_foreign_origin_rejected(self) -> None:
        status, _ = self._post("/api/chat", {"message": "x"}, headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)

    def test_closed_page_rejects_pending_approval(self) -> None:
        with mock.patch.object(web, "STREAM_PING_S", 0.1):
            _, body = self._post("/api/chat", {"message": "yeni klasör aç", "history": []})
            task = self.service.tasks[body["task_id"]]
            with urllib.request.urlopen(f"{self.base}/api/tasks/{task.id}/events", timeout=10) as stream:
                for raw in stream:
                    if b"approval_required" in raw:
                        break
            with task.cond:
                self.assertTrue(task.cond.wait_for(lambda: task.done, timeout=10), "agent must not stay blocked")
        results = [e["approved"] for e in task.events if e["type"] == "approval_result"]
        self.assertEqual(results, [False])
        self.assertTrue(self.service.busy.acquire(timeout=5))
        self.service.busy.release()

    def test_stop_ends_the_task_without_a_change(self) -> None:
        shutil.rmtree(self.tmp / "yeni", ignore_errors=True)
        _, body = self._post("/api/chat", {"message": "yeni klasör aç", "history": []})
        task = self.service.tasks[body["task_id"]]
        with task.cond:
            self.assertTrue(task.cond.wait_for(lambda: any(e["type"] == "approval_required" for e in task.events), timeout=10))
        self.assertEqual(self._post(f"/api/tasks/{task.id}/stop", {}), (200, {"ok": True}))
        with task.cond:
            self.assertTrue(task.cond.wait_for(lambda: task.done, timeout=10))
        self.assertEqual(task.events[-1]["type"], "stopped")
        self.assertFalse((self.tmp / "yeni").exists())
        self.assertTrue(self.service.busy.acquire(timeout=5))
        self.service.busy.release()
        self.assertEqual(self._post("/api/tasks/yok/stop", {})[0], 404)

    def test_chats_are_saved_listed_and_deleted(self) -> None:
        folder = self.tmp.parent / "chats"
        turns = [{"id": "t", "user": "  merhaba\n dünya ", "steps": [], "final": "Selam"}]
        with mock.patch.object(self.service, "chats", web.ChatStore(folder)):
            cid = "a" * 32
            get = lambda path: json.loads(urllib.request.urlopen(self.base + path, timeout=10).read())
            self.assertEqual(get("/api/chats"), {"chats": []})
            self.assertEqual(self._post("/api/chats", {"id": cid, "workspace": "/w", "turns": turns})[0], 200)
            (folder / "bozuk.json").write_text("{", encoding="utf-8")
            self.assertEqual([c["title"] for c in get("/api/chats")["chats"]], ["merhaba dünya"])
            self.assertEqual(get(f"/api/chats/{cid}")["turns"], turns)
            for bad in ("../../README", "A" * 32, "", None):
                self.assertEqual(self._post("/api/chats", {"id": bad, "workspace": "", "turns": turns})[0], 400)
            self.assertEqual(self._post("/api/chats", {"id": cid, "workspace": "", "turns": []})[0], 400)
            self.assertEqual(self._post(f"/api/chats/{cid}/delete", {}, headers={"Origin": "http://evil.example"})[0], 403)
            self.assertTrue((folder / f"{cid}.json").exists())
            self.assertEqual(self._post(f"/api/chats/{cid}/delete", {})[0], 200)
            self.assertFalse((folder / f"{cid}.json").exists())

    def test_overwrite_is_flagged_and_backed_up(self) -> None:
        note = self.tmp / "not.md"
        note.write_text("eski", encoding="utf-8")
        self.addCleanup(lambda: [p.unlink() for p in self.tmp.glob("not*.md")])
        self.assertTrue(self.service._overwrites("write_note", {"path": "./not.md"}))
        self.assertFalse(self.service._overwrites("write_note", {"path": "yok.md"}))
        self.assertFalse(self.service._overwrites("write_note", {"path": "../not.md"}))
        jail = web.SandboxJail(self.tmp, allow_writes=True)
        for content in ("yeni", "yeni", "daha yeni"):
            jail.write_note("not.md", content)
        self.assertEqual(note.read_text(encoding="utf-8"), "daha yeni")
        self.assertEqual((self.tmp / "not.yedek1.md").read_text(encoding="utf-8"), "eski")
        self.assertEqual((self.tmp / "not.yedek2.md").read_text(encoding="utf-8"), "yeni")
        self.assertFalse((self.tmp / "not.yedek3.md").exists(), "identical content needs no backup")

    def test_change_workspace_stays_inside_home(self) -> None:
        home = self.tmp.parent / "home"
        for d in ("Notlar", "Documents", ".gizli", "Library"):
            (home / d).mkdir(parents=True)
        (home / "Notlar" / "a.txt").write_text("merhaba", encoding="utf-8")
        (home / "kisayol").symlink_to(self.tmp, target_is_directory=True)
        home, original = home.resolve(), str(self.service.workspace)
        with mock.patch.object(Path, "home", return_value=home), \
                mock.patch.object(web, "_FORBIDDEN_ROOTS", {home, home / "Documents"}):
            with urllib.request.urlopen(self.base + "/api/folders", timeout=10) as r:
                listing = json.loads(r.read())
            self.assertEqual([f["name"] for f in listing["folders"]], ["Documents", "Notlar"])
            self.assertFalse(listing["selectable"])
            for bad in (home, home / "Documents", home / ".gizli", home / "Library", home / "kisayol", self.tmp, Path("/etc"),
                        home / "Notlar" / ".." / "..", home / "yok"):
                self.assertEqual(self._post("/api/workspace", {"path": str(bad)})[0], 400, str(bad))
            self.assertEqual(str(self.service.workspace), original)
            self.assertFalse((home / "yok").exists(), "a missing folder must not be created")
            with mock.patch.object(web, "MAX_WORKSPACE_ITEMS", 0):
                self.assertEqual(self._post("/api/workspace", {"path": str(home / "Notlar")})[0], 400)
            self.service.busy.acquire()
            self.assertEqual(self._post("/api/workspace", {"path": str(home / "Notlar")})[0], 409)
            self.service.busy.release()
            status, _ = self._post("/api/workspace", {"path": str(home / "Notlar")}, headers={"Origin": "http://evil.example"})
            self.assertEqual(status, 403)
            try:
                status, info = self._post("/api/workspace", {"path": str(home / "Notlar")})
                self.assertEqual((status, info["workspace"]), (200, str(home / "Notlar")))
                self.assertEqual([e["path"] for e in self.service.files()["entries"]], ["a.txt"])
                self._run(approve=True)
                self.assertTrue((home / "Notlar" / "yeni").is_dir(), "writes must go to the chosen folder")
            finally:
                with mock.patch.object(web, "selectable_folder", side_effect=Path):
                    self.service.change_workspace(original)


if __name__ == "__main__":
    unittest.main()
