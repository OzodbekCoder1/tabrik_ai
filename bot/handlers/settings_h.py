"""Foydalanuvchi sozlamalari: ovoz, uslub, til, tezlik."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import lang_kb, settings_kb, style_kb
from bot.services.ai_service import STYLES
from bot.services.elevenlabs_service import VOICES

router = Router(name="user_settings")


def _settings_text(user) -> str:
    return (
        "⚙️ <b>Sozlamalar</b>\n\n"
        f"🎧 Ovoz: <b>{VOICES.get(user.voice_key, {}).get('label', user.voice_key)}</b>\n"
        f"✨ Uslub: <b>{STYLES.get(user.style, user.style)}</b>\n"
        f"🌐 Til: <b>{user.language.upper()}</b>\n"
        f"🏃 Ovoz tezligi: <b>{user.voice_speed:.1f}x</b>\n\n"
        "O'zgartirish uchun tugmalardan foydalaning:"
    )


@router.callback_query(F.data == "menu:settings")
async def show_settings(call: CallbackQuery, db_user):
    await call.message.edit_text(_settings_text(db_user), reply_markup=settings_kb(db_user))
    await call.answer()


@router.message(Command("settings"))
async def cmd_settings(message: Message, db_user):
    await message.answer(_settings_text(db_user), reply_markup=settings_kb(db_user))


@router.callback_query(F.data == "setgo:style")
async def pick_style(call: CallbackQuery, db_user):
    await call.message.edit_text("✨ Tabrik uslubini tanlang:", reply_markup=style_kb(db_user.style))
    await call.answer()


@router.callback_query(F.data.startswith("style:set:"))
async def set_style(call: CallbackQuery, db_user):
    key = call.data.split(":")[-1]
    if key in STYLES:
        db_user.style = key
    await call.message.edit_text(_settings_text(db_user), reply_markup=settings_kb(db_user))
    await call.answer("Uslub saqlandi ✅")


@router.callback_query(F.data == "setgo:lang")
async def pick_lang(call: CallbackQuery, db_user):
    await call.message.edit_text("🌐 Tilni tanlang:", reply_markup=lang_kb(db_user.language))
    await call.answer()


@router.callback_query(F.data.startswith("lang:set:"))
async def set_lang(call: CallbackQuery, db_user):
    code = call.data.split(":")[-1]
    if code in ("uz", "ru", "en"):
        db_user.language = code
    await call.message.edit_text(_settings_text(db_user), reply_markup=settings_kb(db_user))
    await call.answer("Til saqlandi ✅")


@router.callback_query(F.data.in_({"speed:inc", "speed:dec"}))
async def change_speed(call: CallbackQuery, db_user):
    delta = 0.1 if call.data == "speed:inc" else -0.1
    db_user.voice_speed = round(max(0.8, min(1.2, db_user.voice_speed + delta)), 1)
    await call.message.edit_text(_settings_text(db_user), reply_markup=settings_kb(db_user))
    await call.answer()


@router.callback_query(F.data == "speed:noop")
async def speed_noop(call: CallbackQuery):
    await call.answer("Tezlikni ⬇️/⬆️ tugmalar bilan o'zgartiring")
