"""Corrects proposed file changes that would not do what the user asked, before the user is asked to approve them.

The model is small: it replaced a file when asked to add a line, invented the total of a file it had not read
and created a folder when asked to rename a file. These checks use only the user's request and the real files.
"""

from __future__ import annotations

import difflib
import json
import re
from typing import Any, Callable, Sequence

from assistant.grounded import wanted_word
from assistant.scope import _FILE_RE

READ_LIMIT = 20_000
_RENAME_RE = re.compile(r"\b(?:ad[ıi]n[ıi]|ismini)\b.*\b(?:yap|değiştir|olsun|olarak|koy)|yeniden\s+adlandır", re.IGNORECASE)
_APPEND_RE = re.compile(r"\bson(?:una|unda)\b|\baltına\b|\bekle|\bilave", re.IGNORECASE)
_CONTENT_RE = re.compile(r"\b(?:içi|içeri|yaz|ekle|not\s+al|kaydet|hazırla|liste|özet|olsun)\w*|[:\"“”]|(?:^|\s)'[^']+'\s+(?:yaz|not)", re.IGNORECASE)
_CREATE_RE = re.compile(r"oluştur|\baç\b|\byarat", re.IGNORECASE)

_MOVING_RE = re.compile(r"taşı|klasörüne\b|\bad[ıi]n[ıi]\b|ismini|adlandır", re.IGNORECASE)
_EDIT_RE = re.compile(r"\byerine\b|\b(?:değiştir|güncelle|düzelt|yap|olsun)\w*", re.IGNORECASE)
_DATE = r"\d{1,2}\s+(?:Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)(?:\s+\d{4})?|\d{1,2}[./]\d{1,2}[./]\d{4}"
_INSIDE_RE = re.compile(r"([\w\-]+)['’\"]?\s+klasörünün?\s+(?:içine|içinde|altına|altında)\s+['‘\"]?([\w\-]+)['’\"]?\s+(?:\w+\s+){0,3}?klasör", re.IGNORECASE)

Read = Callable[[str], "dict[str, Any] | None"]


class CannotPropose(Exception):
    """The message is written for the user."""


class TooLongToEdit(CannotPropose):
    pass


def _name(path: str) -> str:
    return path.replace("\\", "/").rsplit("/", 1)[-1].casefold()


def rename(query: str) -> dict[str, Any] | None:
    """ "a.txt dosyasının adını b.txt yap" names both files, so no guessing is needed."""
    files = list(dict.fromkeys(_FILE_RE.findall(query)))
    if len(files) != 2 or not _RENAME_RE.search(query):
        return None
    source, target = files
    if "/" in source and "/" not in target:
        target = f"{source.rsplit('/', 1)[0]}/{target}"
    return {"name": "move_file", "arguments": {"source": source, "destination": target}}


def replacement(query: str, previous: Sequence[str], read: Read) -> dict[str, Any] | None:
    """ "a.txt'de süt yerine ayran yaz", or "o tarihi 28 Ocak olarak değiştir" about the file named just before.
    Only when the old text stands in that file exactly once; everything else in the file is kept."""
    if _MOVING_RE.search(query) or _APPEND_RE.search(query) or re.search(r"klasör|oluştur", query, re.IGNORECASE):
        return None
    files = list(dict.fromkeys(_FILE_RE.findall(query)))
    path = files[0] if len(files) == 1 else None
    if not files:
        path = next((f[-1] for q in reversed(previous) if (f := _FILE_RE.findall(q))), None)
    m = re.search(r"^(.*)\s(?:yaz|koy|yap|olsun|olarak\s+(?:değiştir|güncelle|düzelt))\b", query.strip(), re.IGNORECASE | re.DOTALL)
    if m and re.search(r"\b(?:yaz|koy)\w*\W*$", query, re.IGNORECASE) and not re.search(r"\byerine\b", query, re.IGNORECASE):
        return None  # "kısa bir özet yaz" asks for new text
    if not path or not m or not (file := read(path)):
        return None
    if file.get("truncated"):
        raise TooLongToEdit(f"{path} çok uzun olduğu için içinde değişiklik yapamıyorum; dosyada hiçbir değişiklik yapılmadı.")
    content, body = str(file.get("content", "")), re.sub(_FILE_RE.pattern + r"['’]?\w*(?:\s+dosyası\w*)?", " ", m.group(1), flags=re.IGNORECASE)
    for old, new in _pairs(body, content):
        spots = list(re.finditer(rf"(?<!\w){re.escape(old)}(?!\w)", content, re.IGNORECASE))
        if len(spots) == 1 and new:
            a, b = spots[0].span()
            return {"name": "write_note", "arguments": {"path": path, "content": content[:a] + new + content[b:]}}
    return None


