"""Strictly confined local sandbox tools for safe agent testing."""

from __future__ import annotations

import ast
import math
import operator
import os
import re
import shutil
from pathlib import Path
from typing import Any


class SandboxEscapeError(PermissionError):
    """Raised whenever a path or operation attempts to leave the sandbox root."""


class SandboxToolError(ValueError):
    """Raised on invalid tool name, arguments, or missing file inside sandbox."""


_FORBIDDEN_ROOTS = {
    Path("/"),
    Path("/Users"),
    Path("/System"),
    Path("/Applications"),
    Path("/Library"),
    Path("/etc"),
    Path("/var"),
    Path("/tmp"),
    Path("/private"),
    Path("/private/tmp"),
    Path.home().resolve(),
    (Path.home() / "Downloads").resolve(),
    (Path.home() / "Desktop").resolve(),
    (Path.home() / "Documents").resolve(),
}

READ_ONLY_TOOLS = {
    "list_files",
    "read_text_file",
    "search_files",
    "get_workspace_summary",
    "calculate",
}

MUTATING_TOOLS = {
    "create_folder",
    "move_file",
    "write_note",
}

SANDBOX_MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_files",
        "description": "Klasördeki dosyaları ve alt klasörleri listeler.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Listelenecek goreli klasor yolu. Ana klasor icin '.' kullanin.",
                },
                "recursive": {
                    "type": "boolean",
                    "description": "Alt klasorleri de dahil etmek icin true.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "read_text_file",
        "description": "Bir metin dosyasını okur ve içeriğini getirir. Dosya okuma, özetleme ve dosya hakkındaki sorular için kullanılır.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Okunacak dosyanin goreli yolu.",
                },
                "max_chars": {
                    "type": "integer",
                    "description": "Okunacak maksimum karakter sayisi (varsayilan: 4000).",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "search_files",
        "description": "Bir kelimeyi bütün dosyaların adında ve içeriğinde arar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Aranacak metin veya anahtar kelime.",
                },
                "path": {
                    "type": "string",
                    "description": "Aramanin yapilacagi goreli klasor. Tum calisma alani icin '.' kullanin.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_workspace_summary",
        "description": "Klasördeki toplam dosya ve klasör sayısını verir.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "calculate",
        "description": "Matematiksel bir ifadeyi hesaplar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Hesaplanacak aritmetik ifade.",
                }
            },
            "required": ["expression"],
        },
    },
    {
        "name": "create_folder",
        "description": "Yeni ve boş bir klasör oluşturur.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Olusturulacak klasorun goreli yolu.",
                },
                "dry_run": {
                    "type": "boolean",
                    "description": "True ise diskte degisiklik yapmadan yalnizca onizleme doner.",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "move_file",
        "description": "Var olan bir dosyayı başka bir klasöre taşır veya adını değiştirir.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Tasinacak dosyanin goreli yolu.",
                },
                "destination": {
                    "type": "string",
                    "description": "Hedef goreli yol veya hedef klasor yolu.",
                },
                "dry_run": {
                    "type": "boolean",
                    "description": "True ise tasimayi gerceklestirmeden onizleme doner.",
                },
            },
            "required": ["source", "destination"],
        },
    },
    {
        "name": "write_note",
        "description": "Yeni bir metin dosyası oluşturur ve içine verilen metni yazar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Yazilacak dosyanin goreli yolu (or. 'ozet.md').",
                },
                "content": {
                    "type": "string",
                    "description": "Dosyaya yazilacak metin icerigi.",
                },
                "dry_run": {
                    "type": "boolean",
                    "description": "True ise yazmadan onizleme doner.",
                },
            },
            "required": ["path", "content"],
        },
    },
]

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_MATH_FUNCS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sqrt": math.sqrt,
}


