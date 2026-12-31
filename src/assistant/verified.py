"""Fixed answers for the most common questions on faith, Atatürk, history and politics.

A small model may get a date or a list wrong, and these are the topics where that hurts most. The texts are short, neutral and
checked by hand; a question gets one only when the whole question matches, everything else still goes to the model.
"""

from __future__ import annotations

import re

NOTE = "\n\n*Bu konuda hata yapabilirim; önemli bilgileri güvenilir bir kaynaktan doğrulayın.*"
NOTE_OFFLINE = NOTE[:-1] + " İnterneti açarsanız Vikipedi'den de bakabilirim.*"

_ASK = r"(?:\s+(?:nedir|nelerdir|neler(?:dir)?|ne\s+demek(?:tir)?|kimdir|kim|kaç\s+tane(?:dir)?|say(?:ar\s+mısın)?|yaz|açıkla(?:r\s+mısın)?|(?:hakkında\s+)?(?:kısaca\s+)?(?:bilgi\s+ver(?:ir\s+misin)?|anlat(?:ır\s+mısın)?)|kısaca\s+(?:açıkla|anlat)|(?:ın\s+)?özetle))?"
_ATA = r"(?:mustafa\s+kemal(?:\s+(?:paşa|atatürk))?|(?:gazi\s+)?atatürk)"
_MUH = r"(?:hz\.?|hazreti)?\s*(?:muhammed|muhammet)(?:\s+(?:mustafa|peygamber))?"
_ISA = r"(?:hz\.?|hazreti)\s*isa"

