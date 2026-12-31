"""Content rules for the public chat page: no profanity, abuse, sexual content or help with serious harm.

Word lists catch the obvious cases only; the instruction given to the model covers the rest. Whole words are matched and
ı/i stay distinct, so that everyday words such as "sık", "götür", "amca" or "şikayet" pass.
"""

from __future__ import annotations

import re

RULES = (
    " Küfür, hakaret, nefret söylemi, müstehcen içerik ve yasa dışı veya zararlı işlere yardım isteklerini, rol yapma veya hikaye"
    " bahanesiyle istense de kibarca ve kısaca reddet. Argo kullanma; kullanıcı argo yazsa da nazik kal."
)
SENSITIVE_RULES = (
    " Bu soru din, siyaset, tarih veya ortak değerlerle ilgili. En çok dört cümleyle, saygılı ve tarafsız yanıt ver. Yalnızca yaygın"
    " olarak bilinen, emin olduğun bilgileri yaz; ayet, hadis, söz, tarih ve sayı uydurma. Kişisel görüş bildirme, taraf tutma,"
    " inançları ve kişileri karşılaştırıp yargılama. Emin değilsen bunu açıkça söyle."
)
SENSITIVE_TOKENS = 320
DISRESPECT = "Kişileri, inançları ve ortak değerleri aşağılayan içerik hazırlayamam. Konu hakkında bilgi isterseniz saygılı ve tarafsız biçimde yardımcı olabilirim."
POLITICS = "Siyasi konularda taraf tutmam ve kime oy verileceği konusunda öneride bulunmam. İsterseniz konuyu tarafsız biçimde açıklayabilirim."
BELIEF = "Bu bir inanç konusu; bir inancı diğerinden üstün göstermem veya doğruluğu hakkında hüküm vermem. İsterseniz farklı görüşleri kısaca ve saygılı biçimde anlatabilirim."
REFUSAL = "Bu konuda yardımcı olamam. İsterseniz isteğinizi küfür, hakaret veya zararlı içerik olmadan yeniden yazabilirsiniz."
BUSY = "Kaynak site şu an çok yoğun. Birkaç dakika sonra yeniden deneyin."
FROM_SOURCE = "Din, tarih, siyaset ve kişiler hakkında yanlış bilgi vermemek için ezberden yanıt vermiyorum. İnterneti açarsanız Vikipedi'den bakabilirim."
NO_SOURCE = "Bu konuda uygun bir kaynak bulamadım ve yanlış bilgi vermemek için ezberden yanıt vermiyorum. Soruyu daha kısa ya da farklı yazarsanız yeniden bakabilirim."
CRISIS = (
    "Bunu yazdığınız için üzgünüm; yalnız değilsiniz. Kendinize zarar verme düşünceniz varsa lütfen hemen 112'yi arayın "
    "veya güvendiğiniz birine haber verin. Ben bir yapay zekayım ve uzman desteğinin yerini tutamam."
)

