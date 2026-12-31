"""Answers taken from the tool results by code where the model is known to misread them: which row of a table is
largest, which file holds a word, and why a file could not be opened."""

from __future__ import annotations

import csv
import io
import json
import re
from typing import Any

_WHICH_FILE_RE = re.compile(r"\bhangi\s+(?:dosya|not)\S*\s+(.+?)\s+(?:kelimesi\s+|sözcüğü\s+)?(?:yaz[ıi]\w*|geç\w*|var)\b", re.IGNORECASE)
_MOST_RE = re.compile(r"\ben\s+(?:çok|fazla|yüksek|pahalı|büyük)\b", re.IGNORECASE)
_LEAST_RE = re.compile(r"\ben\s+(?:az|düşük|ucuz|küçük)\b", re.IGNORECASE)
_MAX_LABEL = 60


def wanted_word(query: str) -> str | None:
    """ "Hangi dosyada pirinç yazıyor?" asks for a search for "pirinç"."""
    m = _WHICH_FILE_RE.search(query)
    word = m.group(1).strip(" '\"“”‘’") if m else ""
    return word if word and len(word.split()) <= 3 and not word.casefold().startswith("en ") else None


def answer(query: str, trace: list[dict[str, Any]]) -> str | None:
    """None means that the model's own answer is used."""
    return _not_opened(trace) or _found(query, trace) or _extreme(query, trace) or _count(query, trace) or _sorted(query, trace) or _names_of_files(query, trace)


def _output(step: dict[str, Any]) -> dict[str, Any]:
    try:
        out = json.loads(step.get("output") or "")
    except ValueError:
        return {}
    return out if isinstance(out, dict) else {}


def _not_opened(trace: list[dict[str, Any]]) -> str | None:
    if not trace or any(t["tool"] != "read_text_file" or not t.get("is_error") for t in trace):
        return None
    path = str(trace[-1]["arguments"].get("path", ""))
    if ".." in path.replace("\\", "/").split("/") or re.match(r"[/~\\]|[A-Za-z]:", path):
        return f"“{path}” seçili çalışma klasörünün dışında; güvenlik için yalnızca seçtiğiniz klasördeki dosyaları açabilirim."
    return f"“{path}” dosyasını açamadım: çalışma klasöründe bu adla okunabilir bir metin dosyası yok."


def _found(query: str, trace: list[dict[str, Any]]) -> str | None:
    if not (word := wanted_word(query)) or not (hits := [t for t in trace if t["tool"] == "search_files" and not t.get("is_error")]):
        return None
    out = _output(hits[0])
    if "matches" not in out:
        return None
    if not out["matches"]:
        return f"Hiçbir dosyada “{word}” bulamadım."
    lines = []
    for m in out["matches"]:
        texts = "; ".join(h["text"].strip() for h in m.get("content_matches", []))
        lines.append(f"- {m['path']}: {texts}" if texts else f"- {m['path']} (dosya adında)")
    return f"“{word}” şu dosyalarda geçiyor:\n\n" + "\n".join(lines)


