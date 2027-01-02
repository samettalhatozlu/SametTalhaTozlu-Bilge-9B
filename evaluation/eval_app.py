"""Score the first model step on UYGULAMA40 with the app's real prompt and tools (no safety-net code of the app)."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from assistant.prompting import build_prompt, normalize_tools, parse_tool_calls  # noqa: E402
from assistant.sandbox import SANDBOX_MCP_TOOLS, safe_calculate  # noqa: E402
from assistant.scope import APP_SYSTEM_PROMPT  # noqa: E402


def norm(v: object) -> str:
    s = str(v).replace("I", "ı").replace("İ", "i").lower().strip(" .!\"'")
    return re.sub(r"^\./", "", s)


def call_ok(call: dict, want: dict) -> bool:
    if call["name"] != want["name"]:
        return False
    args = call.get("arguments") or {}
    for key, value in want["arguments"].items():
        if key == "expression":
            try:
                if abs(safe_calculate(str(args.get(key, ""))) - value) > 1e-6:
                    return False
            except (ValueError, ZeroDivisionError, TypeError):
                return False
        elif norm(args.get(key, "")) not in {norm(v) for v in (value if isinstance(value, list) else [value])}:
            return False
    if want["name"] == "list_files" and "path" not in want["arguments"] and norm(args.get("path", ".")) not in ("", "/"):
        return False
    return True


def matches(calls: list[dict], wanted: list[dict]) -> bool:
    left = list(calls)
    for want in wanted:
        hit = next((c for c in left if call_ok(c, want)), None)
        if hit is None:
            return False
        left.remove(hit)
    return not left


def native(model: str, msgs: list[dict], tools: list[dict]) -> tuple[str, list[dict]]:
    body = {"model": model, "stream": False, "messages": msgs, "tools": [{"type": "function", "function": t} for t in tools],
            "options": {"temperature": 0, "seed": 7, "num_predict": 256, "num_ctx": 4096, "repeat_penalty": 1.0}}
    if os.environ.get("EVAL_NO_THINK"):  # models that think by default answer directly, like Bilge
        body["think"] = False
    req = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        msg = json.load(resp)["message"]
    calls = [{"name": c["function"]["name"], "arguments": c["function"].get("arguments") or {}} for c in msg.get("tool_calls") or []]
    return (json.dumps(calls, ensure_ascii=False) if calls else msg.get("content", "")), calls


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ollama-model")
    ap.add_argument("--adapter")
    ap.add_argument("--ollama-native", help="another model, through its own chat template and tool format")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.ollama_native:
        model = None
    elif a.ollama_model:
        from assistant.ollama_runner import OllamaModel
        model = OllamaModel(a.ollama_model)
    else:
        from assistant.agent import AssistantModel
        model = AssistantModel(adapter_path=a.adapter)
    tools, rows = normalize_tools(SANDBOX_MCP_TOOLS), []
    for line in (ROOT / "evaluation/tests/uygulama40.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        msgs = [{"role": "system", "content": APP_SYSTEM_PROMPT}, {"role": "user", "content": d["istek"]}]
        if a.ollama_native:
            raw, calls = native(a.ollama_native, msgs, tools)
        else:
            raw = model.generate_text(build_prompt(msgs, tools=tools), max_tokens=256)
            calls = parse_tool_calls(raw)
        ok = matches(calls, d["beklenen"]) and (bool(calls) or "<tool_call>" not in raw)
        rows.append({"id": d["id"], "istek": d["istek"], "ok": ok, "raw": raw})
        print("+" if ok else "-", d["istek"], "=>", raw[:110].replace("\n", " "), flush=True)
    score = round(100 * sum(r["ok"] for r in rows) / len(rows), 1)
    Path(a.out).write_text(json.dumps({"benchmark": "uygulama40", "score": score, "n": len(rows), "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("UYGULAMA40", score)


if __name__ == "__main__":
    main()
