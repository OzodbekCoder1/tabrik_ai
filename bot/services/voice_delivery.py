"""Tasdiqlangan matnni ovozga aylantirib yuborish — ikkala oqim (tabrik/AI yozuv) uchun umumiy."""
import html
import logging

from aiogram import Bot
from aiogram.types import BufferedInputFile, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import repositories as repo
from bot.services.elevenlabs_service import ElevenLabsError, ElevenLabsService

log = logging.getLogger(__name__)


class LimitExceeded(Exception):
    pass


async def deliver_voice(bot: Bot, message: Message, session: AsyncSession, user,
                        original_text: str, edited_text: str) -> None:
    """Limit tekshiradi, ElevenLabs chaqiradi, voice yuboradi, generatsiyani loglaydi.

    LimitExceeded / ElevenLabsError chaqiruvchiga (handlerga) uzatiladi.
    """
    repo.reset_daily_usage_if_needed(user)
    limit = await repo.effective_voice_limit(session, user)
    if user.daily_voice_used >= limit:
        raise LimitExceeded(
            f"Kunlik ovoz limiti tugadi ({user.daily_voice_used}/{limit}). "
            "Ertaga yana urinib ko'ring.")

    service = ElevenLabsService()
    try:
        mp3 = await service.synthesize(edited_text, user.voice_key, user.voice_speed)
    except ElevenLabsError:
        await repo.log_generation(session, user.telegram_id, original_text, edited_text,
                                  user.voice_key, len(edited_text), "failed", "elevenlabs_error")
        raise

    audio, filename = await service.to_telegram_voice(mp3)
    caption = "✅ <b>Tabrik tayyor!</b>\n\n" + html.escape(edited_text[:700])
    await bot.send_voice(chat_id=message.chat.id, voice=BufferedInputFile(audio, filename=filename),
                         caption=caption, parse_mode="HTML")
    user.daily_voice_used += 1
    await repo.log_generation(session, user.telegram_id, original_text, edited_text,
                              user.voice_key, len(edited_text), "success")