def _pairs(body: str, content: str) -> list[tuple[str, str]]:
    """Possible (old text, new text) readings of the request, the longest old text first."""
    clean = lambda s: s.strip(" \n\t'\"“”‘’,:")
    dates = re.findall(_DATE, content, re.IGNORECASE)
    if re.search(r"tarih", body, re.IGNORECASE) and len(dates) == 1 and (new := re.search(rf"({_DATE})\s*$", clean(body), re.IGNORECASE)):
        return [(dates[0], new.group(1))]
    if len(parts := re.split(r"\s+yerine\s+", body, flags=re.IGNORECASE)) == 2:
        words = parts[0].split()
        return [(clean(" ".join(words[i:])), clean(parts[1])) for i in range(len(words))]
    words, pairs = body.split(), []
    for i in range(len(words)):
        for j in range(i + 1, len(words)):
            old, new = " ".join(words[i:j]), clean(" ".join(words[j:]))
            bare = re.sub(r"['’][yn]?[ıiuü]$", "", old)
            # Only a word in the accusative ("sütü", "25 Ocak'ı") is the thing to be replaced.
            stems = [bare] if bare != old else [old[:-2], old[:-1]] if re.search(r"[yn][ıiuü]$", old) else [old[:-1]] if re.search(r"[ıiuü]$", old) else []
            pairs += [(clean(s), new) for s in stems if len(clean(s)) > 1]
    return sorted(pairs, key=lambda p: -len(p[0]))


def correct(
    query: str, calls: list[dict[str, Any]], trace: list[dict[str, Any]], read: Read, previous: Sequence[str] = ()
) -> list[dict[str, Any]]:
    """The calls to propose instead of `calls`. `read` returns a file's content, or None if it does not exist.
    `previous` holds the user's earlier messages in this conversation."""
    if word := wanted_word(query):
        return [] if trace else [{"name": "search_files", "arguments": {"query": word}}]
    if any(c["name"] in ("write_note", "move_file", "create_folder") for c in calls) or not trace:
        if wanted := replacement(query, previous, read):
            return [] if any(t["tool"] == "write_note" for t in trace) else [wanted]
    if wanted := rename(query):
        done = any(t["tool"] == "move_file" for t in trace)
        return [] if done else [wanted]

    if calls and all(c["name"] == "move_file" and _wrong_move(query, c) for c in calls) and not _APPEND_RE.search(query):
        raise CannotPropose(
            "Neyi değiştireceğimi tam anlayamadım; dosyalarda hiçbir değişiklik yapılmadı. Şöyle yazabilirsiniz: "
            "“toplanti.md dosyasında 25 Ocak yerine 28 Ocak yaz” ya da “a.txt dosyasının adını b.txt yap”."
        )
    calls = [_as_asked(query, c) for c in calls if not _wrong_folder(query, c) and not _wrong_move(query, c) and not _undoes(c, trace)]
    calls = [_to_target(query, c) for c in calls]
    calls = [c for c in calls if not _repeats(c, trace)]
    seen = {_name(str(t["arguments"].get("path", ""))) for t in trace if t["tool"] == "read_text_file"}
    for call in calls:
        if call["name"] != "write_note":
            continue
        target = _name(str(call["arguments"].get("path", "")))
        for other in _FILE_RE.findall(query):  # what is written comes from another file: look at it first
            if _name(other) != target and _name(other) not in seen and read(other) is not None:
                return [{"name": "read_text_file", "arguments": {"path": other}}]
    fixes = {"write_note": lambda c: _with_result(query, _corrected_note(query, c, read), trace), "move_file": lambda c: _into_folder(query, c)}
    return [fixes[c["name"]](c) if c["name"] in fixes else c for c in calls]


