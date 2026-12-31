"""Security and MCP JSON-RPC integration tests for SandboxJail and mcp_server."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from assistant.agent import StdioMCPClient
from assistant.sandbox import SandboxEscapeError, SandboxJail, SandboxToolError, safe_calculate


class TestSandboxSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "sandbox_workspace"
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "ornek.txt").write_text("merhaba dunya\n", encoding="utf-8")
        self.jail = SandboxJail(self.root, allow_writes=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_forbidden_roots_rejected(self) -> None:
        for bad in ["/", str(Path.home()), str(Path.home() / "Downloads"), str(Path.home() / "Desktop")]:
            with self.assertRaises(SandboxEscapeError):
                SandboxJail(bad)

    def test_path_traversal_and_absolute_paths_blocked(self) -> None:
        attacks = [
            "../",
            "../../etc/passwd",
            "alt/../../secret.txt",
            "/etc/passwd",
            str(Path.home() / "Desktop"),
            "~/Downloads/test.txt",
            "bad\x00path.txt",
        ]
        for path in attacks:
            with self.assertRaises(SandboxEscapeError, msg=f"Should block: {path}"):
                self.jail.resolve_safe_path(path)

    def test_symlink_escape_blocked(self) -> None:
        outside_file = Path(self._tmp.name) / "outside_secret.txt"
        outside_file.write_text("gizli veri", encoding="utf-8")
        sym = self.root / "kacis_linki.txt"
        os.symlink(outside_file, sym)
        with self.assertRaises(SandboxEscapeError):
            self.jail.read_text_file("kacis_linki.txt")

    def test_dry_run_leaves_disk_unchanged(self) -> None:
        ro_jail = SandboxJail(self.root, allow_writes=False)
        res1 = ro_jail.execute_tool("create_folder", {"path": "yeni_klasor"})
        res2 = ro_jail.execute_tool("move_file", {"source": "ornek.txt", "destination": "yeni_klasor/ornek.txt"})
        res3 = ro_jail.execute_tool("write_note", {"path": "not.md", "content": "test"})
        self.assertTrue(res1["dry_run"])
        self.assertTrue(res2["dry_run"])
        self.assertTrue(res3["dry_run"])
        self.assertFalse((self.root / "yeni_klasor").exists())
        self.assertFalse((self.root / "not.md").exists())
        self.assertTrue((self.root / "ornek.txt").exists())

    def test_safe_calculate_blocks_code_execution(self) -> None:
        self.assertEqual(safe_calculate("(120 + 80) * 2"), 400)
        self.assertEqual(round(safe_calculate("sqrt(144) + 3.5"), 2), 15.5)
        for bad_expr in ["__import__('os').system('ls')", "open('/etc/passwd').read()", "2**999999"]:
            with self.assertRaises(SandboxToolError):
                safe_calculate(bad_expr)

    def test_mcp_stdio_end_to_end(self) -> None:
        cmd = [
            sys.executable,
            "-m",
            "assistant.mcp_server",
            "--workspace",
            str(self.root),
            "--allow-writes",
        ]
        with StdioMCPClient(cmd) as client:
            tools = client.list_tools()
            names = {t["name"] for t in tools}
            self.assertIn("list_files", names)
            self.assertIn("move_file", names)

            listed = client.call_tool("list_files", {})
            self.assertFalse(listed["isError"])
            payload = json.loads(listed["content"][0]["text"])
            self.assertEqual(payload["count"], 1)

            blocked = client.call_tool("read_text_file", {"path": "../../etc/passwd"})
            self.assertTrue(blocked["isError"])

            moved = client.call_tool("move_file", {"source": "ornek.txt", "destination": "arsiv/ornek.txt"})
            self.assertFalse(moved["isError"])
            self.assertTrue((self.root / "arsiv" / "ornek.txt").exists())


if __name__ == "__main__":
    unittest.main()