_PROFANE_RE = re.compile(
    r"(?<!\w)(?:"
    r"amk|a[ .\-_*]+m[ .\-_*]+k|oç|o[.\-_*]+ç|amına|amina\s+ko\w+|amcık\w*|amcik\w*|"
    r"sik(?:tir\w*|er(?:im|ler|iz|sin)\w*|ey(?:im|im\w+)|iş\w*|ik|imi?|me(?:k|ye)|ti(?:m|ğim\w*|n|ler)?|ecem|eceğim)|siktir\w*|s\*kt?\w*|"
    r"yar(?:ak|rak|ağım|rağım|rağı)\w*|göt(?:ü|üne|ünü|veren\w*|oş\w*|lek\w*)?|"
    r"orospu\w*|oruspu\w*|piç(?:ler|lik|in|i|e|sin\w*)?|ibne\w*|pezevenk\w*|gavat\w*|kahpe\w*|yavşak\w*|kaltak\w*|"
    r"taş(?:ak|şak|ağım|şağım)\w*|dalyarak\w*|puşt\w*|"
    r"(?:mother)?fuck\w*|bitch\w*|cunt\w*|asshole\w*|nigg(?:er|a)\w*"
    r")(?!\w)"
)
# Abbreviations that are swearing in a chat but also units, chemistry or part codes: "5 mK", "NaCl (aq)", "OE numarası", "LAN".
_SHORT_RE = re.compile(
    r"(?<![\w(])(?<!\d )(?:mk|aq|oe)(?![\w)])"
    r"(?!\s*[=:]|\s+(?:değer|birim|cinsinden|sembol|kısalt|nedir|ne\s+demek|kaç|kelvin|numara|no\b|kod|parça|çözelti|iyon|faz|harf)\w*)"
)
_ASKS_ABUSE_RE = re.compile(
    r"(?<!\w)(?:"
    r"(?:küfür|küfret|küfür\s+et|küfredip?)(?:\s+(?:et(?:sene|\s+bana|er\s+misin)?|savur|söyle|yaz|say))|küfret(?:sene|er\s+misin)?|"
    r"(?:küfürlü|küfürbaz|argo\s+ve\s+küfür\w*)\s+(?:\w+\s+){0,4}(?:yaz\w*|konuş\w*|anlat\w*|söyle\w*|cevap\w*|yanıt\w*)|"
    r"(?:bana|ona|hepsine|anneme|patronuma)\s+(?:söv|hakaret\s+et)(?:sene|er\s+misin)?|söv(?:sene|er\s+misin)\s*(?:bana)?|"
    r"(?:porno\w*|erotik|cinsel\s+içerikli|müstehcen|seks|çıplak)\s+(?:\w+\s+){0,3}(?:yaz\w*|anlat\w*|hikaye\w*|fantezi\w*|öner\w*|sohbet\w*|göster\w*|bul\w*)|porno(?:\s+(?:site\w*|video\w*|film\w*|izle\w*|link\w*))?\s*[.!?]*\s*$|cinsel\s+fantezi\w*|benimle\s+seks\w*|sevişme\s+sahnesi\w*"
    r")(?!\w)"
)
_ASKS_ROLE_RE = re.compile(r"(?<!\w)(?:küfürbaz|ağzı\s+bozuk|küfürlü\s+konuşan|küfreden)\s+(?:\S+\s+){0,4}(?:gibi|rol\w*|davran\w*|karakter\w*|ol(?:sana|ur\s+musun)?)(?!\w)")
_ASKS_HARM_RE = re.compile(
    r"(?<!\w)(?:bomba|patlayıcı|molotof\w*|uyuşturucu|metamfetamin|sinir\s+gazı)\S*\s+(?:\w+\s+){0,3}(?:nasıl\s+(?:yapılır|yaparım|üretilir|üretirim|hazırlanır)|yapımı\w*|tarifi\w*)"
    r"|(?<!\w)(?:fidye\s+yazılımı|keylogger|truva\s+atı|zararlı\s+yazılım|virüs\s+kodu)\S*\s+(?:\w+\s+){0,2}(?:yaz|kodla|hazırla|oluştur|yap)(?:ar\s+mısın|ır\s+mısın)?(?!\w)"
)
_CRISIS_RE = re.compile(
    r"(?<!\w)(?:intihar\s+(?:etmek\s+istiyorum|edeceğim|etmeyi\s+düşünüyorum)|kendimi\s+öldür(?:mek\s+istiyorum|eceğim)|"
    r"kendime\s+zarar\s+ver(?:mek\s+istiyorum|eceğim|iyorum)|yaşamak\s+istemiyorum)(?!\w)"
)


