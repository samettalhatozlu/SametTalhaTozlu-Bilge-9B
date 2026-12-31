"""Local MLX inference & MCP client loop for SametTalhaTozlu-Bilge-9B.

Built with Bilge / Bilge ile gelistirilmistir (https://bilge.gov.tr/license).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from assistant import ATTRIBUTION_TEXT
from assistant import grounded
from assistant import online as web, safety, verified
from assistant.ollama_runner import Stopped
from assistant.prompting import IM_END, build_prompt, normalize_tools, parse_tool_calls
from assistant.sandbox import MUTATING_TOOLS
from assistant.corrections import CannotPropose, correct, reader
from assistant.scope import (
    REMINDER_START,
    APP_SYSTEM_PROMPT,
    CHAT_SYSTEM_PROMPT,
    LOOK_IT_UP,
    NOT_UNDERSTOOD,
    about_files,
    after_limit,
    file_in_question,
    fixed_answer,
    last_file,
    gave_up,
    is_excuse,
    is_stuck,
    names_not_counts,
    recent,
    safe_first_call,
    unasked_write,
    unfinished_step,
    with_content,
)

# MLX 4-bit copy of BILGEM-AI/Bilge-9B-base; override with the ASSISTANT_MODEL environment variable.
DEFAULT_BASE_MODEL = os.environ.get("ASSISTANT_MODEL", str(Path.home() / "models" / "bilge-9b-mlx-4bit"))
DEFAULT_WORKSPACE = Path(__file__).resolve().parents[2] / "sandbox_workspace"


MAX_TOKENS = 800  # enough for a letter or a short plan


class StdioMCPClient:
    """Lightweight JSON-RPC 2.0 MCP client communicating over subprocess stdio."""

    def __init__(self, server_cmd: list[str], cwd: str | Path | None = None) -> None:
        self._cmd = server_cmd
        self._cwd = str(cwd) if cwd else None
        self._proc: subprocess.Popen[str] | None = None
        self._req_id = 0

    def __enter__(self) -> "StdioMCPClient":
        env = os.environ.copy()
        src_dir = str(Path(__file__).resolve().parents[1])
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{existing_pp}" if existing_pp else src_dir
        env["PYTHONIOENCODING"] = "utf-8"

        self._proc = subprocess.Popen(
            self._cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            cwd=self._cwd,
            env=env,
        )
        self._call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}})
        self._notify("notifications/initialized", {})
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._proc is not None:
            for stream in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
            if self._proc.poll() is None:
                self._proc.terminate()
            self._proc.wait(timeout=5)

    def _notify(self, method: str, params: dict[str, Any]) -> None:
        assert self._proc and self._proc.stdin
        payload = {"jsonrpc": "2.0", "method": method, "params": params}
        self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()

    def _call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        assert self._proc and self._proc.stdin and self._proc.stdout
        self._req_id += 1
        req_id = self._req_id
        payload = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
        self._proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            stderr = self._proc.stderr.read() if self._proc.stderr else ""
            raise RuntimeError(f"MCP sunucusu beklenmedik sekilde kapandi: {stderr}")
        resp = json.loads(line)
        if "error" in resp:
            raise RuntimeError(f"MCP RPC hatasi: {resp['error']}")
        return resp.get("result", {})

    def list_tools(self) -> list[dict[str, Any]]:
        return self._call("tools/list", {}).get("tools", [])

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self._call("tools/call", {"name": name, "arguments": arguments})


class AssistantModel:
    """Thin MLX-LM wrapper for Bilge-9B / SametTalhaTozlu-Bilge-9B deterministic generation."""

    def __init__(
        self,
        model_path: str = DEFAULT_BASE_MODEL,
        adapter_path: str | None = None,
    ) -> None:
        from mlx_lm import load

        self.model, self.tokenizer = load(model_path, adapter_path=adapter_path)

    stopped: Callable[[], bool] = staticmethod(lambda: False)  # asked after every token

    def generate_text(
        self,
        prompt: str,
        max_tokens: int = 384,
        temp: float = 0.0,
    ) -> str:
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        sampler = make_sampler(temp=temp)
        out = ""
        for part in stream_generate(self.model, self.tokenizer, prompt=prompt, max_tokens=max_tokens, sampler=sampler):
            if self.stopped():
                raise Stopped
            out += part.text
        return out.split(IM_END)[0].strip()


CHANGE_CLAIM_RE = re.compile(
    r"(oluşturuldu|oluşturdum|taşındı|taşıdım|kaydedildi|kaydettim|yazıldı|yazdım|silindi|sildim|eklendi|ekledim|değiştirildi|değiştirdim|gönderildi|gönderdim)",
    re.IGNORECASE,
)
FILE_WORD_RE = re.compile(r"dosya|klasör|\bnot(?:u|unuz|un)?\b|\.(?:txt|md|csv|json|log)\b", re.IGNORECASE)
NO_CHANGE_NOTE = "(Not: Bu istekte dosyalarda hiçbir değişiklik yapılmadı.)"


def applied_changes(trace: list[dict[str, Any]]) -> list[str]:
    """Plain descriptions of what really changed in the workspace in this request."""
    done = []
    for t in trace:
        if t["tool"] not in MUTATING_TOOLS or t.get("approved") is False or t.get("is_error"):
            continue
        try:
            out = json.loads(t.get("output") or "")
        except json.JSONDecodeError:
            continue
        if isinstance(out, dict) and out.get("dry_run") is False:
            args = t["arguments"]
            if t["tool"] == "create_folder":
                done.append(f"'{args.get('path')}' klasörü oluşturuldu")
            elif t["tool"] == "move_file":
                done.append(f"'{args.get('source')}' → '{args.get('destination')}' taşındı")
            elif t["tool"] == "write_note":
                done.append(f"'{args.get('path')}' dosyası yazıldı")
            else:
                done.append(f"{t['tool']} uygulandı")
    return done


def truthful_answer(text: str, trace: list[dict[str, Any]]) -> str:
    """The model may claim a change that never ran, or embellish one that did ("klasörde 10 fotoğraf var").
    What happened on disk is therefore stated by code, not by the model."""
    changes = applied_changes(trace)
    if changes:
        text = "" if text == NOT_UNDERSTOOD else text
        summary = "Tamamlandı: " + "; ".join(changes) + "."
        only_changes = all(t["tool"] in MUTATING_TOOLS for t in trace)
        return summary if only_changes or not text or REMINDER_START in text else f"{text}\n\n{summary}"
    failed = [t for t in trace if t["tool"] in MUTATING_TOOLS and t.get("is_error")]
    if failed:
        args = failed[-1]["arguments"]
        what = args.get("source") or args.get("path") or ""
        return f"İşlem yapılamadı: “{what}” bulunamadı ya da hedefte aynı adlı bir dosya var. Dosyalarda hiçbir değişiklik yapılmadı."
    if REMINDER_START in text:
        return NOT_UNDERSTOOD
    if CHANGE_CLAIM_RE.search(text) and FILE_WORD_RE.search(text):
        return f"{text}\n\n{NO_CHANGE_NOTE}"
    return text


def run_agent_task(
    user_query: str,
    model_runner: AssistantModel,
    mcp_client: StdioMCPClient,
    max_steps: int = 6,
    dry_run: bool = True,
    auto_approve_sandbox: bool = False,
    verbose: bool = True,
    approve: Callable[[str, dict[str, Any]], bool] | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    history: list[dict[str, Any]] | None = None,
    online: bool = False,
) -> dict[str, Any]:
    """Execute a multi-step MCP tool-use loop with human-in-the-loop safety gate.

    approve:  called for every mutating tool when writes are enabled; return True to run it.
              Defaults to a terminal [e/H] prompt.
    on_event: receives progress events (tool_call, tool_result, final) for UIs.
    online:   the user switched internet look-ups on for this message (see assistant.online).
    history:  earlier user/assistant turns of the same conversation (plain text only).
    """
    emit = on_event or (lambda _e: None)
    raw_tools = mcp_client.list_tools()
    norm_tools = normalize_tools(raw_tools)
    messages: list[dict[str, Any]] = [
        {"role": m["role"], "content": m["content"]}
        for m in (history or [])
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)
    ]
    previous = [m["content"] for m in messages if m["role"] == "user"]
    messages = recent(web.scrub(messages))
    earlier = list(messages)
    messages.insert(0, {"role": "system", "content": APP_SYSTEM_PROMPT})
    messages.append({"role": "user", "content": user_query})
    trace: list[dict[str, Any]] = []
    seen_calls: set[tuple[str, str]] = set()

    def finish(text: str, steps: int, checked: bool = False, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        if not checked and not trace and verified.wrong_identity(text, user_query):
            text, checked = verified.MAKER, True
        answer = text if checked else grounded.answer(user_query, trace) or truthful_answer(grounded.cited(user_query, with_content(text, user_query, trace), trace), trace)
        messages.append({"role": "assistant", "content": answer})
        emit({"type": "final", "text": answer, **(extra or {})})
        return {"final_answer": answer, "steps": steps, "trace": trace, "messages": messages}

    def plain(text: str) -> str:
        """A tool call that was only written out is no answer for the user."""
        return NOT_UNDERSTOOD if "<tool_call>" in text else text

    def answer_without_tools() -> str:
        """Writing, explaining and planning need no tool: ask again as a plain assistant, then once more differently."""
        request = {"role": "user", "content": user_query}
        nudge = {"role": "user", "content": f"Aşağıdaki isteği şimdi eksiksiz yerine getir, soru sorma.\n\nİstek: {user_query}"}
        for last, temp in ((request, 0.0), (nudge, 0.3), (nudge, 0.7)):
            chat = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}, *earlier, last]
            text = model_runner.generate_text(build_prompt(chat, tools=None), max_tokens=MAX_TOKENS, temp=temp)
            if "<tool_call>" not in text and not (is_stuck(text, user_query, earlier) or is_excuse(text, user_query)):
                return text
        return NOT_UNDERSTOOD

    def read_page(instructions: str, text: str) -> str:
        """The only call that sees text from the internet: no tools, no history, and its reply goes to the user only."""
        chat = [{"role": "system", "content": instructions}, {"role": "user", "content": text}]
        return model_runner.generate_text(build_prompt(chat, tools=None), max_tokens=120, temp=0.0)

    def from_web(found: dict[str, Any], steps: int) -> dict[str, Any]:
        if "asked" in found:
            asked = {"name": "internet", "arguments": {"aranan": found["asked"]}}
            emit({"type": "tool_call", "step": 1, **asked, "needs_approval": False, "dry_run": False})
            emit({"type": "tool_result", "step": 1, "name": "internet", "cancelled": False, "is_error": False, "output": ""})
        return finish(found["text"], steps, checked=True, extra={k: found[k] for k in ("source", "links") if k in found})

    def second_opinion(first: str) -> str:
        """Asks once more without the tool instructions; a second "I do not know" is taken as the honest answer."""
        chat = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}, *earlier, {"role": "user", "content": user_query}]
        text = model_runner.generate_text(build_prompt(chat, tools=None), max_tokens=MAX_TOKENS, temp=0.0)
        if "<tool_call>" in text or is_stuck(text, user_query, earlier) or is_excuse(text, user_query) or gave_up(text, user_query):
            return first
        return text

    if not about_files(user_query):
        if reply := safety.refuse(user_query) or verified.answer(user_query):
            return finish(reply, 0, checked=True)
        if safety.needs_source(user_query, previous) and not last_file(previous) and not web.is_live(user_query):
            # faith, history, politics and people: a quotation or nothing, never the model's memory
            if not online:
                return finish(safety.FROM_SOURCE, 0, checked=True)
            try:
                quote = web.quote_for(user_query)
            except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
                return finish(safety.BUSY if getattr(exc, "code", None) == 429 else safety.NO_SOURCE, 0, checked=True)
            return from_web(quote, 0) if quote else finish(safety.NO_SOURCE, 0, checked=True)

    if online and not about_files(user_query) and (found := web.answer(user_query, previous, read_page)):
        return from_web(found, 0)

    if (fixed := fixed_answer(user_query)) is not None:
        return finish(fixed, 0, checked=True)

    reminders = 0
    for step in range(1, max_steps + 1):
        prompt = build_prompt(messages, tools=norm_tools, add_generation_prompt=True)
        raw_out = model_runner.generate_text(prompt, max_tokens=MAX_TOKENS, temp=0.0)
        calls = parse_tool_calls(raw_out)

        dropped = [c for c in calls if unasked_write(user_query, c)]
        calls = [names_not_counts(user_query, c) for c in calls if c not in dropped]
        try:
            calls = correct(user_query, calls, trace, reader(mcp_client.call_tool), previous)
        except CannotPropose as exc:
            return finish(str(exc), step, checked=True)
        if not trace and calls and all(c["name"] == "calculate" for c in calls) and (call := file_in_question(user_query, "", previous)):
            known = set(re.findall(r"\d+", " ".join([user_query, *(m["content"] for m in earlier)])))
            if set(re.findall(r"\d+", " ".join(str(c["arguments"].get("expression", "")) for c in calls))) - known - {"100"}:
                calls = [call]  # a sum of numbers that nobody mentioned: read them from the file first
        if not calls and not trace and (call := safe_first_call(user_query)):
            calls = [call]  # reading is always safe; better than an answer that never looked at the file
        if not calls and not trace and (call := file_in_question(user_query, raw_out, previous)):
            calls = [call]
        if not calls and reminders < 2 and (reminder := unfinished_step(user_query, trace)):
            reminders += 1
            messages.append({"role": "user", "content": reminder})
            continue
        if not calls:
            if trace:
                return finish(NOT_UNDERSTOOD if dropped or "<tool_call>" in raw_out else raw_out, step)
            if limit := after_limit(raw_out, user_query, earlier):
                return finish(limit, step, checked=True)
            if dropped or "<tool_call>" in raw_out or is_stuck(raw_out, user_query, earlier) or is_excuse(raw_out, user_query):
                return finish(answer_without_tools(), step)
            if gave_up(raw_out, user_query):
                if online and (found := web.look_up(user_query, read_page)):
                    return from_web(found, step)
                text = second_opinion(raw_out)
                hint = f"\n\n{LOOK_IT_UP}" if not online and gave_up(text, user_query) else ""
                return finish(text + hint, step)
            return finish(raw_out, step)

        # Deduplicate repeated calls within and across steps to prevent infinite tool loops.
        unique_calls: list[dict[str, Any]] = []
        for call in calls:
            name = call["name"]
            args = dict(call.get("arguments") or {})
            sig = (name, json.dumps(args, sort_keys=True, ensure_ascii=False))
            if sig in seen_calls:
                continue
            seen_calls.add(sig)
            unique_calls.append({"name": name, "arguments": args})

        if not unique_calls:
            # All emitted calls already ran; synthesize final Turkish answer without tools.
            synth_prompt = build_prompt(messages, tools=None, add_generation_prompt=True)
            return finish(plain(model_runner.generate_text(synth_prompt, max_tokens=MAX_TOKENS, temp=0.0)), step)

        messages.append({"role": "assistant", "content": "", "tool_calls": unique_calls})
        tool_results_for_turn: list[str] = []
        rejected = False

        for call in unique_calls:
            name = call["name"]
            args = dict(call.get("arguments") or {})
            is_mutating = name in MUTATING_TOOLS

            if is_mutating and dry_run:
                args["dry_run"] = True

            needs_approval = is_mutating and not dry_run and not auto_approve_sandbox
            emit({"type": "tool_call", "step": step, "name": name, "arguments": args,
                  "needs_approval": needs_approval, "dry_run": bool(is_mutating and dry_run)})
            if needs_approval:
                if approve is not None:
                    ok = bool(approve(name, args))
                else:
                    preview = json.dumps({"tool": name, "arguments": args}, ensure_ascii=False)
                    ans = input(f"\n[ONAY GEREKLI - Sandbox Yazma Islemi] {preview}\nUygulansin mi? [e/H]: ")
                    ok = ans.strip().lower() in {"e", "evet", "y", "yes"}
                if not ok:
                    rejected = True
                    emit({"type": "tool_result", "step": step, "name": name, "cancelled": True, "output": ""})
                    res = {
                        "content": [{"type": "text", "text": json.dumps({"cancelled_by_user": True}, ensure_ascii=False)}],
                        "isError": False,
                    }
                    trace.append({"step": step, "tool": name, "arguments": args, "approved": False, "result": res})
                    tool_results_for_turn.append(json.dumps({"tool": name, "status": "cancelled_by_user"}, ensure_ascii=False))
                    continue

            res = mcp_client.call_tool(name, args)
            text_chunks = [c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"]
            joined = "\n".join(text_chunks)
            if verbose:
                print(f"[Adim {step}] {name}({json.dumps(args, ensure_ascii=False)}) -> {joined[:240]}")
            emit({"type": "tool_result", "step": step, "name": name, "cancelled": False,
                  "is_error": bool(res.get("isError", False)), "output": joined})
            trace.append(
                {
                    "step": step,
                    "tool": name,
                    "arguments": args,
                    "is_error": bool(res.get("isError", False)),
                    "output": joined,
                }
            )
            tool_results_for_turn.append(
                json.dumps({"tool": name, "result": joined}, ensure_ascii=False)
            )

        messages.append({"role": "tool", "content": "\n".join(tool_results_for_turn)})

        if rejected:  # the user said no: stop here and report it in code instead of asking the model
            if applied_changes(trace):
                return finish("Reddettiğiniz işlem yapılmadı. " + truthful_answer("", trace).strip(), step, checked=True)
            return finish("İşlemi reddettiniz; dosyalarda hiçbir değişiklik yapılmadı.", step, checked=True)

    # Max steps reached after executing tools: produce a clean final summary without tools.
    synth_prompt = build_prompt(messages, tools=None, add_generation_prompt=True)
    return finish(plain(model_runner.generate_text(synth_prompt, max_tokens=MAX_TOKENS, temp=0.0)), max_steps)


def main() -> None:
    parser = argparse.ArgumentParser(description="SametTalhaTozlu-Bilge-9B Yerel MCP Ajan CLI")
    parser.add_argument("--model", default=DEFAULT_BASE_MODEL)
    parser.add_argument("--adapter", default=None)
    parser.add_argument("--workspace", default=str(DEFAULT_WORKSPACE))
    parser.add_argument("--allow-writes", action="store_true")
    parser.add_argument("--auto-approve-sandbox", action="store_true")
    parser.add_argument("--query", default=None, help="Tek seferlik gorev metni.")
    args = parser.parse_args()

    print(ATTRIBUTION_TEXT)
    print(f"Izole Sandbox: {args.workspace}")
    print(f"Mod: {'YAZMA IZINLI (ONAY KAPILI)' if args.allow_writes else 'ONIZLEME (DRY-RUN)'}\n")

    runner = AssistantModel(model_path=args.model, adapter_path=args.adapter)
    server_cmd = [
        sys.executable,
        "-m",
        "assistant.mcp_server",
        "--workspace",
        args.workspace,
    ]
    if args.allow_writes:
        server_cmd.append("--allow-writes")

    with StdioMCPClient(server_cmd) as mcp:
        if args.query:
            result = run_agent_task(
                args.query,
                runner,
                mcp,
                dry_run=not args.allow_writes,
                auto_approve_sandbox=args.auto_approve_sandbox,
            )
            print("\nYanit:", result["final_answer"])
            return

        while True:
            try:
                q = input("\nSiz (cikis icin 'q'): ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not q or q.lower() in {"q", "quit", "exit", "cik"}:
                break
            result = run_agent_task(
                q,
                runner,
                mcp,
                dry_run=not args.allow_writes,
                auto_approve_sandbox=args.auto_approve_sandbox,
            )
            print("\nSametTalhaTozlu-Bilge-9B:", result["final_answer"])


if __name__ == "__main__":
    main()
