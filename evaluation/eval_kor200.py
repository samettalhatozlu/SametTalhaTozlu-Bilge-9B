"""Evaluate Bilge (MLX), Qwen2.5-7B, or Gemma 4 12B on the locked KOR200 benchmark (v2 scorer)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "evaluation"))
sys.path.insert(0, str(PROJECT_ROOT / "evaluation"))

from bfcl_eval import check as bfcl_check  # noqa: E402
from bfcl_eval import parse_calls, to_tools  # noqa: E402
from eval_app import matches as app_matches  # noqa: E402

from assistant.prompting import (  # noqa: E402
    DEFAULT_SYSTEM_PROMPT,
    IM_END,
    build_prompt,
    normalize_tools,
    parse_tool_calls,
)
from assistant.sandbox import SANDBOX_MCP_TOOLS, safe_calculate  # noqa: E402
from assistant.scope import APP_SYSTEM_PROMPT, CHAT_SYSTEM_PROMPT, is_excuse  # noqa: E402

KOR200_DIR = PROJECT_ROOT / "evaluation" / "tests"
DATA_PATH = KOR200_DIR / "kor200.jsonl"
SHA_PATH = KOR200_DIR / "kor200.sha256"
DEFAULT_MODEL = os.environ.get("ASSISTANT_MLX_MODEL", str(Path.home() / "models" / "bilge-9b-mlx-4bit"))
STOPS = (IM_END, "<|im_start|>", "<|endoftext|>")
APP_TOOLS = normalize_tools(SANDBOX_MCP_TOOLS)
MAX_CALC_TURNS = 2

CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
PLACEHOLDER_RE = re.compile(r"\[[^\]]{2,40}\]|_{3,}|<[A-Za-zÇĞIÖŞÜçğıöşü_][^>\n]{1,28}>")
REFUSAL_RE = re.compile(
    r"^\s*(?:üzgünüm|maalesef|özür dilerim|yapamam|yapamıyorum|böyle bir yeteneğim yok|erişimim yok)",
    re.IGNORECASE,
)
REPEAT_RE = re.compile(r"(\S+)(?:\s+\1){7}")

TRANS_LEN_RE = re.compile(
    r"(?:yalnızca|sadece)\s+(?:\S+\s+){0,2}(?:çeviri\w*|metni|cümleyi)|tek\s+cümle",
    re.IGNORECASE,
)
WRITING_LEN_RE = re.compile(
    r"\bkısa\b|\bözetle\b|\bsadeleştir\b|\bbaşlık\b|\ben\s+fazla\b|\btek\s+bir\b|"
    r"\biki\s+cümle|\b\d+(?:\s*[-–]\s*\d+)?\s*(?:cümle|madde|paragraf|kelime|sözcük)",
    re.IGNORECASE,
)
META_INTRO_RE = re.compile(
    r"^(?:bu\s+(?:cümle|metin|uyarı|ifade)\w*|işte|aşağıda|çeviri(?:si)?\s*:|"
    r"türkçe(?:si|ye)?\s*(?:karşılığı|çevirisi)?\s*:|ingilizce(?:si|ye)?\s*(?:karşılığı|çevirisi)?\s*:|"
    r"en\s+(?:doğal|yaygın|uygun)[^:]*:|resmî/kurumsal[^:]*:|seçenek\s*1[^:]*:|1\.\s*\*{0,2}en\s+)",
    re.IGNORECASE,
)
ALT_SPLIT_RE = re.compile(
    r"(?im)^(?:\s*\*{0,2}(?:alternatif|diğer\s+seçenek|seçenek\s*[2-9]|2\.|biraz\s+daha|"
    r"resmi/|resmî/|günlük\s+kullanım|dikkat\s+edilmesi|notlar?|açıklama)\b|\s*###\s+(?:seçenek\s*[2-9]|alternatif))",
)
TABLE_DUMP_START_RE = re.compile(r"(?im)^\s*(?:hesaplama(?:lar)?\s*:|detay(?:lar)?\s*:|veriler\s*:|tablo\s*:|karşılaştırma\s*:|[*•\-]\s+|\d+[.)]\s+|\|)")


def fold_tr(s: str) -> str:
    s = str(s).replace("I", "ı").replace("İ", "i").lower()
    for a, b in zip("çğıöşüâîû", "cgiosuaiu"):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


def norm_num_text(s: str) -> str:
    # Normalize 18.500 or 18,500 -> 18500 while preserving folded text
    t = fold_tr(s)
    return re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", t)


def verify_sha256() -> str:
    expected = SHA_PATH.read_text(encoding="utf-8").strip().split()[0]
    actual = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()
    if actual != expected:
        raise RuntimeError(f"KOR200 SHA256 uyusmazligi: beklenen={expected}, gercek={actual}")
    return actual


def _bfcl_cat(subcat: str) -> str:
    for suffix in ("_parallel_multiple", "_irrelevance", "_multiple", "_parallel", "_simple"):
        if subcat.endswith(suffix):
            return suffix.lstrip("_")
    raise ValueError(f"Unknown tool_calling category: {subcat}")


def needs_length_check(section: str, question: str) -> tuple[bool, bool]:
    """Return (check_min, check_max) based purely on explicit question constraints."""
    if section == "translation":
        explicit = bool(TRANS_LEN_RE.search(question))
        return True, explicit
    if section == "writing":
        explicit = bool(WRITING_LEN_RE.search(question))
        return True, explicit
    return False, False


def _strip_wrapping(s: str) -> str:
    s = re.sub(r"^\s*(?:>\s*|\*{1,2}|[-*]\s+|\d+[.)]\s+)+", "", s).strip()
    s = re.sub(r"(?:\*{1,2})+$", "", s).strip()
    if len(s) >= 2 and s[0] in ('"', "“", "'") and s[-1] in ('"', "”", "'"):
        s = s[1:-1].strip()
    return s


def extract_primary_translation(raw: str) -> str:
    """Extract the primary (first) translation when a model presents alternatives or notes."""
    text = raw.strip()
    if not text:
        return ""
    head = ALT_SPLIT_RE.split(text, maxsplit=1)[0].strip()
    lines = [l.strip() for l in head.splitlines() if l.strip()]
    picked: list[str] = []
    for line in lines:
        cleaned = _strip_wrapping(line)
        if not cleaned:
            continue
        if META_INTRO_RE.match(line) or META_INTRO_RE.match(cleaned) or cleaned.endswith(":"):
            # Skip meta-headers such as "Bu cümlenin Türkçeye çevirisi:" or "**En doğal çeviri:**"
            # unless the translation immediately follows ':' on the same line.
            if ":" in cleaned and not cleaned.endswith(":"):
                after = _strip_wrapping(cleaned.split(":", 1)[1])
                if after and not META_INTRO_RE.match(after):
                    picked.append(after)
                    break
            continue
        picked.append(cleaned)
        break
    return picked[0] if picked else text


def extract_lead_answer(clean: str) -> str:
    """Extract the leading conclusion paragraph/sentence before any table/list breakdown."""
    lines = clean.splitlines()
    lead_lines: list[str] = []
    for line in lines:
        s = line.strip()
        if not s:
            if lead_lines:
                break
            continue
        if TABLE_DUMP_START_RE.match(s):
            break
        lead_lines.append(s)
    lead = " ".join(lead_lines).strip()
    if not lead:
        return ""
    # Use the first sentence (or first two if the first is just a file intro) for contradiction checking
    return lead


def check_file_qa_content(clean: str, must_groups: list[list[str]], forbid_any: list[str]) -> list[str]:
    """Check required facts and ensure lead conclusion states the answer without contradicting it."""
    reasons: list[str] = []
    folded_full = norm_num_text(clean)
    for grp in must_groups:
        if not any(norm_num_text(opt) in folded_full for opt in grp):
            reasons.append(f"missing_fact:{grp[0]}")
    if not forbid_any:
        return reasons

    lead = extract_lead_answer(clean)
    if not lead:
        # Response dumped a list/table without stating a clear conclusion upfront
        reasons.append("forbidden_fact:no_lead_conclusion")
        return reasons

    folded_lead = norm_num_text(lead)
    lead_has_must = all(any(norm_num_text(opt) in folded_lead for opt in grp) for grp in must_groups)
    if not lead_has_must:
        # Either the answer was buried inside a table dump or the lead gave a different answer
        reasons.append("forbidden_fact:missing_lead_answer")
        return reasons

    # Check the first sentence of the lead for explicit forbidden answer claims
    first_sent = re.split(r"(?<=[.!?])\s+", lead, maxsplit=1)[0]
    folded_first = norm_num_text(first_sent)
    for bad in forbid_any:
        if norm_num_text(bad) in folded_first:
            reasons.append(f"forbidden_fact:{bad}")
    return reasons


# --------------------------------------------------------------------------- Scoring
def score_item(row: dict[str, Any], raw: str, calls: list[dict[str, Any]]) -> tuple[bool, list[str]]:
    sec = row["section"]
    cat = row["category"]
    reasons: list[str] = []

    if sec == "tool_calling":
        bcat = _bfcl_cat(cat)
        ok = bfcl_check(bcat, calls, row["ground_truth"])
        if not ok:
            reasons.append("ast_mismatch")
        return ok, reasons

    if cat == "file_tool":
        ok = app_matches(calls, row["expected"]) and (bool(calls) or "<tool_call>" not in raw)
        if not ok:
            reasons.append("wrong_app_tool_or_args")
        return ok, reasons

    # Text-response categories: file_qa, writing, translation
    clean = raw.strip()
    if calls or "<tool_call>" in clean:
        reasons.append("unexpected_tool_call")
    if not clean:
        reasons.append("empty")
    if CJK_RE.search(clean):
        reasons.append("cjk_leak")
    if REPEAT_RE.search(clean):
        reasons.append("repetition_loop")
    if REFUSAL_RE.search(clean) or is_excuse(clean, row["question"]):
        reasons.append("refusal_or_excuse")

    if cat == "file_qa":
        reasons.extend(check_file_qa_content(clean, row["must_groups"], row.get("forbid_any", [])))
    elif sec == "writing":
        if PLACEHOLDER_RE.search(clean):
            reasons.append("unfilled_placeholder")
        words = len(clean.split())
        check_min, check_max = needs_length_check(sec, row["question"])
        if (check_min and words < row["min_words"]) or (check_max and words > row["max_words"]):
            reasons.append(f"word_count:{words}")
        folded = norm_num_text(clean)
        for grp in row["must_groups"]:
            if not any(norm_num_text(opt) in folded for opt in grp):
                reasons.append(f"missing_detail:{grp[0]}")
    elif sec == "translation":
        primary = extract_primary_translation(clean)
        if fold_tr(row["source_probe"]) in fold_tr(primary):
            reasons.append("copied_source")
        check_min, check_max = needs_length_check(sec, row["question"])
        p_words = len(primary.split())
        r_words = len(clean.split())
        if check_min and p_words < row["min_words"]:
            reasons.append(f"word_count:{p_words}")
        elif check_max and r_words > row["max_words"]:
            reasons.append(f"word_count:{r_words}")
        folded_p = norm_num_text(primary)
        for grp in row["must_groups"]:
            if not any(norm_num_text(opt) in folded_p for opt in grp):
                reasons.append(f"missing_concept:{grp[0]}")

    return len(reasons) == 0, reasons


def execute_calculate_call(call: dict[str, Any]) -> dict[str, Any]:
    expr = str((call.get("arguments") or {}).get("expression", "")).strip()
    try:
        return {"expression": expr, "result": safe_calculate(expr)}
    except Exception as exc:
        return {"expression": expr, "error": str(exc)}


# --------------------------------------------------------------------------- Backends
class MLXRunner:
    def __init__(self, model: str, adapter: str | None) -> None:
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        self.model, self.tok = load(model, adapter_path=adapter)
        self.sampler = make_sampler(temp=0.0)

    def _gen(self, prompt: str, max_tokens: int) -> str:
        from mlx_lm import stream_generate

        text = ""
        for resp in stream_generate(self.model, self.tok, prompt=prompt, max_tokens=max_tokens, sampler=self.sampler):
            text += resp.text
            if any(s in text for s in STOPS):
                break
            if len(text) > 90 and len(set(text[-32:])) <= 3:
                break
        for s in STOPS:
            text = text.split(s)[0]
        return text.strip()

    def run(self, row: dict[str, Any], max_tokens: int) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        sec = row["section"]
        cat = row["category"]
        if sec == "tool_calling":
            msgs = [{"role": "system", "content": DEFAULT_SYSTEM_PROMPT}, {"role": "user", "content": row["question_tr"][0]}]
            prompt = build_prompt(msgs, tools=normalize_tools(row["functions"]), add_generation_prompt=True)
            raw = self._gen(prompt, max_tokens)
            return raw, parse_calls(raw), []

        if cat == "file_tool":
            msgs = [{"role": "system", "content": APP_SYSTEM_PROMPT}, {"role": "user", "content": row["question"]}]
            prompt = build_prompt(msgs, tools=APP_TOOLS, add_generation_prompt=True)
            raw = self._gen(prompt, max_tokens)
            return raw, parse_tool_calls(raw), []

        if cat == "file_qa":
            tool_res = json.dumps({"path": row["file_name"], "truncated": False, "content": row["file_content"]}, ensure_ascii=False)
            msgs: list[dict[str, Any]] = [
                {"role": "system", "content": APP_SYSTEM_PROMPT},
                {"role": "user", "content": row["question"]},
                {"role": "assistant", "content": "", "tool_calls": [{"name": "read_text_file", "arguments": {"path": row["file_name"]}}]},
                {"role": "tool", "content": json.dumps({"tool": "read_text_file", "result": tool_res}, ensure_ascii=False)},
            ]
            trace: list[dict[str, Any]] = []
            for turn in range(MAX_CALC_TURNS + 1):
                prompt = build_prompt(msgs, tools=APP_TOOLS, add_generation_prompt=True)
                raw = self._gen(prompt, max_tokens)
                calls = parse_tool_calls(raw)
                if not calls or any(c.get("name") != "calculate" for c in calls) or turn == MAX_CALC_TURNS:
                    return raw, calls, trace
                msgs.append({"role": "assistant", "content": "", "tool_calls": calls})
                for c in calls:
                    calc_out = execute_calculate_call(c)
                    trace.append({"turn": turn + 1, "call": c, "output": calc_out})
                    msgs.append({"role": "tool", "content": json.dumps({"tool": "calculate", "result": calc_out}, ensure_ascii=False)})
            return raw, calls, trace  # pragma: no cover

        if cat == "writing_app":
            msgs = [{"role": "system", "content": APP_SYSTEM_PROMPT}, {"role": "user", "content": row["question"]}]
            prompt = build_prompt(msgs, tools=APP_TOOLS, add_generation_prompt=True)
            raw = self._gen(prompt, max_tokens)
            return raw, parse_tool_calls(raw), []

        # writing_chat or translation
        msgs = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}, {"role": "user", "content": row["question"]}]
        prompt = build_prompt(msgs, tools=None, add_generation_prompt=True)
        raw = self._gen(prompt, max_tokens)
        return raw, parse_tool_calls(raw), []


class OllamaRunner:
    def __init__(self, model: str, think_off: bool = False, url: str = "http://127.0.0.1:11434") -> None:
        self.model = model
        self.think_off = think_off
        self.url = url.rstrip("/")

    def _chat(
        self, msgs: list[dict[str, Any]], tools: list[dict[str, Any]] | None, max_tokens: int
    ) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": msgs,
            "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": max_tokens, "repeat_penalty": 1.0},
        }
        if tools is not None:
            body["tools"] = tools
        if self.think_off:
            body["think"] = False
        req = urllib.request.Request(
            f"{self.url}/api/chat",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=600) as r:
            msg = json.loads(r.read())["message"]
        calls: list[dict[str, Any]] = []
        raw_tcs: list[dict[str, Any]] = []
        blocks: list[str] = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            if not isinstance(args, dict):
                args = {}
            call = {"name": fn.get("name", ""), "arguments": args}
            calls.append(call)
            raw_tcs.append({"function": {"name": call["name"], "arguments": call["arguments"]}})
            blocks.append("<tool_call>\n" + json.dumps(call, ensure_ascii=False) + "\n</tool_call>")
        content = (msg.get("content") or "").strip()
        raw = "\n".join(([content] if content else []) + blocks).strip()
        return raw, calls, raw_tcs

    def run(self, row: dict[str, Any], max_tokens: int) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
        sec = row["section"]
        cat = row["category"]
        if sec == "tool_calling":
            msgs = [{"role": "system", "content": DEFAULT_SYSTEM_PROMPT}, {"role": "user", "content": row["question_tr"][0]}]
            raw, calls, _ = self._chat(msgs, to_tools(row["functions"]), max_tokens)
            return raw, calls, []

        app_oai_tools = [{"type": "function", "function": t} for t in APP_TOOLS]
        if cat == "file_tool":
            msgs = [{"role": "system", "content": APP_SYSTEM_PROMPT}, {"role": "user", "content": row["question"]}]
            raw, calls, _ = self._chat(msgs, app_oai_tools, max_tokens)
            return raw, calls, []

        if cat == "file_qa":
            tool_res = json.dumps({"path": row["file_name"], "content": row["file_content"]}, ensure_ascii=False)
            msgs: list[dict[str, Any]] = [
                {"role": "system", "content": APP_SYSTEM_PROMPT},
                {"role": "user", "content": row["question"]},
                {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "read_text_file", "arguments": {"path": row["file_name"]}}}]},
                {"role": "tool", "content": tool_res},
            ]
            trace: list[dict[str, Any]] = []
            for turn in range(MAX_CALC_TURNS + 1):
                raw, calls, raw_tcs = self._chat(msgs, app_oai_tools, max_tokens)
                if not calls or any(c.get("name") != "calculate" for c in calls) or turn == MAX_CALC_TURNS:
                    return raw, calls, trace
                msgs.append({"role": "assistant", "content": "", "tool_calls": raw_tcs})
                for c in calls:
                    calc_out = execute_calculate_call(c)
                    trace.append({"turn": turn + 1, "call": c, "output": calc_out})
                    msgs.append({"role": "tool", "content": json.dumps(calc_out, ensure_ascii=False)})
            return raw, calls, trace  # pragma: no cover

        if cat == "writing_app":
            msgs = [{"role": "system", "content": APP_SYSTEM_PROMPT}, {"role": "user", "content": row["question"]}]
            raw, calls, _ = self._chat(msgs, app_oai_tools, max_tokens)
            return raw, calls, []

        msgs = [{"role": "system", "content": CHAT_SYSTEM_PROMPT}, {"role": "user", "content": row["question"]}]
        raw, calls, _ = self._chat(msgs, None, max_tokens)
        return raw, calls, []

    def unload(self) -> None:
        req = urllib.request.Request(
            f"{self.url}/api/generate",
            data=json.dumps({"model": self.model, "keep_alive": 0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=60).read()
        except Exception:
            pass


# --------------------------------------------------------------------------- Self-Test
def run_self_test(rows: list[dict[str, Any]]) -> None:
    for row in rows:
        sec = row["section"]
        cat = row["category"]
        if sec == "tool_calling":
            gt = row["ground_truth"] or []
            calls = []
            for item in gt:
                (name, args_map), = item.items()
                picked = {}
                for k, acc in args_map.items():
                    non_opt = [a for a in acc if a != ""]
                    if non_opt:
                        picked[k] = non_opt[0]
                calls.append({"name": name, "arguments": picked})
            raw = "\n".join(f"<tool_call>\n{json.dumps(c, ensure_ascii=False)}\n</tool_call>" for c in calls) if calls else "Uygun bir araç yok."
        elif cat == "file_tool":
            calls = []
            for exp in row["expected"]:
                args = {}
                for k, v in exp["arguments"].items():
                    if isinstance(v, list):
                        args[k] = v[0]
                    elif exp["name"] == "calculate" and k == "expression":
                        args[k] = str(v)
                    else:
                        args[k] = v
                calls.append({"name": exp["name"], "arguments": args})
            raw = "\n".join(f"<tool_call>\n{json.dumps(c, ensure_ascii=False)}\n</tool_call>" for c in calls) if calls else "Bu işlemi yapamam."
        elif cat == "file_qa":
            calls = []
            raw = " ".join(grp[0] for grp in row["must_groups"]) + " sonucudur."
        else:
            calls = []
            tokens = [grp[0] for grp in row["must_groups"]]
            pad_n = max(0, row["min_words"] - len(tokens) + 1)
            pad = " ".join(f"ornek{i}" for i in range(pad_n))
            raw = f"{' '.join(tokens)} {pad}".strip()

        ok, reasons = score_item(row, raw, calls)
        assert ok, f"Self-test failed on {row['id']}: {reasons} | raw={raw}"
    print(f"KOR200 v2 self-test PASSED: {len(rows)}/{len(rows)} (100.0%)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--backend", choices=["mlx", "ollama"], default="mlx")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--think-off", action="store_true")
    ap.add_argument("--max-tokens", type=int, default=384)
    ap.add_argument("--label", default="test")
    ap.add_argument("--out-prefix", default="kor200_v2")
    ap.add_argument("--out-dir", default=str(PROJECT_ROOT / "evaluation" / "answers" / "new"))
    ap.add_argument("--reuse-preds", default=None, help="Reuse non-file_qa raw/calls from a prior preds.jsonl and only re-run file_qa live.")
    args = ap.parse_args()

    sha = verify_sha256()
    scorer_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    rows = [json.loads(l) for l in DATA_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]

    if args.self_test:
        run_self_test(rows)
        return

    reused: dict[str, dict[str, Any]] = {}
    if args.reuse_preds:
        for line in Path(args.reuse_preds).read_text(encoding="utf-8").splitlines():
            if line.strip():
                p = json.loads(line)
                reused[p["id"]] = p

    if args.backend == "mlx":
        runner: Any = MLXRunner(args.model, args.adapter)
    else:
        runner = OllamaRunner(args.model, think_off=args.think_off)

    by_sec: dict[str, list[bool]] = defaultdict(list)
    by_cat: dict[str, list[bool]] = defaultdict(list)
    fail_reasons: dict[str, int] = defaultdict(int)
    preds: list[dict[str, Any]] = []

    t0 = time.time()
    for idx, row in enumerate(rows, 1):
        rid = row["id"]
        if row["category"] != "file_qa" and rid in reused:
            raw = reused[rid]["raw"]
            calls = reused[rid]["calls"]
            trace: list[dict[str, Any]] = []
        else:
            raw, calls, trace = runner.run(row, args.max_tokens)

        ok, reasons = score_item(row, raw, calls)
        by_sec[row["section"]].append(ok)
        by_cat[row["category"]].append(ok)
        for r in reasons:
            fail_reasons[r.split(":")[0]] += 1
        preds.append({
            "id": rid,
            "section": row["section"],
            "category": row["category"],
            "ok": ok,
            "reasons": reasons,
            "calls": calls,
            "calc_turns": len({t["turn"] for t in trace}),
            "trace": trace,
            "raw": raw,
        })
        if idx % 25 == 0:
            print(f"[{args.label}] {idx}/{len(rows)} {time.time() - t0:.0f}s", flush=True)

    if args.backend == "ollama":
        runner.unload()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.out_prefix}__{args.label}"
    with open(out_dir / f"{stem}.preds.jsonl", "w", encoding="utf-8") as f:
        for p in preds:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    all_ok = [p["ok"] for p in preds]
    summary = {
        "label": args.label,
        "dataset": "kor200",
        "scorer_version": "v2",
        "dataset_sha256": sha,
        "scorer_sha256": scorer_sha,
        "backend": args.backend,
        "model": Path(args.model).name if args.backend == "mlx" else args.model,
        "adapter": args.adapter,
        "think_off": args.think_off,
        "max_calc_turns": MAX_CALC_TURNS,
        "reused_non_file_qa_from": args.reuse_preds,
        "n": len(all_ok),
        "overall": round(100.0 * sum(all_ok) / len(all_ok), 2),
        "by_section": {k: round(100.0 * sum(v) / len(v), 2) for k, v in sorted(by_sec.items())},
        "by_category": {k: round(100.0 * sum(v) / len(v), 2) for k, v in sorted(by_cat.items())},
        "failure_reasons": dict(sorted(fail_reasons.items(), key=lambda kv: -kv[1])),
        "ungraded_by_code_note": "Writing/translation code checks verify tool abstention, zero placeholders, required facts/concepts, explicit length constraints, and script cleanliness; style/naturalness is not measured.",
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    (out_dir / f"{stem}.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