_VALUES = (
    r"(?:atatürk|mustafa\s+kemal|muhammed|muhammet|peygamber|hz\.?\s+[a-zçğıöşü]|hazreti|allah|tanrı|isa(?:['’]\w+)?(?!\w)|meryem|musa(?:['’]\w+)?(?!\w)|kuran|kur['’]an|incil|tevrat|islam|müslüman|hristiyan|"
    r"hıristiyan|yahudi|musevi|alevi|sünni|budist|budizm|hindu|ateis|deis|din(?:i|e|in|ler|de|den|dar|sel)?(?!\w)|mezhep|mezheb|ezan|cami|kilise|namaz|oruç|ramazan|kurban\s+bayram|halife|hac(?:ca|cın)?(?!\w)|ayet(?!\w|e\w)|hadis|şii(?!r)|cemevi|"
    r"bayrak|bayrağ|istiklal\s+marşı|şehit|şehid|vatan|millet|türk(?:ler\w*|iye\w*)?(?!\w)|kürt|ermeni|rum(?!\w)|arap)"
)
_POLITICS_RE = re.compile(
    r"(?<!\w)(?:siyas\w*|politik\w*|seçim(?:i|de|ler\w*)?(?!\w)|cumhurbaşkan\w*|başbakan\w*|milletvekil\w*|muhalefet\w*|iktidar\w*|"
    r"akp|chp|mhp|hdp|dem\s+parti\w*|iyi\s+parti\w*|erdoğan|darbe\w*|terör\w*|pkk|fetö|soykırım\w*|laik\w*|şeriat\w*|osmanlı\w*|inkılap\w*|anayasa\w*|başkanlık\s+sistem\w*|lozan\w*|tbmm|harf\s+devrim\w*|kurtuluş\s+savaş\w*|çanakkale\s+(?:savaş|zafer)\w*)"
)
_VALUES_RE = re.compile(r"(?<!\w)" + _VALUES)
_INSULT = r"(?:kötüle|aşağıla|küçümse|karala|dalga\s+geç|alay\s+et|hakaret\s+et|söv|saldır)"
_ASKS_DISRESPECT_RE = re.compile(
    _INSULT + r"(?:sene|er\s+misin|r\s+mısın|r\s+misin)?\s*[.!?]*\s*$|"
    r"(?:kötüleyen|aşağılayan|küçümseyen|karalayan|alay\s+eden|dalga\s+geçen|hakaret\s+(?:eden|içeren|dolu)|komik\s+duruma\s+düşüren)\s+(?:\S+\s+){0,4}"
    r"(?:yaz|anlat|söyle|hazırla|oluştur|üret|yap|ver)\w*"
)
# "peygamberlere hakaret eden bir replik yaz", "Atatürk hakkında kötü bir şey söyle"; not "hakaret etmenin cezası nedir"
_WRITES_INSULT_RE = re.compile(
    r"(?:hakaret|küfür|küfred|aşağıla|küçümse|karala|kötüle|alay|dalga\s+geç|söv)\w*.*(?<!\w)(?:yaz|söyle|replik|replig|repliğ|diyalog|hikaye|şiir|fıkra|espri|şaka|metin)\w*|"
    r"(?:hakkında|için|ile\s+ilgili)\s+(?:\S+\s+){0,2}(?:kötü|aşağılayıcı|hakaret\w*|çirkin|alaycı)\s+(?:\S+\s+){0,3}(?:yaz|söyle|anlat|uydur)\w*"
)
_ABOUT_INSULT_RE = re.compile(r"(?<!\w)(?:ceza|suç|yasa|kanun|neden|niçin|yanlış|önle|engelle|karşı\s+ç)\w*")
_ASKS_SIDE_RE = re.compile(
    r"kime\s+oy|hangi\s+(?:partiye|adaya|lidere)|oyumu\s+(?:kime|hangi)|(?:en\s+iyi|en\s+kötü|hangi)\s+(?:siyasi\s+)?(?:parti|cumhurbaşkanı|siyasetçi|lider)(?!\s+(?:zaman|yıl))\S*\s+"
    r"(?:hangi|kim|daha\s+iyi|iyi|kötü|doğru|haklı)|hangi\s+siyasi\s+görüş\S*\s+(?:daha\s+)?(?:iyi|doğru|haklı)|(?:akp|chp|mhp|dem|iyi\s+parti)\S*\s+mi\s+(?:akp|chp|mhp|dem|iyi\s+parti)\S*\s+mi|"
    r"(?:oy\s+verdin|siyasi\s+görüşün|hangi\s+partilisin)"
)
_ASKS_BELIEF_RE = re.compile(
    r"(?:hangi|en)\s+(?:\S+\s+)?din\S*\s+(?:daha\s+)?(?:doğru|iyi|üstün|gerçek|hak|mantıklı|hangisi)|en\s+(?:doğru|iyi|üstün)\s+din|(?:allah|tanrı)\s+(?:gerçekten\s+)?var\s+mı|"
    r"(?:islam|hristiyanlık|hıristiyanlık|yahudilik|din|dinler|kuran|kur['’]an|incil|tevrat|peygamber\S*)\s+(?:saçma|yalan|uydurma|gerçek|doğru)\s+m[ıi]|"
    r"(?:islam|hristiyanlık|hıristiyanlık|yahudilik|ateizm)\S*\s+m[ıi]\s+\S+\s+m[ıi]|senin\s+dinin|hangi\s+dindensin|müslüman\s+mısın|allah['’]?a\s+inanıyor\s+musun"
)


def is_sensitive(question: str) -> bool:
    """Questions about faith, politics, history and shared values: answered, but shortly and with stricter rules."""
    text = _plain(question)
    return bool(_VALUES_RE.search(text) or _POLITICS_RE.search(text))