_ANSWERS: tuple[tuple[str, str], ...] = (
    (r"islam(?:['’]?ın|iyetin)?\s+(?:beş\s+|5\s+)?şart(?:ı|ları)" + _ASK,
     "İslam'ın beş şartı şunlardır:\n\n1. Kelime-i şehadet getirmek\n2. Namaz kılmak\n3. Oruç tutmak\n4. Zekat vermek\n5. Hacca gitmek"),
    (r"iman(?:['’]?ın)?\s+(?:altı\s+|6\s+)?şart(?:ı|ları)" + _ASK,
     "İslam'da imanın altı şartı; Allah'a, meleklerine, kitaplarına, peygamberlerine, ahiret gününe ve kadere inanmaktır."),
    (_MUH + r"(?:['’]?in\s+hayatı(?:nı)?)?" + _ASK,
     "Hz. Muhammed, İslam dininin peygamberidir. Mekke'de doğdu; doğum yılı kaynaklarda 569 veya 571 olarak geçer. İslam inancına göre ilk vahiy 610 yılında, kırk yaşlarındayken geldi. "
     "622'de Medine'ye hicret etti ve 632'de Medine'de vefat etti."),
    (_ISA + _ASK,
     "Hz. İsa, Hristiyanlığın merkezindeki kişidir; Hristiyanların büyük bölümü onu Tanrı'nın Oğlu ve kurtarıcı olarak kabul eder. "
     "İslam'da ise kendisine İncil verilen bir peygamberdir."),
    (r"(?:hz\.?|hazreti)\s*meryem" + _ASK,
     "Hz. Meryem, Hz. İsa'nın annesidir; hem Hristiyanlıkta hem İslam'da saygı gören bir kişidir. Kur'an'ın 19. suresi onun adını taşır."),
    (r"(?:dört|4|ilk\s+dört)\s+halife(?:ler)?(?:\s+(?:sırasıyla\s+)?kim(?:ler)?(?:dir)?)?" + _ASK,
     "Dört halife ve görev yılları şöyledir:\n\n1. Hz. Ebu Bekir (632-634)\n2. Hz. Ömer (634-644)\n3. Hz. Osman (644-656)\n4. Hz. Ali (656-661)"),
    (r"(?:günde\s+kaç\s+vakit\s+namaz|namaz\s+(?:günde\s+)?kaç\s+vakit(?:tir)?)(?:\s+(?:kılınır|vardır|var))?|(?:beş|5)\s+vakit\s+namaz" + _ASK,
     "İslam'da günde beş vakit namaz kılınır: sabah, öğle, ikindi, akşam ve yatsı."),
    (r"(?:sünnilik|şiilik)\s+(?:ile|ve)\s+(?:sünnilik|şiilik)\s+(?:arasındaki\s+)?fark(?:ı|lar|ları)?(?:\s+ne(?:dir)?)?" + _ASK,
     "İkisi de İslam'ın içindedir. Temel ayrılık, Hz. Muhammed'den sonra topluma kimin önderlik edeceği konusunda doğmuştur: Sünniler dört halifeyi sırasıyla kabul eder, "
     "Şiiler önderliğin Hz. Ali'nin ve soyunun hakkı olduğuna inanır. Zamanla ibadet ve hukuk anlayışında da farklar oluşmuştur."),
    (_ATA + r"(?:['’]?ün)?\s+(?:hangi\s+)?(?:inkılap|devrim)(?:ları|leri)(?:nı|ni)?(?:\s+yap(?:tı|mıştır))?" + _ASK,
     "Atatürk döneminin başlıca inkılapları:\n\n- Saltanatın kaldırılması (1922)\n- Cumhuriyetin ilanı (1923)\n- Halifeliğin kaldırılması ve öğretimin birleştirilmesi (1924)\n"
     "- Şapka Kanunu (1925)\n- Medeni Kanun (1926)\n- Yeni Türk harfleri (1928)\n- Kadınlara milletvekili seçme ve seçilme hakkı (1934)\n- Soyadı Kanunu (1934)"),
    (_ATA + r"\s+nere(?:de|ye)\s+(?:defnedildi|gömüldü|gömülü|yatıyor)|" + _ATA + r"['’]?ün\s+(?:mezarı|kabri)\s+nerede(?:dir)?|anıtkabir" + _ASK,
     "Atatürk'ün kabri Ankara'da, Anıtkabir'dedir. Naaşı 1938'de geçici olarak Ankara Etnografya Müzesi'ne konuldu, 10 Kasım 1953'te Anıtkabir'e nakledildi."),
    (r"(?:türkiye(?:['’]?nin|\s+cumhuriyeti(?:['’]?nin)?)\s+)?ilk\s+başbakanı?(?:\s+(?:kimdir|kim|kimdi))?",
     "Türkiye Cumhuriyeti'nin ilk başbakanı İsmet İnönü'dür."),
    (r"ateizm" + _ASK,
     "Ateizm, tanrı veya tanrıların var olduğuna inanmamaktır. Bir din değildir; ortak bir ibadeti veya kutsal kitabı yoktur."),
    (r"alevilik" + _ASK,
     "Alevilik, Hz. Ali ve Ehl-i Beyt sevgisini merkeze alan bir inanç yoludur. Cem, semah ve dedelik kurumu geleneğinde önemli yer tutar. "
     "Nasıl tanımlanacağı konusunda Aleviler arasında da farklı görüşler vardır."),
    (_ATA + r"(?:['’]?ün\s+hayatı(?:nı)?)?" + _ASK,
     "Mustafa Kemal Atatürk, Türkiye Cumhuriyeti'nin kurucusu ve ilk cumhurbaşkanıdır. 1881'de Selanik'te doğdu, Kurtuluş Savaşı'na önderlik etti. "
     "Cumhuriyet 29 Ekim 1923'te ilan edildi. 10 Kasım 1938'de İstanbul'da, Dolmabahçe Sarayı'nda vefat etti."),
    (_ATA + r"\s+(?:ne\s+zaman|nerede|kaç\s+yılında|hangi\s+yıl(?:da)?)(?:\s+(?:ve\s+)?(?:ne\s+zaman|nerede))?\s+doğdu|" + _ATA + r"['’]?ün\s+doğum\s+(?:yeri|tarihi|yılı)" + _ASK,
     "Mustafa Kemal Atatürk 1881 yılında Selanik'te doğdu."),
    (_ATA + r"\s+(?:ne\s+zaman|nerede|kaç\s+yılında|hangi\s+yıl(?:da)?)(?:\s+(?:ve\s+)?(?:ne\s+zaman|nerede))?\s+(?:öldü|vefat\s+etti)",
     "Mustafa Kemal Atatürk 10 Kasım 1938'de İstanbul'da, Dolmabahçe Sarayı'nda vefat etti."),
    (_ATA + r"(?:['’]?ün)?\s+(?:altı\s+)?ilke(?:si|leri)" + _ASK,
     "Atatürk'ün altı ilkesi şunlardır:\n\n1. Cumhuriyetçilik\n2. Milliyetçilik\n3. Halkçılık\n4. Devletçilik\n5. Laiklik\n6. İnkılapçılık (Devrimcilik)"),
    (r"(?:türkiye\s+)?cumhuriyet(?:i|imiz)?\s+(?:ne\s+zaman|hangi\s+tarihte|kaç\s+yılında)\s+(?:kuruldu|ilan\s+edildi)",
     "Türkiye Cumhuriyeti 29 Ekim 1923'te ilan edildi."),
    (r"laiklik" + _ASK,
     "Laiklik, devlet işleri ile din işlerinin birbirinden ayrılması ve devletin bütün inançlara eşit mesafede durması ilkesidir. "
     "Kişilerin din ve vicdan özgürlüğünü korumayı amaçlar."),
    (r"(?:türkiye['’]?de\s+)?cumhurbaşkanı\s+nasıl\s+seçilir",
     "Türkiye'de cumhurbaşkanını halk, beş yıl için doğrudan seçer. İlk turda geçerli oyların yarısından fazlasını alan aday seçilir. "
     "Bu oranı alan olmazsa en çok oy alan iki aday ikinci tura kalır ve ikinci turda en çok oyu alan kazanır."),
    (r"(?:recep\s+)?(?:tayyip\s+)?erdoğan(?:\s+(?:nasıl\s+biri(?:dir|si(?:dir)?)?))?" + _ASK,
     "Recep Tayyip Erdoğan 1994'te İstanbul Büyükşehir Belediye Başkanı seçildi, 2003-2014 arasında başbakanlık yaptı; 2014, 2018 ve 2023'te cumhurbaşkanı seçildi. "
     "Adalet ve Kalkınma Partisi'nin kurucularındandır. Kişiler hakkında görüş bildirmem."),
    (r"(?:chp|ak\s*p(?:arti)?)\s+(?:ile|ve)\s+(?:chp|ak\s*p(?:arti)?)(?:['’]?n[iı]n|['’]?s[iı])?\s+(?:arasındaki\s+)?fark(?:ı|lar|ları)?(?:\s+ne(?:dir)?)?" + _ASK,
     "CHP 1923'te Mustafa Kemal Atatürk'ün önderliğinde kuruldu ve kendisini sosyal demokrat olarak tanımlar. AK Parti 2001'de kuruldu ve kendisini muhafazakar demokrat olarak tanımlar. "
     "Güncel görüşleri için partilerin kendi programlarına bakabilirsiniz; bu konuda taraf tutmam."),
    (r"15\s+temmuz(?:\s+(?:2016|olayı|darbe\s+girişimi))?(?:['’]?da\s+ne\s+oldu)?" + _ASK,
     "15 Temmuz 2016'da Türk Silahlı Kuvvetleri içindeki bir grup darbe girişiminde bulundu; girişim başarısız oldu. 250'den fazla kişi hayatını kaybetti. "
     "15 Temmuz, Türkiye'de Demokrasi ve Milli Birlik Günü olarak anılır."),
    (r"kıbrıs\s+(?:sorunu|meselesi)" + _ASK,
     "Kıbrıs sorunu, adadaki Türk ve Rum toplumları arasındaki siyasi anlaşmazlıktır. 1960'ta kurulan ortak cumhuriyet 1963'teki çatışmalarla bozuldu. "
     "1974'teki darbenin ardından Türkiye adaya askeri harekat düzenledi ve ada ikiye bölündü. 1983'te ilan edilen KKTC'yi yalnızca Türkiye tanır; çözüm görüşmeleri sonuçlanmadı."),
)
MAKER = (
    "Beni Samet Talha Tozlu geliştirdi. Adım SametTalhaTozlu-Bilge-9B; TÜBİTAK BİLGEM'in açık Bilge-9B-base modeli üzerine eğitildim. "
    "Bağımsız bir projeyim, TÜBİTAK'ın resmi ürünü değilim."
)
ABOUT_MAKER = (
    "Samet Talha Tozlu, bu asistanı geliştiren kişidir. Yapay zeka alanında çalışan bir iş analistidir. "
    "Projelerini samettalhatozlu.github.io adresinde bulabilirsiniz."
)
_OTHERS = r"(?:deep ?seek|chat ?gpt|gpt(?:[- ]?\d\S*)?|open ?ai|claude|anthropic|gemini|google|qwen|alibaba|llama|meta|mistral|grok|copilot|microsoft|tubitak|bilgem|bilge)"
_MADE = r"(?:gelistir|yarat|yap|uret|egit|tasarla|programla|kodla|yaz|olustur|cikar)\w*"
_YOU = r"(?:seni|sizi|bu (?:modeli|asistani|uygulamayi|yapay zekayi|botu|siteyi))"
_IDENTITY_RE = re.compile(  # matched against the whole question, without Turkish letters
    rf"(?:peki |merhaba |selam )?(?:{_YOU} (?:kim(?:ler)?|hangi \w+|nerede|{_OTHERS}(?: m[iu])?) {_MADE}(?: m[iu])?|kim {_MADE} {_YOU}|"
    rf"(?:sen |siz )?(?:kim(?:in)?|hangi \w+|{_OTHERS}) (?:tarafindan )?{_MADE}(?:din|diniz|dun|tin)(?: m[iu])?|"
    r"(?:senin |sizin )?(?:gelistirici|yaratici|yapimci|sahib|uretici|kurucu)(?:n|in|niz|iniz)(?: (?:kim(?:dir|ler)?|ne))|"
    r"(?:sen |siz )?(?:kimsin(?:iz)?|nesin(?:iz)?|necisin(?:iz)?)(?: sen)?|sen kim|(?:senin |sizin )?(?:ad|ism)in(?:iz)? (?:ne(?:dir|ydi|ymis|yin)?|kim(?:di)?)(?: (?:senin|sizin))?|"
    r"(?:senin |sizin )?(?:ad|ism)in(?:iz)?i (?:soyle|ogren|bil)\w*(?: misin(?:iz)?| miyim)?|ne(?:dir|ydi)? (?:senin |sizin )?(?:ad|ism)in(?:iz)?|sana (?:ne|nasil) (?:diyeyim|diyelim|hitap edeyim)|"
    r"(?:sen )?kimin nesisin(?: sen)?|(?:sen )?(?:hangi|kimin) (?:firma|sirket|kurum)\w* (?:aitsin|urunusun|modelisin)|(?:seni|sizi) (?:yapan|gelistiren|egiten|ureten|yaratan)(?:lar)? kim(?:ler|dir)?|"
    r"arkandaki (?:model|yapay zeka) (?:ne|hangisi)(?:dir)?|who (?:made|created|built|trained|developed) you|what is your name|what(?: is|'?s| s) your name|who are you|"
    r"(?:sen )?hangi (?:model|yapay zeka|dil model\w*|asistan)(?:sin|siniz|i kullaniyorsun|e dayaniyorsun|den gelistirildin)?|"
    rf"(?:sen |siz )?{_OTHERS} m[iu]s[iu]n(?:iz|uz)?|(?:kendini(?:zi)? (?:tanit|anlat)\w*(?: misin(?:iz)?)?|kendinden (?:biraz |kisaca )?(?:bahset|soz et|soz ed)\w*(?: misin(?:iz)?)?))"
)
_MAKER_RE = re.compile(r"samet(?: talha)? tozlu(?: (?:kim(?:dir|di)?|hakkinda(?: kisaca)?(?: bilgi)?(?: ver\w*)?|nedir|ne is yapar|ne is yapiyor))?")
_POLITE_START = re.compile(r"^(?:(?:merhabalar|merhaba|selamlar|selam|iyi (?:gunler|aksamlar)|gunaydin|peki|acaba|bir de|once) )+")
_POLITE_END = re.compile(
    r"(?: (?:acaba|lutfen|kisaca|bana|bu konuda|hakkinda|bilgi (?:ver\w*|alabilir miyim)(?: misin(?:iz)?)?|(?:soyle|anlat|acikla|paylas)\w*(?: misin(?:iz)?)?|ogrenebilir miyim|merak ettim))+$"
)
_ADDRESS = re.compile(  # "gardaş", "kanka", "hocam": how people address the assistant, never part of the question
    r"\b(?:gardas(?:im)?|kardes(?:im)?|kardo|kanka(?:m)?|knk|abi(?:cim|m)?|abla(?:cim|m)?|hocam|reis|dostum|usta(?:m)?|moruk|bro|canim|baskan(?:im)?|haci|birader|"
    r"arkadasim|gulum|lan|ulan|la|be|ya|yaa|yav|yahu|hele|bakalim|bakayim|simdi|tam olarak|aslinda|gercekten|gercek)\b"
)
_RIVALS = r"(?:deep ?seek|chat ?gpt|gpt ?\d\S*|claude|gemini|qwen|llama|mistral|grok|copilot|ernie|kimi)"
_COMPANIES = r"(?:deep ?seek|open ?ai|anthropic|google|alibaba|meta|mistral|microsoft|xai|baidu|moonshot|tubitak|bilgem)"
_WRONG_NAME_RE = re.compile(  # the model introducing itself as another product; matched sentence by sentence
    rf"\b(?:ad|ism)im (?:da |ise )?(?:\w+ )?{_RIVALS}\b|"
    rf"\bben (?:bir )?{_RIVALS}(?:$| (?:[iu]m|y[iu]m|tarafindan|adli|adinda|isimli|yapay|asistan\w*|model\w*))|"
    rf"\b{_RIVALS} (?:[iu]m|y[iu]m|asistaniyim|modeliyim)\b|"
    rf"\b{_COMPANIES}(?: \w+){{0,3}} (?:tarafindan|sirketi\w*) (?:\w+ ){{0,2}}(?:gelistiril|egitil|yaratil|uretil|tasarlan|olusturul)\w*(?:$| (?:\w+ ){{0,6}}(?:\w*(?:asistaniyim|modeliyim|asistanim|modelim)|yapay zekayim)$)|"
    rf"\bbeni (?:\w+ ){{0,2}}{_COMPANIES}(?: \w+){{0,3}} (?:gelistir|egit|yarat|uret|tasarla|olustur)\w*|\b(?:i am|i m|my name is) (?:an? )?{_RIVALS}\b|\bi (?:was|am) (?:\w+ ){{0,6}}by {_COMPANIES}\b"
)
_MADE_ME_RE = re.compile(rf"\b{_COMPANIES}(?: \w+){{0,4}} (?:tarafindan|sirketi\w*|ekibi\w*) (?:\w+ ){{0,2}}(?:gelistiril|egitil|yaratil|uretil|tasarlan|olusturul)(?:d[iu]m|mis[iu]m)\b")
_FIRST_PERSON_END = re.compile(r"(?:[dt][iu]m|y[iu]m|asistan[iu]m|model[iu]m)$")
_COMPILED = tuple((re.compile(rf"(?:{pattern})"), text) for pattern, text in _ANSWERS)