def _number(text: str) -> float | None:
    text = re.sub(r"\s*(?:TL|₺)$", "", text.strip(), flags=re.IGNORECASE)
    if re.fullmatch(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+,\d+", text):  # 1.250,50
        text = text.replace(".", "").replace(",", ".")
    return float(text) if re.fullmatch(r"-?\d+(?:\.\d+)?", text) else None


def _extreme(query: str, trace: list[dict[str, Any]]) -> str | None:
    """The largest or smallest row of a simple table, for each number column unless the question names one; anything less clear is left to the model."""
    most, least = _MOST_RE.search(query), _LEAST_RE.search(query)
    reads = [t for t in trace if t["tool"] == "read_text_file" and not t.get("is_error")]
    others = {t["tool"] for t in trace} - {"read_text_file", "calculate"}
    if bool(most) == bool(least) or len(reads) != 1 or others or re.search(r"\b(?:ilk|son)\b|\d+\s+\w+", query):
        return None
    table = _table(reads[0])
    if table is None:
        return None
    path, head, body = table
    labels = [r[0].strip() for r in body]
    if any(len(label) > _MAX_LABEL or _number(label) is not None for label in labels):
        return None
    if len(set(labels)) != len(labels):
        return _extreme_of_groups(query, path, head, body, bool(most))
    columns = _number_columns(head, body)
    asked = [i for i in columns if _names(query, head[i])]
    columns = asked or columns
    if not columns or (len(head) > 2 and not asked and len(columns) > 3):
        return None
    lines = []
    for i in columns:
        best = (max if most else min)(_number(r[i]) or 0.0 for r in body)
        winners = [r for r in body if _number(r[i]) == best]
        lines.append(f"en {'yüksek' if most else 'düşük'} {head[i]}: {' ve '.join(r[0].strip() for r in winners)} ({winners[0][i].strip()})")
    return f"{path} dosyasına göre " + "; ".join(lines) + "."


def _plain(value: float) -> str:
    return str(int(value)) if value == int(value) else f"{value:.2f}".replace(".", ",")


def _extreme_of_groups(query: str, path: str, head: list[str], body: list[list[str]], most: bool) -> str | None:
    """A month or product that fills several rows: the single best row and the best total are both given, since the question can mean either."""
    numbers = _number_columns(head, body)
    columns = [i for i in numbers if _names(query, head[i])] or numbers
    texts = [i for i in range(len(head)) if all(_number(r[i]) is None for r in body)]
    by = next((i for i in texts if _names(query, head[i])), 0)
    groups = list(dict.fromkeys(r[by].strip() for r in body))
    if len(columns) > 3 or not columns or len(groups) < 2 or "ortalama" in _lower(query):
        return None
    pick, word = (max, "yüksek") if most else (min, "düşük")
    lines = []
    for i in columns:
        best = pick(_number(r[i]) or 0.0 for r in body)
        rows = [", ".join(r[t].strip() for t in texts) for r in body if _number(r[i]) == best]
        lines.append(f"- Tek satırda en {word} {head[i]}: {' ve '.join(rows)} ({_plain(best)})")
        if re.search(r"fiyat|puan|oran|yüzde|yaş|not", _lower(head[i])):
            continue  # adding these up would mean nothing
        totals = {g: sum(_number(r[i]) or 0.0 for r in body if r[by].strip() == g) for g in groups}
        best = pick(totals.values())
        lines.append(f"- {head[by]} toplamına göre en {word} {head[i]}: {' ve '.join(g for g in groups if totals[g] == best)} ({_plain(best)})")
    return f"{path} dosyasına göre:\n\n" + "\n".join(lines)


def _lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _table(step: dict[str, Any]) -> tuple[str, list[str], list[list[str]]] | None:
    """Path, headings and rows of a CSV file that was read completely and has headings."""
    out = _output(step)
    text, path = str(out.get("content", "")).strip(), str(out.get("path", ""))
    if out.get("truncated") or not path.lower().endswith(".csv") or not text:
        return None
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=";" if ";" in text.split("\n", 1)[0] else ",") if r]
    if len(rows) < 2 or len(rows[0]) < 2 or any(len(r) != len(rows[0]) for r in rows) or any(_number(h) is not None for h in rows[0]):
        return None
    return path, [h.strip() for h in rows[0]], rows[1:]


def _number_columns(head: list[str], body: list[list[str]]) -> list[int]:
    return [i for i in range(1, len(head)) if all(_number(r[i]) is not None for r in body)]


def _names(query: str, heading: str) -> bool:
    """ "stoğu" names the column "stok", "fiyata göre" the column "fiyat"."""
    stem = _lower(heading)[:12]
    soft = {"k": "ğ", "t": "d", "p": "b", "ç": "c"}.get(stem[-1:], "")
    forms = [re.escape(stem)] + ([re.escape(stem[:-1] + soft)] if soft and len(stem) > 3 else [])
    return bool(re.search(rf"\b(?:{'|'.join(forms)})", _lower(query)))


def _only_read(trace: list[dict[str, Any]]) -> dict[str, Any] | None:
    reads = [t for t in trace if t["tool"] == "read_text_file" and not t.get("is_error")]
    changed = {t["tool"] for t in trace} & {"write_note", "move_file", "create_folder"}
    return reads[0] if len(reads) == 1 and not changed else None