def safe_calculate(expression: str) -> float | int:
    """Evaluate basic arithmetic AST safely without eval/exec."""
    if not isinstance(expression, str) or not expression.strip():
        raise SandboxToolError("expression bos olamaz.")
    if len(expression) > 200:
        raise SandboxToolError("expression cok uzun.")

    def _eval(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise SandboxToolError("Us alma siniri asildi.")
            return _BIN_OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn = _MATH_FUNCS.get(node.func.id)
            if fn is None or node.keywords:
                raise SandboxToolError(f"Izin verilmeyen fonksiyon: {node.func.id}")
            return fn(*[_eval(arg) for arg in node.args])
        raise SandboxToolError("Desteklenmeyen matematiksel ifade.")

    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError as exc:
        raise SandboxToolError(f"Gecersiz ifade: {exc}") from exc
    return _eval(tree)


def tidy_number(value: float | int) -> float | int:
    """750.0 -> 750 and 0.30000000000000004 -> 0.3, as a person would write them."""
    if isinstance(value, float) and math.isfinite(value) and abs(value) < 1e15:
        value = round(value, 10)
        return int(value) if value.is_integer() else value
    return value


_WINDOWS_DEVICE_RE = re.compile(r"(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", re.IGNORECASE)


def check_windows_names(path: str) -> None:
    """ "con.txt" opens a device and "a.txt:x" a hidden stream on Windows, although both look like ordinary names."""
    for part in re.split(r"[\\/]", path):
        if ":" in part or _WINDOWS_DEVICE_RE.fullmatch(part.rstrip(" .")):
            raise SandboxEscapeError(f"Windows'ta kullanılamayan ad reddedildi: '{path}'")


class SandboxJail:
    """Path-jailed tool executor locked strictly inside a single sandbox directory."""

    def __init__(self, root: str | Path, allow_writes: bool = False) -> None:
        raw_root = Path(root)
        resolved_root = Path(os.path.realpath(raw_root))
        if resolved_root in _FORBIDDEN_ROOTS or len(resolved_root.parts) < 3:
            raise SandboxEscapeError(
                f"Guvenlik ihlali: '{resolved_root}' kok dizini sandbox olarak kullanilamaz."
            )
        resolved_root.mkdir(parents=True, exist_ok=True)
        self.root = resolved_root
        self.allow_writes = allow_writes

    def resolve_safe_path(self, user_path: str) -> Path:
        """Resolve a user-supplied path strictly inside self.root or raise SandboxEscapeError."""
        if not isinstance(user_path, str):
            raise SandboxToolError("Yol metin (string) olmalidir.")
        if "\x00" in user_path:
            raise SandboxEscapeError("Null byte iceren yol reddedildi.")

        cleaned = user_path.strip() or "."
        if cleaned.startswith("~") or os.path.isabs(cleaned):
            raise SandboxEscapeError(
                f"Mutlak veya home (~) yolu yasaktir: '{user_path}'"
            )

        if os.name == "nt":
            check_windows_names(cleaned)
        parts = Path(cleaned).parts
        if ".." in parts:
            raise SandboxEscapeError(
                f"Ust dizine cikis ('..') yasaktir: '{user_path}'"
            )

        candidate = self.root / cleaned
        # Walk existing components to block symlinks escaping the jail.
        probe = self.root
        for part in Path(cleaned).parts:
            if part in ("", "."):
                continue
            probe = probe / part
            if probe.is_symlink():
                sym_target = Path(os.path.realpath(probe))
                if not sym_target.is_relative_to(self.root):
                    raise SandboxEscapeError(
                        f"Sandbox disina isaret eden symlink reddedildi: '{user_path}'"
                    )

        resolved = Path(os.path.realpath(candidate))
        if not resolved.is_relative_to(self.root):
            raise SandboxEscapeError(
                f"Sandbox siniri disina erisim reddedildi: '{user_path}'"
            )
        return resolved

    def _rel(self, p: Path) -> str:
        rel = p.relative_to(self.root)
        return "." if str(rel) == "." else rel.as_posix()

    def _is_dry_run(self, args: dict[str, Any]) -> bool:
        if not self.allow_writes:
            return True
        return bool(args.get("dry_run", False))

    def list_files(self, path: str = ".", recursive: bool = False) -> dict[str, Any]:
        target = self.resolve_safe_path(path)
        if not target.exists():
            raise SandboxToolError(f"Klasor bulunamadi: {path}")
        if not target.is_dir():
            raise SandboxToolError(f"Yol bir klasor degil: {path}")

        iterator = target.rglob("*") if recursive else target.iterdir()
        entries: list[dict[str, Any]] = []
        for item in sorted(iterator):
            if ".sandbox_trash" in item.parts:
                continue
            if item.is_symlink() and not Path(os.path.realpath(item)).is_relative_to(self.root):
                continue
            entries.append(
                {
                    "path": self._rel(item),
                    "type": "dir" if item.is_dir() else "file",
                    "size_bytes": item.stat().st_size if item.is_file() else 0,
                }
            )
        return {"root": ".", "path": self._rel(target), "count": len(entries), "entries": entries}

    def read_text_file(self, path: str, max_chars: int = 4000) -> dict[str, Any]:
        target = self.resolve_safe_path(path)
        if not target.exists() or not target.is_file():
            raise SandboxToolError(f"Dosya bulunamadi: {path}")
        limit = max(1, min(int(max_chars), 20000))
        content = target.read_text(encoding="utf-8", errors="replace")
        truncated = len(content) > limit
        return {
            "path": self._rel(target),
            "truncated": truncated,
            "content": content[:limit],
        }

    def search_files(self, query: str, path: str = ".") -> dict[str, Any]:
        if not isinstance(query, str) or not query.strip():
            raise SandboxToolError("Arama sorgusu bos olamaz.")
        target = self.resolve_safe_path(path)
        if not target.exists() or not target.is_dir():
            raise SandboxToolError(f"Klasor bulunamadi: {path}")

        needle = query.strip().lower()
        matches: list[dict[str, Any]] = []
        for item in sorted(target.rglob("*")):
            if ".sandbox_trash" in item.parts or not item.is_file():
                continue
            if item.is_symlink() and not Path(os.path.realpath(item)).is_relative_to(self.root):
                continue
            name_hit = needle in item.name.lower()
            line_hits: list[dict[str, Any]] = []
            try:
                text = item.read_text(encoding="utf-8", errors="replace")
                for lineno, line in enumerate(text.splitlines(), start=1):
                    if needle in line.lower():
                        line_hits.append({"line": lineno, "text": line[:160]})
                        if len(line_hits) >= 5:
                            break
            except OSError:
                pass
            if name_hit or line_hits:
                matches.append(
                    {
                        "path": self._rel(item),
                        "name_match": name_hit,
                        "content_matches": line_hits,
                    }
                )
        return {"query": query, "match_count": len(matches), "matches": matches}

    def get_workspace_summary(self) -> dict[str, Any]:
        file_count = 0
        dir_count = 0
        total_bytes = 0
        by_ext: dict[str, int] = {}
        for item in self.root.rglob("*"):
            if ".sandbox_trash" in item.parts:
                continue
            if item.is_symlink() and not Path(os.path.realpath(item)).is_relative_to(self.root):
                continue
            if item.is_dir():
                dir_count += 1
            elif item.is_file():
                file_count += 1
                total_bytes += item.stat().st_size
                ext = item.suffix.lower() or "(uzantisiz)"
                by_ext[ext] = by_ext.get(ext, 0) + 1
        return {
            "sandbox_only": True,
            "files": file_count,
            "directories": dir_count,
            "total_bytes": total_bytes,
            "extensions": dict(sorted(by_ext.items())),
        }

    def create_folder(self, path: str, dry_run: bool = False) -> dict[str, Any]:
        target = self.resolve_safe_path(path)
        if target == self.root:
            raise SandboxToolError("Kok klasor zaten mevcut.")
        if target.exists() and not target.is_dir():
            raise SandboxToolError(f"Ayni isimde bir dosya zaten mevcut: {self._rel(target)}")
        if dry_run:
            return {
                "dry_run": True,
                "action": "create_folder",
                "path": self._rel(target),
                "already_exists": target.exists(),
            }
        target.mkdir(parents=True, exist_ok=True)
        return {"dry_run": False, "created": True, "path": self._rel(target)}

    def move_file(self, source: str, destination: str, dry_run: bool = False) -> dict[str, Any]:
        src = self.resolve_safe_path(source)
        dst = self.resolve_safe_path(destination)
        if src == self.root:
            raise SandboxToolError("Kok klasor tasinamaz.")
        if not src.exists():
            raise SandboxToolError(f"Kaynak bulunamadi: {source}")
        final_dst = (dst / src.name) if dst.is_dir() else dst
        if not Path(os.path.realpath(final_dst)).is_relative_to(self.root):
            raise SandboxEscapeError("Hedef sandbox disina cikiyor.")
        if final_dst.exists():
            raise SandboxToolError(f"Hedefte zaten dosya var: {self._rel(final_dst)}")
        if dry_run:
            return {
                "dry_run": True,
                "action": "move_file",
                "source": self._rel(src),
                "destination": self._rel(final_dst),
            }
        final_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(final_dst))
        return {
            "dry_run": False,
            "moved": True,
            "source": self._rel(src),
            "destination": self._rel(final_dst),
        }

    def _backup(self, target: Path) -> None:
        """Keep the old version next to the file, so an approved overwrite never loses data."""
        n = 1
        while True:
            copy = target.with_name(f"{target.stem}.yedek{n}{target.suffix}")
            if not copy.exists() and not copy.is_symlink():
                shutil.copy2(target, copy)
                return
            n += 1

    def write_note(self, path: str, content: str, dry_run: bool = False) -> dict[str, Any]:
        target = self.resolve_safe_path(path)
        if target == self.root or target.is_dir():
            raise SandboxToolError("Gecerli bir dosya yolu belirtin.")
        if not isinstance(content, str):
            raise SandboxToolError("content metin olmalidir.")
        if len(content) > 50000:
            raise SandboxToolError("Icerik limiti (50000 karakter) asildi.")
        if dry_run:
            return {
                "dry_run": True,
                "action": "write_note",
                "path": self._rel(target),
                "chars": len(content),
            }
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != content.encode("utf-8"):
            self._backup(target)
        target.write_bytes(content.encode("utf-8"))  # not write_text: Windows would turn every \n into \r\n
        return {
            "dry_run": False,
            "written": True,
            "path": self._rel(target),
            "chars": len(content),
        }

    def execute_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Dispatch a tool call safely within the sandbox."""
        args = arguments or {}
        if not isinstance(args, dict):
            raise SandboxToolError("arguments bir JSON nesnesi olmalidir.")

        if name == "list_files":
            return self.list_files(
                path=args.get("path", "."),
                recursive=bool(args.get("recursive", False)),
            )
        if name == "read_text_file":
            if "path" not in args:
                raise SandboxToolError("'path' parametresi zorunludur.")
            return self.read_text_file(
                path=args["path"],
                max_chars=args.get("max_chars", 4000),
            )
        if name == "search_files":
            if "query" not in args:
                raise SandboxToolError("'query' parametresi zorunludur.")
            return self.search_files(
                query=args["query"],
                path=args.get("path", "."),
            )
        if name == "get_workspace_summary":
            return self.get_workspace_summary()
        if name == "calculate":
            if "expression" not in args:
                raise SandboxToolError("'expression' parametresi zorunludur.")
            return {"expression": args["expression"], "result": tidy_number(safe_calculate(args["expression"]))}
        if name == "create_folder":
            if "path" not in args:
                raise SandboxToolError("'path' parametresi zorunludur.")
            return self.create_folder(path=args["path"], dry_run=self._is_dry_run(args))
        if name == "move_file":
            if "source" not in args or "destination" not in args:
                raise SandboxToolError("'source' ve 'destination' parametreleri zorunludur.")
            return self.move_file(
                source=args["source"],
                destination=args["destination"],
                dry_run=self._is_dry_run(args),
            )
        if name == "write_note":
            if "path" not in args or "content" not in args:
                raise SandboxToolError("'path' ve 'content' parametreleri zorunludur.")
            return self.write_note(
                path=args["path"],
                content=args["content"],
                dry_run=self._is_dry_run(args),
            )
        raise SandboxToolError(f"Bilinmeyen veya izin verilmeyen arac: {name}")
