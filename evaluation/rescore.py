"""Kayıtlı yanıtları baştan puanlar. Model, GPU ve ek paket gerekmez.

Kullanım: python evaluation/rescore.py
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]
import eval_app  # noqa: E402
import eval_kor200  # noqa: E402
import eval_yeni150  # noqa: E402
from bfcl_eval import check, parse_calls  # noqa: E402

TESTS = ("kor200", "yeni150", "kor60", "tr50", "bfcl_tr", "kisa30", "uygulama40")


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def grade(test, q, a):
    if test == "kor200":
        return eval_kor200.score_item(q, a["raw"], a["calls"])[0]
    if test == "yeni150":
        return eval_yeni150.score(q, a["raw"], a["calls"])[0]
    if test == "uygulama40":
        calls = eval_app.parse_tool_calls(a["raw"]) or a.get("calls") or []
        return eval_app.matches(calls, q["beklenen"]) and (bool(calls) or "<tool_call>" not in a["raw"])
    return check("irrelevance" if q["category"] == "clarify" else q["category"], parse_calls(a["raw"]), q["ground_truth"])


def p_value(b, c):
    """İki yönlü kesin McNemar testi."""
    n = b + c
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2**n) if n else 1.0


def main():
    marks = {}
    for model in sorted(p for p in (HERE / "answers").iterdir() if p.is_dir()):
        for test in TESTS:
            path = model / f"{test}.jsonl"
            if not path.exists():
                continue
            answers, questions = {a["id"]: a for a in rows(path)}, rows(HERE / "tests" / f"{test}.jsonl")
            if answers.keys() != {q["id"] for q in questions}:
                sys.exit(f"{path}: yanıtlar ile sorular eşleşmiyor")
            marks[model.name, test] = {q["id"]: bool(grade(test, q, answers[q["id"]])) for q in questions}
    names = sorted({m for m, _ in marks}, key=lambda m: m != "bilge")
    print("| Test | Soru | " + " | ".join(names) + " |\n|---|---:|" + "---:|" * len(names))
    for test in TESTS:
        got = [marks.get((m, test)) for m in names]
        print(f"| {test} | {len(got[0])} | " + " | ".join(f"{100 * sum(g.values()) / len(g):.1f}" if g else "" for g in got) + " |")
    both = {m: {(t, i): ok for t in TESTS[:2] for i, ok in marks[m, t].items()} for m in names}
    print("\nkor200 + yeni150, 350 soru")
    for m in names:
        line = f"{m}: {100 * sum(both[m].values()) / len(both[m]):.1f}"
        if m != "bilge":
            b = sum(both["bilge"][k] and not both[m][k] for k in both[m])
            c = sum(both[m][k] and not both["bilge"][k] for k in both[m])
            line += f" (yalnız bilge doğru {b}, yalnız bu model doğru {c}, p = {p_value(b, c):.3f})"
        print(line)


if __name__ == "__main__":
    main()