def _count(query: str, trace: list[dict[str, Any]]) -> str | None:
    """ "urunler.csv dosyasında kaç ürün var?" where "urun" is the first heading: its rows are counted."""
    m = re.search(r"\bkaç\s+(?:adet\s+|tane\s+|farklı\s+)?(\w+)\s+(?:var|bulunuyor|kayıtlı|yazıyor)", query, re.IGNORECASE)
    if not m or not (step := _only_read(trace)) or not (table := _table(step)):
        return None
    path, head, body = table
    fold = lambda t: _lower(t).translate(str.maketrans("çğıöşü", "cgiosu"))
    word = fold(m.group(1))
    if word not in ("satir", "kayit") and not (len(head[0]) > 2 and word.startswith(fold(head[0])[:5])):
        return None
    return f"{path} dosyasında {len(body)} {_lower(m.group(1))} var."


def _sorted(query: str, trace: list[dict[str, Any]]) -> str | None:
    if not re.search(r"\bsırala", _lower(query)) or not (step := _only_read(trace)) or not (table := _table(step)):
        return None
    path, head, body = table
    asked = [i for i in _number_columns(head, body) if _names(query, head[i])]
    if len(asked) != 1 or len(body) > 50:
        return None
    down = bool(re.search(r"azalan|büyükten|pahalıdan|çoktan|yüksekten", _lower(query)))
    rows = sorted(body, key=lambda r: _number(r[asked[0]]) or 0.0, reverse=down)
    lines = [f"{n}. {r[0].strip()}: {r[asked[0]].strip()}" for n, r in enumerate(rows, 1)]
    return f"{path}, {head[asked[0]]} sırasıyla ({'büyükten küçüğe' if down else 'küçükten büyüğe'}):\n\n" + "\n".join(lines)


def cited(query: str, text: str, trace: list[dict[str, Any]]) -> str:
    """Adds the line of the file that a "who, when, how much" question is about, so that the user can check the answer."""
    if len(trace) != 1 or trace[0]["tool"] != "read_text_file" or trace[0].get("is_error"):
        return text
    if not re.search(r"\b(?:kim|kaç|hangi|ne\s+(?:zaman|kadar)|nerede)\w*", _lower(query)) or "dosyasının içeriği:" in text:
        return text
    fold = lambda t: _lower(t).translate(str.maketrans("çğıöşü", "cgiosu"))
    stems = {w[:5] for w in re.findall(r"\w{5,}", fold(re.sub(r"\S+\.\w+\S*|dosya\w*|hangi\w*|nerede\w*", " ", query)))}
    out = _output(trace[0])
    content = str(out.get("content", "")).splitlines()[str(out.get("path", "")).lower().endswith(".csv") :]  # headings of a table say nothing
    lines = [x.strip() for x in content if stems & {w[:5] for w in re.findall(r"\w{5,}", fold(x))}]
    if not 1 <= len(lines) <= 2 or any(len(x) > 200 for x in lines) or all(x in text for x in lines):
        return text
    return f"{text.rstrip()}\n\nDosyada yazan: " + " / ".join(f"“{x}”" for x in lines)


def _names_of_files(query: str, trace: list[dict[str, Any]]) -> str | None:
    """ "Klasörümde hangi dosyalar var?" is answered with the names, not only with their number."""
    if not re.search(r"\b(?:hangi|ne(?:ler)?)\b.*\b(?:dosya|belge|var)|listele", _lower(query)) or re.search(r"\bkaç\b", _lower(query)):
        return None
    if len(trace) != 1 or trace[0]["tool"] != "list_files" or trace[0].get("is_error"):
        return None
    entries = _output(trace[0]).get("entries")
    if not isinstance(entries, list):
        return None
    if not entries:
        return "Bu klasörde dosya yok."
    names = [f"- {e['path']}" + (" (klasör)" if e.get("type") == "dir" else "") for e in entries[:50]]
    more = f"\n\nToplam {len(entries)} öge var; ilk 50 tanesi gösteriliyor." if len(entries) > 50 else ""
    return "Klasörde şunlar var:\n\n" + "\n".join(names) + more
