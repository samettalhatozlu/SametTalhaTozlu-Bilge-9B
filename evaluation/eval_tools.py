"""Fair, single-scorer evaluation on BFCL-TR (250) or TR50 (50).

Backends
  mlx     Bilge-9B-base (+ optional LoRA adapter) via mlx-lm, ChatML prompt from assistant.prompting.
          --fewshot 3 prepends three complete example conversations (other tools) so a base
          model sees the expected <tool_call> format. Generation stops at <|im_end|>.
  ollama  Any local Ollama model through its native tool-calling API (/api/chat with `tools`),
          i.e. the model's own chat template. Returned tool_calls are rendered as
          <tool_call> JSON so every backend goes through the same parser and checker.

Every backend gets the same Turkish system prompt, temperature 0 and the same AST checker
(bfcl_eval.py). TR50 category "clarify" is scored like "irrelevance"
(correct iff no call). Each run writes a summary JSON and a predictions JSONL.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import json
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "evaluation"))

from bfcl_eval import check, parse_calls, to_tools  # noqa: E402

from assistant.prompting import (  # noqa: E402
    DEFAULT_SYSTEM_PROMPT,
    IM_END,
    build_prompt,
    normalize_tools,
)

DATASETS = {
    "bfcl_tr": PROJECT_ROOT / "evaluation" / "test.jsonl",
    "tr50": PROJECT_ROOT / "evaluation" / "tests" / "tr50.jsonl",
    "kor60": PROJECT_ROOT / "evaluation" / "tests" / "kor60.jsonl",
    "kisa30": PROJECT_ROOT / "evaluation" / "tests" / "kisa30.jsonl",
}
DEFAULT_MODEL = os.environ.get("ASSISTANT_MLX_MODEL", str(Path.home() / "models" / "bilge-9b-mlx-4bit"))
STOPS = (IM_END, "<|im_start|>", "<|endoftext|>")

# Few-shot demonstrations for the base model: complete ChatML conversations prepended to the
# prompt (the standard way to prompt a base LM). Their tools appear in neither benchmark.
_STOK = {"name": "stok_sorgula", "description": "Bir urunun depodaki stok adedini getirir.",
         "parameters": {"type": "object", "properties": {"urun_kodu": {"type": "string", "description": "Urun kodu."},
                                                         "depo": {"type": "string", "description": "Depo adi."}},
                        "required": ["urun_kodu"]}}
_NOT = {"name": "not_ekle", "description": "Not defterine yeni bir not ekler.",
        "parameters": {"type": "object", "properties": {"baslik": {"type": "string", "description": "Not basligi."},
                                                        "metin": {"type": "string", "description": "Not metni."}},
                       "required": ["baslik", "metin"]}}
FEWSHOT_EXAMPLES = [
    ([_STOK, _NOT], "A-1182 kodlu üründen Gebze deposunda kaç tane var?",
     [{"name": "stok_sorgula", "arguments": {"urun_kodu": "A-1182", "depo": "Gebze"}}], ""),
    ([_NOT], "'Alışveriş' başlığıyla 'süt al' notunu ve 'İş' başlığıyla 'raporu gönder' notunu ekle.",
     [{"name": "not_ekle", "arguments": {"baslik": "Alışveriş", "metin": "süt al"}},
      {"name": "not_ekle", "arguments": {"baslik": "İş", "metin": "raporu gönder"}}], ""),
    ([_STOK], "Bana kısa bir fıkra anlatır mısın?", [],
     "Bu istek için uygun bir aracım yok, ama memnuniyetle anlatayım: Temel'e sormuşlar, 'Neden hep gülüyorsun?' "
     "Temel de 'Gülmesem ağlayacağım' demiş."),
]


def fewshot_prefix(system_prompt: str) -> str:
    parts = []
    for tools, user, calls, text in FEWSHOT_EXAMPLES:
        msgs = [{"role": "system", "content": system_prompt}, {"role": "user", "content": user},
                {"role": "assistant", "content": text, "tool_calls": calls or None}]
        parts.append(build_prompt(msgs, tools=tools, add_generation_prompt=False))
    return "".join(parts)


def _score_category(cat: str) -> str:
    return "irrelevance" if cat == "clarify" else cat


class MLXBackend:
    def __init__(self, model: str, adapter: str | None, fewshot: int) -> None:
        from mlx_lm import load
        from mlx_lm.sample_utils import make_sampler

        self.model, self.tok = load(model, adapter_path=adapter)
        self.sampler = make_sampler(temp=0.0)
        self.fewshot = fewshot

    def system_prompt(self) -> str:
        return DEFAULT_SYSTEM_PROMPT

    def run(self, questions: list[str], functions: list[dict], max_tokens: int) -> str:
        from mlx_lm import stream_generate

        msgs = [{"role": "system", "content": self.system_prompt()}]
        msgs += [{"role": "user", "content": q} for q in questions]
        prompt = build_prompt(msgs, tools=normalize_tools(functions), add_generation_prompt=True)
        if self.fewshot:
            prompt = fewshot_prefix(self.system_prompt()) + prompt
        text = ""
        for resp in stream_generate(self.model, self.tok, prompt=prompt, max_tokens=max_tokens, sampler=self.sampler):
            text += resp.text
            if any(s in text for s in STOPS):
                break
            # Degenerate repetition (e.g. "1\n1\n1\n..." from the base model): stop early.
            if len(text) > 80 and len(set(text[-32:])) <= 3:
                break
        for s in STOPS:
            text = text.split(s)[0]
        return text.strip()


class OllamaBackend:
    def __init__(self, model: str, url: str = "http://127.0.0.1:11434") -> None:
        self.model = model
        self.url = url.rstrip("/")

    def system_prompt(self) -> str:
        return DEFAULT_SYSTEM_PROMPT

    def run(self, questions: list[str], functions: list[dict], max_tokens: int) -> str:
        msgs = [{"role": "system", "content": self.system_prompt()}]
        msgs += [{"role": "user", "content": q} for q in questions]
        body = {
            "model": self.model, "messages": msgs, "tools": to_tools(functions), "stream": False,
            # repeat_penalty 1 = off; Ollama's default (1.1) punishes copying values into the arguments
            "options": {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": max_tokens, "repeat_penalty": 1.0},
        }
        if os.environ.get("EVAL_NO_THINK"):  # models that think by default answer directly, like Bilge
            body["think"] = False
        req = urllib.request.Request(f"{self.url}/api/chat", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            msg = json.loads(r.read())["message"]
        blocks = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            args = fn.get("arguments", {})
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            blocks.append("<tool_call>\n" + json.dumps({"name": fn.get("name", ""), "arguments": args},
                                                         ensure_ascii=False) + "\n</tool_call>")
        content = (msg.get("content") or "").strip()
        return "\n".join(([content] if content else []) + blocks).strip()

    def unload(self) -> None:
        body = {"model": self.model, "keep_alive": 0}
        req = urllib.request.Request(f"{self.url}/api/generate", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=60).read()
        except Exception:
            pass


class OllamaRawBackend(OllamaBackend):
    """Sends the exact training prompt, like assistant.ollama_runner (used by the web UI)."""

    def run(self, questions: list[str], functions: list[dict], max_tokens: int) -> str:
        from assistant.ollama_runner import OllamaModel

        msgs = [{"role": "system", "content": self.system_prompt()}]
        msgs += [{"role": "user", "content": q} for q in questions]
        prompt = build_prompt(msgs, tools=normalize_tools(functions), add_generation_prompt=True)
        return OllamaModel(self.model, self.url).generate_text(prompt, max_tokens=max_tokens)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=list(DATASETS), required=True)
    ap.add_argument("--backend", choices=["mlx", "ollama", "ollama-raw"], default="mlx")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--adapter", default=None)
    ap.add_argument("--fewshot", type=int, default=0, choices=[0, 3])
    ap.add_argument("--max-tokens", type=int, default=384)
    ap.add_argument("--limit", type=int, default=0, help="Smoke test: first N rows only.")
    ap.add_argument("--label", required=True, help="Short name for the results table.")
    ap.add_argument("--out-dir", default=str(PROJECT_ROOT / "evaluation" / "answers" / "new"))
    args = ap.parse_args()

    data_path = DATASETS[args.dataset]
    rows = [json.loads(l) for l in data_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if args.limit:
        rows = rows[: args.limit]
    data_sha = hashlib.sha256(data_path.read_bytes()).hexdigest()

    if args.backend == "mlx":
        backend: Any = MLXBackend(args.model, args.adapter, args.fewshot)
    else:
        backend = (OllamaRawBackend if args.backend == "ollama-raw" else OllamaBackend)(args.model)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.dataset}__{args.label}"
    by_cat: dict[str, list[bool]] = defaultdict(list)
    preds = []
    t0 = time.time()
    for i, row in enumerate(rows, 1):
        raw = backend.run(row["question_tr"], row["functions"], args.max_tokens)
        calls = parse_calls(raw)
        ok = check(_score_category(row["category"]), calls, row["ground_truth"])
        by_cat[row["category"]].append(ok)
        preds.append({"id": row["id"], "category": row["category"], "ok": ok, "calls": calls, "raw": raw})
        if i % 25 == 0:
            print(f"[{args.label}] {i}/{len(rows)} {time.time() - t0:.0f}s", flush=True)

    if args.backend.startswith("ollama"):
        backend.unload()

    with open(out_dir / f"{stem}.preds.jsonl", "w", encoding="utf-8") as f:
        for p in preds:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    allv = [v for vs in by_cat.values() for v in vs]
    summary = {
        "label": args.label, "dataset": args.dataset, "dataset_sha256": data_sha,
        "backend": args.backend, "model": Path(args.model).name, "adapter": args.adapter, "fewshot": args.fewshot,
        "system_prompt_sha256": hashlib.sha256(backend.system_prompt().encode()).hexdigest()[:16],
        "n": len(allv), "overall": round(100 * sum(allv) / len(allv), 2),
        "by_category": {c: round(100 * sum(v) / len(v), 2) for c, v in sorted(by_cat.items())},
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    (out_dir / f"{stem}.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
