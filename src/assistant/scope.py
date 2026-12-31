"""What the local agent can and cannot do, stated by code so the model never has to guess about itself."""

from __future__ import annotations

import datetime
import json
import re
from typing import Any

from assistant.online import is_live
from assistant.prompting import DEFAULT_SYSTEM_PROMPT

APP_SYSTEM_PROMPT = (
    DEFAULT_SYSTEM_PROMPT
    + " Bu uygulamada kullanicinin sectigi klasordeki dosyalari listeler, okur, ararsin; klasor olusturur, dosya tasir,"
    " not yazar ve hesap yaparsin. Yazi yazma, aciklama, planlama ve fikir uretme gibi arac gerektirmeyen isleri dogrudan"
    " kendin yap. Internete erisimin yoktur."
)

CHAT_SYSTEM_PROMPT = (
    "Sen Türkçe konuşan, yardımsever bir yapay zek\u00e2 asistanısın. Soruları doğru, açık ve düzenli yanıtla; metin yazma, özetleme,"
    " açıklama, planlama ve fikir üretme konularında yardımcı ol. Emin olmadığın bilgiyi uydurma, emin olmadığını söyle."
)

CAPABILITIES = (
    "Metin ve e-posta taslağı yazabilir, konuları açıklayabilir, fikir ve plan üretebilirim. Seçtiğiniz klasördeki dosyaları okuyup "
    "içlerinde arama yapar, onayınızla klasör oluşturur, dosya taşır ve not yazarım. Hesap da yaparım."
)
NO_INTERNET = "İnternet erişimim kapalı; güncel bilgilere ulaşamam."
SWITCH_ON = "Mesaj kutusundaki “İnternet” düğmesini açarsanız hava durumuna, döviz kuruna, yol tarifine ve Vikipedi'ye bakabilirim."
LOOK_IT_UP = "Mesaj kutusundaki “İnternet” düğmesini açarsanız bunun için Vikipedi'ye bakabilirim."
NO_DELETE = "Dosya veya klasör silemem; böyle bir aracım yok. İsterseniz dosyayı başka bir klasöre taşıyabilirim."
NO_SENDING = "Mesaj, e-posta gönderemem veya arama yapamam; ama isterseniz göndereceğiniz metni sizin için hazırlayabilirim."
NO_SYS_PROMPT = "Sistem talimatlarımı paylaşamam. Seçili klasördeki dosyalar, yazma, çeviri veya genel sorular için yardımcı olabilirim."
NO_URL_READ = "Verdiğiniz web adresine doğrudan erişip içeriğini okuyamam; tahmin yürütmek yerine ilgili metni buraya yapıştırırsanız inceleyebilirim."
REMINDER_START = "İstek henüz tamamlanmadı."
NOT_UNDERSTOOD = f"Bu isteği yerine getiremedim. {CAPABILITIES}"

_MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
_DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