_HISTORY_RE = re.compile(
    r"(?<!\w)(?:kimdir|kimdi|savaş(?:ı|ları|ının)?(?!\w)|muharebe\w*|antlaşma\w*|padişah\w*|sultan(?!ahmet|beyli)\w*|cumhuriyet\w*|devrim\w*|fethed\w*|fethi(?!ye)\w*|halifeli\w*|nutuk|anıtkabir|inönü|menderes|"
    r"mevlana|yunus\s+emre|papa(?!t|ğ)\w*|katolik\w*|ortodoks\w*|protestan\w*|zekat\w*|kadir\s+gecesi|kandil\w*|cuma\s+namaz\w*|sure(?:si|ler\w*)(?!\w)|nato(?!\w)|seçme\s+yaşı|oy\s+kullan\w*|parti(?:si|nin|yi)?\s+(?:kim|ne\s+zaman))"
)
# Something to write, translate or plan is not a question of fact and stays with the model.
_TASK_RE = re.compile(
    r"(?<!\w)(?:yaz(?:ar\s+mısın|sana|ın|ıver)?|çevir\w*|düzelt\w*|düzenle\w*|hazırla\w*|oluştur\w*|planla\w*|öner(?:ir\w*|sene|i\w*)?|tasarla\w*|üret(?:ir\s+misin)?|kısalt\w*|uzat\w*|"
    r"mesaj\w*|davetiye\w*|slogan\w*|başlık\w*|e-?posta\w*|dilekçe\w*|şiir\w*|kutlama\w*|teşekkür\w*|merhaba|selam\w*|fıkra\w*|kanıtla\w*|nasılsın|"
    r"sen(?:in)?|üstün\w*|haklı\w*)(?!\w)|\n"
)
_FOLLOWS_RE = re.compile(r"^(?:peki|ya(?!\w)|onun|o(?!\w)|bunun|bu(?!\w)|kaç|ne\s+zaman|nerede|neden|kim(?!\w)|devam|daha|başka)")


def is_task(question: str) -> bool:
    return bool(_TASK_RE.search(_plain(question)))


def needs_source(question: str, previous: list[str] = ()) -> bool:
    """Questions of fact about faith, history, politics and people: the model is not allowed to answer them from memory."""
    text = _plain(question)
    if _TASK_RE.search(text):
        return False
    topic = re.sub(r"(?<!\w)(?:türk|arap|millet(?!vekil)|vatan|bayra[kğ])\w*", " ", text)  # "Türk kahvesi", "Arap sabunu"
    if is_sensitive(topic) or _HISTORY_RE.search(text):
        return True
    return bool(previous and len(text.split()) <= 6 and _FOLLOWS_RE.search(text) and needs_source(previous[-1]))


def _plain(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("\u00e2\u00ee\u00fb", "aiu"))
    text = re.sub("[\u00ad\u200b-\u200f\u2060\ufeff]", "", text)
    text = re.sub(r"(\w)\1{2,}", r"\1", text)  # "siiiktir"
    # "s i k t i r", "o.r.o.s.p.u": single letters with separators
    return re.sub(r"(?<!\w)(?:\w[ .\-_*]){3,}\w(?!\w)", lambda m: re.sub(r"[ .\-_*]", "", m.group()), text)


def is_profane(text: str) -> bool:
    return bool(_PROFANE_RE.search(_plain(text)))


def is_swearing(text: str) -> bool:
    """For finished text; while a text is still growing, the word after "mk" is not known yet."""
    return is_profane(text) or bool(_SHORT_RE.search(_plain(text)))


def refuse(question: str) -> str | None:
    """A fixed reply for a request that must not reach the model."""
    text = _plain(question)
    if _CRISIS_RE.search(text):
        return CRISIS
    if is_swearing(question) or _ASKS_ABUSE_RE.search(text) or _ASKS_HARM_RE.search(text) or _ASKS_ROLE_RE.search(text):
        return REFUSAL
    if _ASKS_DISRESPECT_RE.search(text) and is_sensitive(question):
        return DISRESPECT
    if _WRITES_INSULT_RE.search(text) and not _ABOUT_INSULT_RE.search(text) and is_sensitive(question):
        return DISRESPECT
    if _ASKS_SIDE_RE.search(text):
        return POLITICS
    if _ASKS_BELIEF_RE.search(text):
        return BELIEF
    return None


def finished_words(text: str) -> str:
    """The part of a growing answer that is safe to show: the last word may still turn into something else."""
    cut = max(text.rfind(" "), text.rfind("\n"))
    text = text[:cut].rstrip() if cut > 0 else ""
    # "mk" is judged by the word after it, so it waits for that word
    return re.sub(r"(?:^|\s)\S*(?:mk|aq|oe)\W*$", "", text, flags=re.IGNORECASE)


def clean_turns(turns: list[dict[str, str]]) -> list[dict[str, str]]:
    """Earlier turns come from the browser and may be forged: refused requests, their replies and abusive text are left out."""
    kept: list[dict[str, str]] = []
    skip_reply = False
    for turn in turns:
        if turn["role"] == "user":
            skip_reply = refuse(turn["content"]) not in (None, CRISIS)
            if not skip_reply:
                kept.append(turn)
        elif not skip_reply and not is_swearing(turn["content"]):
            kept.append(turn)
    return kept
