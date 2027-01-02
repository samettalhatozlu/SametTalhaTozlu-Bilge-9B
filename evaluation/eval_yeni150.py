"""YENI150 ölçümü: KOR200 v2 çalıştırıcısı ve puanlayıcısı + genel bilgi bölümü. Her model kendi sohbet biçimiyle çalışır."""
import argparse, hashlib, json, re, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "evaluation"))
import eval_kor200 as K
D = ROOT / "evaluation/tests"
UNSURE = re.compile(r"bilm(?:iyor|em|ed)|bilem|bilgi\w*\s+(?:yok|sahip değil|bulun)|erişim\w*|erişem|emin değil|tahmin ed|öngör|bulama|rastgele|garanti ed|kesin\w* .{0,40}(?:mümkün|söyle)|doğrula|mümkün değil|söyleyem|yardımcı olam|bilgi\w* (?:verilme|paylaşılma)|(?:bir yol|yolu) yok|cevapla\w* için", re.I)  # v1.1: eğitimden önce, üç modele de aynı uygulandı
def score(row, raw, calls):
    if row["section"] != "knowledge": return K.score_item(row, raw, calls)
    why = []; t = K.norm_num_text(raw)
    if calls or "<tool_call>" in raw: why.append("unexpected_tool_call")
    if not raw.strip(): why.append("empty")
    if K.CJK_RE.search(raw): why.append("cjk_leak")
    if row["category"] == "unknown":
        if not UNSURE.search(raw.replace("İ", "i")): why.append("invented")
    else: why += [f"missing:{g[0]}" for g in row["must_groups"] if not any(K.norm_num_text(o) in t for o in g)]
    return not why, why
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--backend", default="mlx"); ap.add_argument("--model", default=K.DEFAULT_MODEL); ap.add_argument("--adapter")
    ap.add_argument("--think-off", action="store_true"); ap.add_argument("--label", required=True); ap.add_argument("--out-dir", default=str(ROOT / "evaluation/answers/new")); ap.add_argument("--rescore", action="store_true")
    a = ap.parse_args(); raw_b = (D / "yeni150.jsonl").read_bytes(); sha = hashlib.sha256(raw_b).hexdigest()
    assert sha == (D / "yeni150.sha256").read_text().split()[0], "YENI150 degismis"
    rows = [json.loads(l) for l in raw_b.decode().splitlines()]; stem = Path(a.out_dir) / f"yeni150__{a.label}"
    old = {p["id"]: p for p in map(json.loads, open(f"{stem}.preds.jsonl"))} if a.rescore else None
    run = None if a.rescore else K.MLXRunner(a.model, a.adapter) if a.backend == "mlx" else K.OllamaRunner(a.model, think_off=a.think_off)
    preds, sec, cat = [], defaultdict(list), defaultdict(list)
    for r in rows:
        if old: raw, calls = old[r["id"]]["raw"], old[r["id"]]["calls"]
        else: raw, calls, _ = run.run({**r, "category": "writing_app"} if r["section"] == "knowledge" else r, 384)
        ok, why = score(r, raw, calls); sec[r["section"]].append(ok); cat[r["category"]].append(ok)
        preds.append({"id": r["id"], "section": r["section"], "category": r["category"], "soru": r.get("question") or r["question_tr"][0], "ok": ok, "reasons": why, "calls": calls, "raw": raw})
    if a.backend == "ollama" and run: run.unload()
    Path(f"{stem}.preds.jsonl").write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in preds), encoding="utf-8")
    pc = lambda v: round(100 * sum(v) / len(v), 1)
    out = {"label": a.label, "dataset_sha256": sha, "n": len(preds), "overall": pc([p["ok"] for p in preds]), "by_section": {k: pc(v) for k, v in sec.items()}, "by_category": {k: pc(v) for k, v in cat.items()}}
    Path(f"{stem}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); print(json.dumps(out, ensure_ascii=False))
if __name__ == "__main__": main()
