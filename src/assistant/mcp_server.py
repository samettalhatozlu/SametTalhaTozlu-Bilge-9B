"""Sandboxed MCP JSON-RPC 2.0 server over stdio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from assistant.sandbox import (
    SANDBOX_MCP_TOOLS,
    SandboxEscapeError,
    SandboxJail,
    SandboxToolError,
)

DEFAULT_WORKSPACE = Path(__file__).resolve().parents[2] / "sandbox_workspace"
PROTOCOL_VERSION = "2024-11-05"


class SandboxedMCPServer:
    """Minimal, dependency-free MCP JSON-RPC 2.0 stdio server locked to SandboxJail."""

    def __init__(self, workspace: str | Path, allow_writes: bool = False) -> None:
        self.jail = SandboxJail(workspace, allow_writes=allow_writes)

    def handle_request(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        req_id = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params") or {}

        if method == "notifications/initialized":
            return None

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {
                        "name": "assistant-sandbox-mcp",
                        "version": "0.1.0",
                    },
                },
            }

        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"tools": SANDBOX_MCP_TOOLS},
            }

        if method == "tools/call":
            name = params.get("name", "")
            arguments = params.get("arguments") or {}
            try:
                result = self.jail.execute_tool(name, arguments)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(result, ensure_ascii=False),
                            }
                        ],
                        "isError": False,
                    },
                }
            except (SandboxEscapeError, SandboxToolError, OSError) as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"HATA: {exc}"}],
                        "isError": True,
                    },
                }

        if req_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_stdio(self) -> None:
        # JSON-RPC over stdio is always UTF-8 (Windows consoles default to a legacy code page).
        for stream in (sys.stdin, sys.stdout):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                err = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                sys.stdout.write(json.dumps(err, ensure_ascii=False) + "\n")
                sys.stdout.flush()
                continue

            resp = self.handle_request(msg)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description="SametTalhaTozlu-Bilge-9B Sandboxed MCP Server")
    parser.add_argument(
        "--workspace",
        default=str(DEFAULT_WORKSPACE),
        help="Izole sandbox calisma alani yolu.",
    )
    parser.add_argument(
        "--allow-writes",
        action="store_true",
        help="Yazma/tasima araclarinin yalnizca sandbox icinde gerceklesmesine izin ver.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Tum yazma/tasima araclarini onizleme (dry-run) modunda tut (varsayilan).",
    )
    args = parser.parse_args()
    allow_writes = bool(args.allow_writes and not args.dry_run)
    server = SandboxedMCPServer(args.workspace, allow_writes=allow_writes)
    server.serve_stdio()


if __name__ == "__main__":
    main()
