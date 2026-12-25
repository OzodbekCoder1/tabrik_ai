"""Ovoz tanlash va namuna eshitish (ElevenLabs)."""
from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from bot.keyboards.inline import voice_kb
from bot.services.elevenlabs_service import VOICES, ElevenLabsError, ElevenLabsService

router = Router(name="voices")


@router.callback_query(F.data == "menu:voices")
async def show_voices(call: CallbackQuery, db_user):
    await call.message.edit_text(
        "🎧 <b>Ovoz tanlash</b>\n\nOvozni tanlang — tanlovingiz bazada saqlanadi. "
        "Pastdagi tugma bilan namunasini eshiting:",
        reply_markup=voice_kb(db_user.voice_key))
    await call.answer()


@router.message(Command("voices"))
async def cmd_voices(message: Message, db_user):
    await message.answer("🎧 Ovozni tanlang:", reply_markup=voice_kb(db_user.voice_key))


@router.callback_query(F.data.startswith("voice:set:"))
async def set_voice(call: CallbackQuery, db_user):
    key = call.data.split(":")[-1]
    if key not in VOICES:
        await call.answer("Bunday ovoz yo'q.", show_alert=True)
        return
    db_user.voice_key = key
    await call.message.edit_text(
        f"🎧 Tanlangan ovoz: <b>{VOICES[key]['label']}</b>\n{VOICES[key]['desc']}",
        reply_markup=voice_kb(key))
    await call.answer("Ovoz saqlandi ✅")


@router.callback_query(F.data == "voice:preview")
async def preview_voice(call: CallbackQuery, db_user, bot: Bot):
    await call.answer("🎙 Namuna yaratilmoqda...")
    sample = VOICES.get(db_user.voice_key, VOICES["sincere"])["sample"]
    service = ElevenLabsService()
    try:
        mp3 = await service.synthesize(sample, db_user.voice_key, db_user.voice_speed)
        audio, filename = await service.to_telegram_voice(mp3)
    except ElevenLabsError as exc:
        await bot.send_message(call.message.chat.id, f"⚠️ {exc}")
        return
    await bot.send_voice(chat_id=call.message.chat.id,
                         voice=BufferedInputFile(audio, filename=filename),
                         caption=f"🔊 Namuna: {VOICES.get(db_user.voice_key, {}).get('label', '')}")
