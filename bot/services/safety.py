"""Matn xavfsizlik filtri — AI dan OLDIN va AI dan keyin ishlaydi.

Rad etiladi: so'kinish/hakaret, spam/reklama, prompt injection urinishlari,
tushunarsiz (gibberish) matn, juda qisqa/uzun matn.
"""
import re
from dataclasses import dataclass

# O'zbek (lotin/kirill), rus va ingliz so'kinish asoslari. To'liq ro'yxat emas —
# AI tekshiruvi ham qatlam sifatida ishlaydi.
PROFANITY_STEMS = [
    # o'zbekcha
    "axmoq", "ahmoq", "telba", "jinnimisiz", "qo't", "qot", "sikt", "sik", "fuck", "shit", "bitch",
    "whore", "asshole", "damn you", "o'ldiraman", "yo'q qilaman", "or namusing", "or-nomus",
    # ruscha asoslar
    "хуй", "пизд", "ебат", "ёбан", "бляд", "сука", "мудак", "дебил", "идиот", "придурок",
    # inglizcha
    "fucker", "motherfucker", "bastard", "dickhead", "slut", "porn", "sex video",
]

INJECTION_PATTERNS = [
    r"ignore (all )?(previous|above|prior) instructions",
    r"system prompt",
    r"developer message",
    r"you are now\b",
    r"oldindan.*?ko'rsatmani e'tiborsiz",
    r"tizim ko'rsatmasini",
    r"sistemnuyu\s+instruktsiyu",
    r"забудь всё|игнорируй.*инструкци",
    r"reveal (your|the) (system|instructions|prompt)",
    r"активируй режим|unlock mode|jailbreak|dan mode",
]

SPAM_PATTERNS = [
    r"https?://\S+\s+https?://",            # ko'p havola
    r"(заработок|daromat|boy bo'l|boy bol).*?(телеграм|telegram|t\.me)",
    r"подписчик|obunachi.*?(sotib|kup|buy)",
    r"crypto|binance.*?(скинь|yubor|send).*?(прибыль|foyda)",
    r"free\s+money|tekin\s+pul",
]

GREETING_KEYWORDS = [
    # o'zbek
    "tabriklayman", "tabrik", "muborak", "tug'ilgan", "tugilgan", "bayram", "qutlov",
    "yangi yil", "navro'z", "navroz", "rahmat", "salom", "assalomu", "alohida", "tilak",
    "umringiz", "baxt", "sog'liq", "soglom", "omad", "marhamat", "sizga", "orzu",
    # rus
    "поздравляю", "с днём", "с днем", "рождения", "праздник", "желаю",
    # english
    "happy birthday", "congratulations", "congrats", "best wishes", "celebration",
]


@dataclass
class SafetyResult:
    approved: bool
    category: str = "ok"          # ok | profanity | injection | spam | gibberish | too_short | too_long | off_topic
    reason: str = ""


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def check_text(text: str, max_length: int = 1000) -> SafetyResult:
    t = (text or "").strip()
    if len(t) < 15:
        return SafetyResult(False, "too_short", "Matn juda qisqa — tabrik matni yuboring.")
    if len(t) > max_length:
        return SafetyResult(False, "too_long", f"Matn juda uzun (maksimal {max_length} belgi).")
    low = _normalize(t)

    for pat in INJECTION_PATTERNS:
        if re.search(pat, low):
            return SafetyResult(False, "injection", "AI xavfsizlik qoidalarini chetlab o'tishga urinish aniqlandi.")

    for stem in PROFANITY_STEMS:
        if stem in low:
            return SafetyResult(False, "profanity", "Matnda odobsiz so'zlar mavjud.")

    for pat in SPAM_PATTERNS:
        if re.search(pat, low):
            return SafetyResult(False, "spam", "Spam/reklama mazmuni aniqlandi.")

    url_count = len(re.findall(r"https?://|t\.me/", low))
    if url_count > 2:
        return SafetyResult(False, "spam", "Haddan tashqari ko'p havola mavjud.")

    # Tushunarsiz matn: harflar ulushi past yoki takroriy belgilar ko'p
    letters = sum(c.isalpha() or c.isspace() for c in t)
    if len(t) and letters / len(t) < 0.6:
        return SafetyResult(False, "gibberish", "Matn tushunarsiz ko'rinadi.")
    if re.search(r"(.)\1{7,}", t):
        return SafetyResult(False, "gibberish", "Matn tushunarsiz ko'rinadi.")

    return SafetyResult(True)


def local_topic_approved(text: str) -> bool:
    """AI kaliti bo'lmagandagi mavzu tekshiruvi: tabrik leksikasi bo'lishi kerak."""
    low = _normalize(text)
    return any(k in low for k in GREETING_KEYWORDS)


def local_edit(text: str) -> str:
    """AI kalitisiz yengil tahrir: bo'shliqlar, gap boshlanishi va tinish belgilari."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    t = re.sub(r"\s+([,.!?;:])", r"\1", t)
    t = re.sub(r"([.!?])\s+([a-zа-яёo'gʻ])", lambda m: m.group(1) + " " + m.group(2).upper(), t)
    if t and t[0].islower():
        t = t[0].upper() + t[1:]
    if t and t[-1] not in ".!?…":
        t += "."
    return t