def _to_target(query: str, call: dict[str, Any]) -> dict[str, Any]:
    """ "satis.csv dosyasını oku, toplamı ozet.md dosyasına yaz" must never write into satis.csv."""
    if call["name"] != "write_note":
        return call
    path = str(call["arguments"].get("path", ""))
    names = list(dict.fromkeys(_name(f) for f in _FILE_RE.findall(query)))
    if len(names) < 2 or re.search(r"dosyalarına", query, re.IGNORECASE):
        return call
    to = {_name(m.group(1)): m.group(1) for m in re.finditer(rf"({_FILE_RE.pattern})(?:['’]?y?[ae]\b|\s+(?:adlı\s+|isimli\s+)?(?:bir\s+)?dosya(?:sına|ya)\b)", query, re.IGNORECASE)}
    if len(to) == 1 and _name(path) in names and _name(path) not in to:
        return {**call, "arguments": {**call["arguments"], "path": next(iter(to.values()))}}
    return call


def _repeats(call: dict[str, Any], trace: list[dict[str, Any]]) -> bool:
    """The same text for the same file once more, with other spaces at its end."""
    if call["name"] != "write_note":
        return False
    same = lambda a: (_name(str(a.get("path", ""))), str(a.get("content", "")).strip())
    return any(t["tool"] == "write_note" and not t.get("is_error") and same(t["arguments"]) == same(call["arguments"]) for t in trace)


def _with_result(query: str, call: dict[str, Any], trace: list[dict[str, Any]]) -> dict[str, Any]:
    """The total or average that was just calculated has to stand in the note that was asked for."""
    kind = re.search(r"\b(toplam|ortalama)", query, re.IGNORECASE)
    sums = [t for t in trace if t["tool"] == "calculate" and not t.get("is_error")]
    content = call["arguments"].get("content")
    if not kind or not sums or not isinstance(content, str):
        return call
    try:
        value = json.loads(sums[-1].get("output") or "")["result"]
    except (ValueError, KeyError, TypeError):
        return call
    shown = f"{value:g}" if isinstance(value, float) and abs(value) < 1e6 else str(value)
    if re.sub(r"\D", "", shown) in re.sub(r"[.,\s]", "", content):
        return call
    lines = "" if not _APPEND_RE.search(query) else content.rstrip() + "\n"
    return {**call, "arguments": {**call["arguments"], "content": f"{lines}{kind.group(1).capitalize()}: {shown.replace('.', ',')}\n"}}


def _undoes(call: dict[str, Any], trace: list[dict[str, Any]]) -> bool:
    """Moving a file back to where it was a moment ago is never what the user asked for."""
    if call["name"] != "move_file":
        return False
    pair = (call["arguments"].get("source"), call["arguments"].get("destination"))
    return any(t["tool"] == "move_file" and (t["arguments"].get("destination"), t["arguments"].get("source")) == pair for t in trace)


def _wrong_move(query: str, call: dict[str, Any]) -> bool:
    """ "liste.txt'nin sonuna peynir ekle" or "tarihi 28 Ocak yap" asks for new text, not for another place or name."""
    asks_for_text = _APPEND_RE.search(query) or _EDIT_RE.search(query)
    return call["name"] == "move_file" and bool(asks_for_text) and not _MOVING_RE.search(query)