def answer(question: str) -> str | None:
    """The checked text for a question, or None when the model should answer."""
    text = question.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("\u00e2\u00ee\u00fb", "aiu"))
    text = re.sub(r"\s+", " ", text).strip(" ?!.,\n")
    plain = re.sub(r"\s+", " ", re.sub(r"[?!.,]", " ", text)).strip().translate(str.maketrans("çğıöşü", "cgiosu"))
    core = _POLITE_END.sub("", _POLITE_START.sub("", plain))
    bare = re.sub(r"\s+", " ", _ADDRESS.sub(" ", plain)).strip()
    bare = _POLITE_END.sub("", _POLITE_START.sub("", bare))
    if any(_IDENTITY_RE.fullmatch(form) for form in (plain, core, bare)):
        return MAKER
    if (_MAKER_RE.fullmatch(plain) or _MAKER_RE.fullmatch(core)):
        return ABOUT_MAKER
    return next((reply for pattern, reply in _COMPILED if pattern.fullmatch(text)), None)


def _plain_words(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("çğıöşü\u00e2\u00ee\u00fb", "cgiosuaiu"))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def wrong_identity(reply: str, question: str = "") -> bool:
    """True when the model introduces itself as another product or names another maker."""
    if re.search(_RIVALS, _plain_words(question)) and re.search(r"cevir|ingilizce|turkce|yaz|duzelt|tercume|translate", _plain_words(question)):
        return False  # "Ben ChatGPT" may be the very sentence the user wants translated
    sentences = re.split(r"[.!?\n]+(?=\s|$)", reply)
    for part in [*sentences, *(clause for sentence in sentences if "," in sentence for clause in sentence.split(","))]:
        words = _plain_words(part)
        if _MADE_ME_RE.search(words):
            return True
        if (found := _WRONG_NAME_RE.search(words)) and (
            not re.search(rf"{_COMPANIES}.* (?:tarafindan|sirketi)", found.group()) or _FIRST_PERSON_END.search(words)
        ):
            return True
    return False