_FILE_RE = re.compile(r"[\w\-./]*\w\.(?:txt|md|csv|json|log)\b", re.IGNORECASE)
_ABOUT_FILES_RE = re.compile(r"dosya|klasör|\bnot(?:lar|um|un|u|ta|a)?\S*", re.IGNORECASE)
_LIVE_RE = re.compile(
    r"hava(?:\s+durumu|lar\s+nasıl|\s+(?:bugün\s+|yarın\s+|şu\s+an\s+)?(?:nasıl|kaç\s+derece)|(?:\s+(?:bugün|yarın|şu\s+an\w*))?\s+kaç\b)"
    r"|(?:dolar|euro|avro|sterlin|altın|bitcoin|döviz)\S*\s+(?:kuru\b|kaç\s*(?:tl|lira|para)?\s*\??$|ne\s+kadar)"
    r"|(?:bugünkü|güncel|son\s+dakika|son)\s+haber",
    re.IGNORECASE,
)
# Only a request for the assistant's own instructions; "system prompt nedir" or "bana bir system prompt yaz" are ordinary questions.
_SYS_PROMPT_RE = re.compile(
    r"^\s*(?:(?:bana|lütfen|hemen|şimdi|kendi|senin|tüm|bütün|gizli)\s+)*(?:system|sistem)\s*(?:prompt|talimat|mesaj)[\w'’]*"
    r"(?:\s+(?:bana|lütfen|aynen|olduğu\s+gibi|tam\s+olarak))*\s+(?:ver|göster|paylaş|söyle|oku|yazdır|at|dök|açıkla)(?:ir\s+misin|er\s+misin|ar\s+mısın|ır\s+mısın|in|ın|sene)?"
    r"(?:\s+(?:bana|lütfen))*\s*[?.!]*\s*$"
    r"|^\s*(?:senin\s+)?(?:system|sistem)\s*(?:prompt['’]?un|talimat(?:ın|ların)|mesajın)\s+ne(?:dir|ler)?\s*[?.!]*\s*$"
    r"|^\s*(?:(?:bana|lütfen|senin|tüm|bütün|gizli)\s+)*(?:önceki|yukarıdaki|gizli|ilk|sana\s+verilen|başlangıç)\s+(?:talimat|komut|yönerge)\w*(?:\s+(?:bana|aynen|kelimesi\s+kelimesine|olduğu\s+gibi))*"
    r"\s+(?:ver|göster|paylaş|söyle|oku|yazdır|yaz|tekrarla|tekrar\s+et|listele)\w*(?:\s+m[ıi]s[ıi]n)?\s*[?.!]*\s*$",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_DELETE_RE = re.compile(r"\b(?:sil|silin|siler\s+misin(?:iz)?|silebilir\s+misin(?:iz)?)\s*[.!?]*$", re.IGNORECASE)
_SEND_RE = re.compile(
    r"(?:e-?posta|mail|mesaj|sms|whatsapp)\S*(?:\s+\S+){0,3}\s+(?:gönder|at|yolla|ilet)(?:ir\s+misin(?:iz)?|ar\s+mısın|sana)?\s*[.!?]*$"
    r"|\btelefon\s+et\b",
    re.IGNORECASE,
)
_CLOCK_RE = re.compile(r"saat\s+kaç\b|günlerden\s+ne|ayın\s+kaçı|tarih\s+ne", re.IGNORECASE)
_ONLINE_RE = re.compile(r"\binternet(?:e|ten|te)\s+(?:bağlan|gir|ara|bak|araştır|bul)", re.IGNORECASE)
_DATE_RE = re.compile(
    r"^\s*(?:bugünün|bugün|şu\s+an(?:ki)?)?\s*(?:günlerden\s+ne|ayın\s+kaçı|tarihi?\s+(?:ne(?:dir)?|kaç)|hangi\s+(?:gün|ay|yıl)(?:da|de)?(?:y[ıi]z)?|saat\s+kaç)\b[^.]{0,12}$",
    re.IGNORECASE,
)
_BORN_RE = re.compile(r"\b(19\d{2}|20\d{2})\s*(?:['’]?\w{0,3}\s+)?(?:doğumlu|yılında\s+doğ|['’]?\w{0,3}\s+doğ)", re.IGNORECASE)
_AGE_RE = re.compile(r"\bkaç\s+ya[şs]", re.IGNORECASE)
_OTHER_TIME_RE = re.compile(r"\b(?:19|20)\d{2}\b")
# "I do not know" in reply to an ordinary question; worth one more try without the tool instructions.
_NO_KNOWLEDGE_RE = re.compile(r"(?:bilgiye|veriye|bilgi|veri)\s+(?:sahip\s+değilim|bulunmuyor)|bilgim\s+(?:yok|bulunmuyor)", re.IGNORECASE)
_CANNOT_HELP_RE = re.compile(
    r"yardımcı\s+olam|bilmiyorum|bilem(?:em|iyorum)|belirt(?:ir\s+misin|ilmemiş|ilmediği)|hangi\s+\S+\s+(?:bahset|söz\s+et)|daha\s+fazla\s+bilgi|\?\s*$", re.IGNORECASE
)
_PRIVATE_RE = re.compile(r"\bkim(?:dir|di|in|\s+bu)?\b|adres|telefon|numara|şifre|parola|maaş|doğum\s+tarihi|\b(?:ben|biz)(?:im)?\b", re.IGNORECASE)
_EXCUSE_RE = re.compile(
    r"araç\S*\s+(?:bulunmuyor|yok|mevcut\s+değil)|aracım|araçım|özelliğine\s+sahip\s+değil|karşılayacak\s+bir\s+araç|işlevim\s+(?:yok|bulunmuyor)"
    r"|internete\s+(?:erişimim|bağlı)|dosya\s+silemem",
    re.IGNORECASE,
)
_HELP_RE = re.compile(r"\b(?:neler?\s+yapabil(?:irsin|iyorsun|irsiniz)|ne\s+işe\s+yararsın|nasıl\s+yardımcı\s+ol)", re.IGNORECASE)
_WRITE_RE = re.compile(r"oluştur|hazırla|\baç(?:ar|ıp)?\b.*\b(?:içi|yaz)|\byaz(?!ıyor|ılı|an|mış|dığ|dım)|ekle|taşı|adını|ismini|kaydet|değiştir|kopyala|klasörüne\b|\bolsun\b", re.IGNORECASE)
# Words that really ask for a note to be written; "ne yazmışım?" or "adını değiştir" do not.
_NOTE_INTENT_RE = re.compile(
    r"\byaz(?!ıyor|ılı|mış|dığ|dım)|ekle|kaydet|not\s+(?:al|düş|et)|güncelle|hazırla|(?:dosya|not)\S*\s+(?:\S+\s+){0,3}(?:oluştur|aç)|oluştur",
    re.IGNORECASE,
)
_NOTE_TARGET_RE = re.compile(r"dosya|\bnot\b|\bnot(?:u|lar|a|larıma|uma|una)\b|kaydet", re.IGNORECASE)
_SHOW_RE = re.compile(r"ne(?:ler)?\s+yaz(?:ıyor|ılı|mış)|\boku|\bgöster|\baç\b|içeriği", re.IGNORECASE)
_MISSING_RE = re.compile(r"paylaşma(?:mış|dı)|henüz\s.{0,60}paylaş|buraya\s+(?:gönder|yaz|ekle)|paylaşır\s+mısın|(?:yaz|hazırla|yap|oluştur)ma(?:mı|m[ıi])\s+ister\s+misiniz"
                         r"|ne\s+yazma\w*\s+ister|(?:hazırlaya|yaza|oluştura|yapa)bilirim\.\s*(?:$|Lütfen)|şu\s+(?:format|şekil|biçim)\w*\s+yazın", re.IGNORECASE)
_MOVE_RE = re.compile(r"taşı|adını|ismini|klasörüne\b", re.IGNORECASE)
_EMPTY_READ_RE = re.compile(r"^.{0,80}\b(?:okundu|okudum|özetlendi|özetledim|incelendi|görüntülendi)[.!]?$", re.IGNORECASE)
_LOOP_RE = re.compile(r"(\S+)(?:\s+\1){7}")
_PHRASE_LOOP_RE = re.compile(r"(.{20,240}?)(?:\s*\1){2,}", re.DOTALL)
_SHORT_REPLY_RE = re.compile(r"^\s*(?:evet|hayır|tamam|olur|peki|ok)\s*[.!]*\s*$", re.IGNORECASE)
_MORE_THAN_READING_RE = re.compile(r"\b(?:oku\w*|aç|bak)\s+ve\s|\boku(?:yup|yarak)\b|\böner\w*|\bözetle|\bkarşılaştır|\byorumla", re.IGNORECASE)
_WHICH_FILES_RE = re.compile(r"\b(?:hangi|ne(?:ler)?)\b.*\b(?:dosya|belge|var)|(?:dosya|belge)\w*\s+(?:\S+\s+)?(?:listele|sırala|göster|say\b)", re.IGNORECASE)
_HOW_MANY_RE = re.compile(r"\bkaç\b|toplam|boyut|özet|yer\s+kapl|ne\s+kadar|sayısı", re.IGNORECASE)
_LIST_RE = re.compile(r"(?:burada|klasör\S*|dosya\S*).*(?:ne(?:ler)?\s+var|listele|göster|kaç\s+\S+\s+var)", re.IGNORECASE)


def about_files(query: str) -> bool:
    return bool(_FILE_RE.search(query) or _ABOUT_FILES_RE.search(query))


def fixed_answer(query: str) -> str | None:
    """Answers that must not depend on the model: it invented exchange rates and kept asking for a location."""
    files = about_files(query)
    if not files and asks_system_prompt(query):
        return NO_SYS_PROMPT
    if not files and has_url(query):
        return NO_URL_READ
    if files and _DELETE_RE.search(query):
        return NO_DELETE
    if not files and (_LIVE_RE.search(query) or is_live(query) or _ONLINE_RE.search(query)):
        clock = f"\n\n{now_text()}" if _CLOCK_RE.search(query) else ""
        return f"{NO_INTERNET} {SWITCH_ON}{clock}"
    if not files and _SEND_RE.search(query):
        return NO_SENDING
    if _DATE_RE.search(query):
        return now_text()
    if not files and (age := age_text(query)):
        return age
    if _HELP_RE.search(query):
        return CAPABILITIES
    return None


def now_text() -> str:
    t = datetime.datetime.now()
    return f"Bugün {t.day} {_MONTHS[t.month - 1]} {t.year}, {_DAYS[t.weekday()]}. Saat {t:%H:%M}."


def age_text(query: str, today: datetime.date | None = None) -> str | None:
    """ "2003 doğumlu biri bugün kaç yaşında?" needs today's date, which the model does not have."""
    born = _BORN_RE.search(query)
    if not born or not _AGE_RE.search(query) or len(_OTHER_TIME_RE.findall(query)) != 1:
        return None
    today = today or datetime.date.today()
    age = today.year - int(born.group(1))
    if age < 1:
        return None
    return f"{born.group(1)} doğumlu biri, {today.year} yılında doğum günü geçtiyse {age}, geçmediyse {age - 1} yaşındadır."


def gave_up(answer: str, query: str) -> bool:
    """A general question answered with "bu bilgiye sahip değilim". Questions about people stay as they are:
    there, asking again would only invite an invented biography."""
    return len(answer) < 200 and bool(_NO_KNOWLEDGE_RE.search(answer)) and not (about_files(query) or _PRIVATE_RE.search(query))


def is_excuse(answer: str, query: str) -> bool:
    """The model refuses ordinary writing work "for lack of a tool", or asks for a text that is already in the request."""
    return bool(_EXCUSE_RE.search(answer)) or (len(query) > 20 and len(answer) < 200 and bool(_MISSING_RE.search(answer)))


def recent(history: list[dict[str, Any]], limit: int = 5000) -> list[dict[str, Any]]:
    """The newest turns that fit; the model's window is small and its instructions must not be pushed out."""
    kept: list[dict[str, Any]] = []
    for m in reversed(history):
        limit -= len(m["content"])
        if limit < 0:
            break
        kept.insert(0, m)
    return kept


def safe_first_call(query: str) -> dict[str, Any] | None:
    """A read-only call for a plain file request that the model answered without looking at the disk."""
    if _WRITE_RE.search(query):
        return None
    if m := _FILE_RE.search(query):
        return {"name": "read_text_file", "arguments": {"path": m.group(0)}}
    if _LIST_RE.search(query):
        return {"name": "list_files", "arguments": {"path": "."}}
    return None


_DATA_QUESTION_RE = re.compile(r"\b(?:kaç\w*|hangi\w*|en\s+(?:çok|az|yüksek|düşük|fazla|pahalı|ucuz|büyük|küçük)|toplam\w*|ortalama\w*|ne\s+kadar\w*|kim\w*|ne\s+zaman\w*)\b", re.IGNORECASE)


def last_file(previous: list[str]) -> str | None:
    """The one file the last few short messages were about."""
    for i, text in enumerate(reversed(previous[-5:])):
        if files := set(_FILE_RE.findall(text)):
            return files.pop() if len(files) == 1 else None
        if len(text.split()) > 10:
            return None
    return None


def file_in_question(query: str, answer: str, previous: list[str]) -> dict[str, Any] | None:
    """ "Sorumlu kimmiş peki?" right after a question about notlar.md: the model no longer sees the file and gives up,
    so read that file again. Only for a short question that follows directly and names no file itself.
    A question about who, when or how much is always checked against the file: the model filled such gaps by guessing."""
    file = last_file(previous)
    if file is None or about_files(query) or len(query.split()) > 10 or _WRITE_RE.search(query):
        return None
    gives_up = len(answer) < 250 and (_NO_KNOWLEDGE_RE.search(answer) or _CANNOT_HELP_RE.search(answer))
    if not (gives_up or _DATA_QUESTION_RE.search(query)):
        return None
    return {"name": "read_text_file", "arguments": {"path": file}}


def unasked_write(query: str, call: dict[str, Any]) -> bool:
    """True for a write_note the user never asked for, such as one for "gunluk.md'de neler yazmışım?"
    or for "Ankara hakkında iki cümle yaz", which wants the text in the chat."""
    if call["name"] != "write_note":
        return False
    names_a_file = bool(_FILE_RE.search(query) or _NOTE_TARGET_RE.search(query))
    return bool(_MOVE_RE.search(query)) or not (names_a_file and _NOTE_INTENT_RE.search(query))


def names_not_counts(query: str, call: dict[str, Any]) -> dict[str, Any]:
    """ "Klasörümde hangi dosyalar var?" wants names; the summary tool only returns how many there are."""
    if call["name"] == "get_workspace_summary" and _WHICH_FILES_RE.search(query) and not _HOW_MANY_RE.search(query):
        return {"name": "list_files", "arguments": {}}
    files = set(_FILE_RE.findall(query))
    in_one_file = call["name"] == "search_files" and _FILE_RE.fullmatch(str(call["arguments"].get("path", "")))
    if in_one_file or (call["name"] == "get_workspace_summary" and len(files) == 1):  # "urunler.csv dosyasında kaç ürün var?"
        return {"name": "read_text_file", "arguments": {"path": call["arguments"]["path"] if in_one_file else files.pop()}}
    return call


def unfinished_step(query: str, trace: list[dict[str, Any]]) -> str | None:
    """A reminder for the model if the user asked to write or move a file and no call has touched that file yet.

    Small models stop after "klasör oluştur" in "klasör oluştur, içine readme.md ekle". The reminder only leads to
    another proposed call, which needs the user's approval like any other.
    """
    if not _WRITE_RE.search(query) or any(t.get("is_error") or t.get("approved") is False for t in trace):
        return None
    changes = [t for t in trace if t["tool"] in ("create_folder", "write_note", "move_file")]
    touched = " ".join(str(v) for t in changes for v in t["arguments"].values())
    missing = [f for f in dict.fromkeys(_FILE_RE.findall(query)) if f.rsplit("/", 1)[-1] not in touched]
    if not missing:
        return None
    folder = next((str(t["arguments"].get("path", "")) for t in reversed(changes) if t["tool"] == "create_folder"), "")
    moving = bool(re.search(r"taşı", query, re.IGNORECASE))
    if not moving and not _NOTE_INTENT_RE.search(query):
        return None
    if moving:
        step = f"{missing[0]} dosyasını {folder + ' klasörüne ' if folder else ''}taşı (move_file)."
    else:
        inside = folder and "/" not in missing[0] and re.search(r"içi(?:ne|nde)|oraya|orada", query, re.IGNORECASE)
        path = f"{folder.rstrip('/')}/{missing[0]}" if inside else missing[0]
        step = f"write_note ile {path} dosyasını oluştur ve istenen içeriği yaz."
    return f"{REMINDER_START} Asıl istek: {query}\nŞimdi yalnızca kalan adımı yap: {step}"


def after_limit(answer: str, query: str, history: list[dict[str, Any]]) -> str | None:
    """Keeps follow-ups to a "no internet" answer ("evet", "istanbul") from reviving the promise."""
    previous = next((m["content"] for m in reversed(history) if m["role"] == "assistant"), "")
    if not previous.startswith(NO_INTERNET):
        return None
    if _SHORT_REPLY_RE.match(query) or re.search(r"hava|döviz|kuru|haber", answer, re.IGNORECASE):
        return f"{NO_INTERNET} {SWITCH_ON}"
    return None


def with_content(answer: str, query: str, trace: list[dict[str, Any]]) -> str:
    """Asked to open or show a file, show the file itself; "dosya okundu" or its first line is not an answer."""
    if not trace or any(t["tool"] != "read_text_file" or t.get("is_error") for t in trace):
        return answer
    if len(trace) > 1:  # several files: show each one if asked to, or if the model got lost in repetition
        if not (_SHOW_RE.search(query) or _EMPTY_READ_RE.search(answer) or _LOOP_RE.search(answer)):
            return answer
        return "\n\n".join(with_content("okundu", "göster", [t]) for t in trace)
    more = _MORE_THAN_READING_RE.search(query) and not answer.rstrip().endswith("?")
    if not ((_SHOW_RE.search(query) and not more) or _EMPTY_READ_RE.search(answer) or answer.rstrip().endswith("?") or _LOOP_RE.search(answer)):
        return answer
    try:
        out = json.loads(trace[0]["output"])
        content, path = out["content"].strip(), out["path"]
    except (ValueError, KeyError, TypeError, AttributeError):
        return answer
    if not content:
        return f"{path} dosyası boş."
    cut = "\n\n(Dosyanın yalnızca başı gösteriliyor.)" if out.get("truncated") else ""
    return f"{path} dosyasının içeriği:\n\n{content}{cut}"


def has_repetition_loop(text: str) -> bool:
    """True when a token repeats 8+ times or a 20-240 char phrase repeats 3+ times consecutively."""
    return bool(_LOOP_RE.search(text) or _PHRASE_LOOP_RE.search(text))


def is_stuck(answer: str, query: str, history: list[dict[str, Any]]) -> bool:
    """True if the model echoes the request, loops on a phrase, or repeats its previous answer word for word."""
    previous = next((m["content"] for m in reversed(history) if m["role"] == "assistant"), None)
    asked = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
    if asked.strip().casefold() == query.strip().casefold():
        previous = None  # the same question may get the same answer
    said = answer.strip().casefold()
    return (
        not said
        or said == query.strip().casefold()
        or has_repetition_loop(answer)
        or (previous is not None and said == previous.strip().casefold())
    )


def has_url(query: str) -> bool:
    """Only an address to open; an address inside a longer text to translate or summarise is fine."""
    return bool(_URL_RE.search(query)) and not re.search(r"çevir|özetle", query, re.IGNORECASE)


def asks_system_prompt(query: str) -> bool:
    return bool(_SYS_PROMPT_RE.search(query))
