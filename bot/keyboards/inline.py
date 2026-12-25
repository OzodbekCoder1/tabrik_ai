"""Barcha foydalanuvchi inline klaviaturalari."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.services.ai_service import STYLES
from bot.services.elevenlabs_service import VOICES


def main_menu_kb(is_owner: bool = False, is_admin: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🎙 Tabrik yaratish", callback_data="menu:create")
    b.button(text="✨ AI orqali tabrik yozish", callback_data="menu:ai_write")
    b.button(text="🎧 Ovoz tanlash", callback_data="menu:voices")
    b.button(text="📖 Bot haqida", callback_data="menu:about")
    b.button(text="📊 Mening statistikam", callback_data="menu:my_stats")
    b.button(text="⚙️ Sozlamalar", callback_data="menu:settings")
    b.button(text="💬 Yordam", callback_data="menu:help")
    b.adjust(2)
    if is_owner or is_admin:
        b.row(InlineKeyboardButton(text="👑 Admin panel", callback_data="admin:home"))
    return b.as_markup()


def voice_kb(current: str = "") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, info in VOICES.items():
        mark = " ✅" if key == current else ""
        b.button(text=f"{info['label']}{mark}", callback_data=f"voice:set:{key}")
    b.adjust(2)
    b.row(InlineKeyboardButton(text="🔊 Tanlangan ovozni eshitish", callback_data="voice:preview"))
    b.row(InlineKeyboardButton(text="🔙 Bosh menyu", callback_data="menu:home"))
    return b.as_markup()


def style_kb(current: str = "", prefix: str = "style") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, label in STYLES.items():
        mark = " ✅" if key == current else ""
        b.button(text=f"{label}{mark}", callback_data=f"{prefix}:set:{key}")
    b.adjust(2)
    b.row(InlineKeyboardButton(text="🔙 Bosh menyu", callback_data="menu:home"))
    return b.as_markup()


def settings_kb(user) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=f"🎧 Ovoz: {VOICES.get(user.voice_key, {}).get('label', user.voice_key)}", callback_data="menu:voices")
    b.button(text=f"✨ Uslub: {STYLES.get(user.style, user.style)}", callback_data="setgo:style")
    b.button(text=f"🌐 Til: {user.language.upper()}", callback_data="setgo:lang")
    b.button(text="⬇️ Tezlik", callback_data="speed:dec")
    b.button(text=f"🏃 {user.voice_speed:.1f}x", callback_data="speed:noop")
    b.button(text="⬆️ Tezlik", callback_data="speed:inc")
    b.button(text="🔙 Bosh menyu", callback_data="menu:home")
    b.adjust(1, 1, 1, 3, 1)
    return b.as_markup()


def lang_kb(current: str = "uz") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for code, label in [("uz", "🇺🇿 O'zbek"), ("ru", "🇷🇺 Rus"), ("en", "🇬🇧 Ingliz")]:
        mark = " ✅" if code == current else ""
        b.button(text=f"{label}{mark}", callback_data=f"lang:set:{code}")
    b.adjust(3)
    b.row(InlineKeyboardButton(text="🔙 Sozlamalar", callback_data="menu:settings"))
    return b.as_markup()


def edit_confirm_kb(prefix: str = "tabrik") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=f"{prefix}:approve")
    b.button(text="✏️ Qayta tahrirlash", callback_data=f"{prefix}:reedit")
    b.button(text="❌ Bekor qilish", callback_data=f"{prefix}:cancel")
    b.adjust(3)
    return b.as_markup()


def back_kb(callback: str = "menu:home", text: str = "🔙 Bosh menyu") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, callback_data=callback)]])


# --- AI orqali yozish bosqichlari ---
RELATIONS = [
    ("ona", "👩 Ona"), ("ota", "👨 Ota"), ("dost", "🤝 Do'st"),
    ("sevgili", "❤️ Sevgili"), ("hamkasb", "💼 Hamkasb"), ("boshqa", "✍️ Boshqa"),
]


def relation_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, label in RELATIONS:
        b.button(text=label, callback_data=f"aiwrite:rel:{key}")
    b.adjust(3)
    b.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="aiwrite:cancel"))
    return b.as_markup()


def style_pick_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, label in STYLES.items():
        b.button(text=label, callback_data=f"aiwrite:style:{key}")
    b.adjust(2)
    b.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="aiwrite:cancel"))
    return b.as_markup()


def skip_extra_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="⏭ O'tkazib yuborish", callback_data="aiwrite:extra:skip")
    b.button(text="❌ Bekor qilish", callback_data="aiwrite:cancel")
    b.adjust()
    return b.as_markup()