def _as_asked(query: str, call: dict[str, Any]) -> dict[str, Any]:
    """The names as the user typed them, a file is read (not listed), and "A klasörünün içine B klasörü" means A/B."""
    args = dict(call["arguments"])
    path = args.get("path")
    if not isinstance(path, str):
        return call
    files = list(dict.fromkeys(_FILE_RE.findall(query)))
    typed = next((f for f in files if f.casefold() == path.casefold()), None)
    if not typed and len(files) == 1 and "." in _name(path) and _name(files[0]) != _name(path):
        # "ödevler.txt" came back as "ödevlar.txt": a slip of the model, not another file
        if difflib.SequenceMatcher(None, _name(files[0]), _name(path)).ratio() >= 0.8:
            typed = files[0] if "/" in files[0] or "/" not in path else f"{path.rsplit('/', 1)[0]}/{files[0]}"
    if typed:
        args["path"] = typed
        if call["name"] == "list_files":
            return {"name": "read_text_file", "arguments": {"path": typed}}
    if call["name"] == "create_folder" and "/" not in path and (m := _INSIDE_RE.search(query)) and m.group(1).casefold() != path.casefold():
        if m.group(2).casefold() == path.casefold():
            args["path"] = f"{m.group(1)}/{path}"
    return {**call, "arguments": args}


def _wrong_folder(query: str, call: dict[str, Any]) -> bool:
    """A folder named like a file ("wifi.txt"), or a folder nobody mentioned while a file was asked for. Dropping the
    call makes the agent remind the model of the file that is still missing."""
    if call["name"] != "create_folder":
        return False
    path = str(call["arguments"].get("path", ""))
    if _FILE_RE.fullmatch(_name(path)):
        return True
    return bool(_FILE_RE.search(query)) and not re.search(r"klasör|dizin", query, re.IGNORECASE)


def _into_folder(query: str, call: dict[str, Any]) -> dict[str, Any]:
    """Moving "a.txt" to a folder "arsiv" that does not exist yet must not turn it into a file called "arsiv"."""
    source, target = (str(call["arguments"].get(k, "")) for k in ("source", "destination"))
    to_folder = re.search(r"klasör", query, re.IGNORECASE) and "." in _name(source) and "." not in _name(target)
    if not (to_folder and target):
        return call
    return {**call, "arguments": {**call["arguments"], "destination": f"{target.rstrip('/')}/{source.rsplit('/', 1)[-1]}"}}


def _corrected_note(query: str, call: dict[str, Any], read: Read) -> dict[str, Any]:
    args = dict(call["arguments"])
    new = args.get("content")
    if not isinstance(new, str) or not isinstance(args.get("path"), str):
        return call
    without_names = _FILE_RE.sub(" ", query)
    if _CREATE_RE.search(without_names) and not _CONTENT_RE.search(without_names):
        new = ""  # only an empty file was asked for
    if _APPEND_RE.search(query) and (old := read(args["path"])):
        if old.get("truncated"):
            raise TooLongToEdit(f"{args['path']} çok uzun olduğu için sonuna ekleme yapamıyorum; dosyada hiçbir değişiklik yapılmadı.")
        before = str(old.get("content", ""))
        if before.strip() and before.strip() not in new:
            new = f"{before.rstrip()}\n{new.strip()}\n"
    return {**call, "arguments": {**args, "content": new}}


def reader(call_tool: Callable[[str, dict[str, Any]], dict[str, Any]]) -> Read:
    """Reads through the sandboxed tool, so the folder limits apply here too."""

    def read(path: str) -> dict[str, Any] | None:
        result = call_tool("read_text_file", {"path": path, "max_chars": READ_LIMIT})
        if result.get("isError"):
            return None
        try:
            out = json.loads("".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"))
        except ValueError:
            return None
        return out if isinstance(out, dict) and "content" in out else None

    return read
