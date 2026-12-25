"""Admin panel klaviaturalari."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.utils.helpers import trunc


def admin_home_kb(permissions: list[str], is_owner: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    items = [
        ("users", "👥 Foydalanuvchilar", "admin:users:0"),
        ("stats", "📊 Statistika", "admin:stats:day"),
        ("broadcast", "📢 Xabar yuborish", "admin:bcast:menu"),
        ("elevenlabs", "🎙 ElevenLabs", "admin:el:status"),
        ("security", "🛡 Xavfsizlik", "admin:sec:home"),
        ("backup", "💾 Backup", "admin:backup:home"),
    ]
    for perm, label, cb in items:
        if is_owner or perm in permissions:
            b.button(text=label, callback_data=cb)
    if is_owner:
        b.button(text="⚙️ Bot sozlamalari", callback_data="admin:settings:home")
        b.button(text="👑 Yordamchi adminlar", callback_data="admin:subadmins:home")
    b.adjust(2)
    b.row(InlineKeyboardButton(text="🔙 Bosh menyu", callback_data="menu:home"))
    return b.as_markup()


def users_list_kb(page: int, total_pages: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if page > 0:
        b.button(text="◀️ Oldingi", callback_data=f"admin:users:{page - 1}")
    if page < total_pages - 1:
        b.button(text="Keyingi ▶️", callback_data=f"admin:users:{page + 1}")
    b.row(InlineKeyboardButton(text="🔍 ID bo'yicha qidirish", callback_data="admin:search"))
    b.row(InlineKeyboardButton(text="🔙 Admin panel", callback_data="admin:home"))
    b.adjust(2)
    return b.as_markup()


def user_profile_kb(tg_id: int, is_blocked: bool, is_owner_target: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if not is_owner_target:
        if is_blocked:
            b.button(text="🔓 Blokdan chiqarish", callback_data=f"admin:unblock:{tg_id}")
        else:
            b.button(text="⛔ Bloklash", callback_data=f"admin:block:{tg_id}")
        b.button(text="🎚 Individual limit", callback_data=f"admin:limit:{tg_id}")
    b.button(text="📜 Faollik tarixi", callback_data=f"admin:activity:{tg_id}")
    b.row(InlineKeyboardButton(text="🔙 Foydalanuvchilar", callback_data="admin:users:0"))
    b.adjust(2)
    return b.as_markup()


def confirm_kb(confirm_cb: str, cancel_cb: str = "admin:home") -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✅ Tasdiqlash", callback_data=confirm_cb)
    b.button(text="❌ Bekor qilish", callback_data=cancel_cb)
    b.adjust(2)
    return b.as_markup()


def stats_period_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📅 Bugun", callback_data="admin:stats:day")
    b.button(text="📆 Hafta", callback_data="admin:stats:week")
    b.button(text="🗓 Oy", callback_data="admin:stats:month")
    b.button(text="🔙 Admin panel", callback_data="admin:home")
    b.adjust(3, 1)
    return b.as_markup()


def broadcast_menu_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="✉️ Matn yuborish", callback_data="admin:bcast:text")
    b.button(text="🖼 Rasm bilan yuborish", callback_data="admin:bcast:photo")
    b.row(InlineKeyboardButton(text="🔙 Admin panel", callback_data="admin:home"))
    b.adjust()
    return b.as_markup()


def settings_admin_kb(maintenance: bool, bot_off: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔧 Texnik rejim: " + ("ON" if maintenance else "OFF"), callback_data="admin:set:maintenance")
    b.button(text="⏻ Bot holati: " + ("O'CHIQ" if bot_off else "YOQILGAN"), callback_data="admin:set:bot_off")
    b.button(text="🎙 Kunlik ovoz limiti", callback_data="admin:set:voice_limit")
    b.button(text="✨ Kunlik AI limiti", callback_data="admin:set:ai_limit")
    b.button(text="🔤 Maks. matn uzunligi", callback_data="admin:set:max_len")
    b.button(text="🔙 Admin panel", callback_data="admin:home")
    b.adjust()
    return b.as_markup()


def security_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="⛔ Bloklanganlar", callback_data="admin:sec:blocked")
    b.button(text="⚠️ Rad etilgan matnlar", callback_data="admin:sec:rejected")
    b.button(text="📜 Admin faoliyati", callback_data="admin:sec:actions")
    b.row(InlineKeyboardButton(text="🔙 Admin panel", callback_data="admin:home"))
    b.adjust()
    return b.as_markup()


def backup_kb(files: list[str]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="💾 Yangi backup yaratish", callback_data="admin:backup:create")
    for f in files[:10]:
        b.row(InlineKeyboardButton(text=f"♻️ {trunc(f, 40)}", callback_data=f"admin:backup:restore:{f[:60]}"))
    b.row(InlineKeyboardButton(text="🔙 Admin panel", callback_data="admin:home"))
    return b.as_markup()


def subadmin_perms_kb(selected: set[str]) -> InlineKeyboardMarkup:
    labels = {
        "users": "👥 Foydalanuvchilar", "stats": "📊 Statistika", "broadcast": "📢 Broadcast",
        "elevenlabs": "🎙 ElevenLabs", "security": "🛡 Xavfsizlik", "backup": "💾 Backup",
    }
    b = InlineKeyboardBuilder()
    for key, label in labels.items():
        mark = " ✅" if key in selected else ""
        b.button(text=f"{label}{mark}", callback_data=f"admin:subadmins:perm:{key}")
    b.row(InlineKeyboardButton(text="💾 Saqlash", callback_data="admin:subadmins:save"))
    b.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin:subadmins:home"))
    b.adjust(2)
    return b.as_markup()
