"""Ommaviy xabar yuborish. Har bir yuborishda o'z sessiyasi — uzoq broadcast bazani bloklamaydi."""
import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import FSInputFile

from bot.database import repositories as repo
from bot.database.session import get_session_maker

log = logging.getLogger(__name__)


async def run_broadcast(bot: Bot, broadcast_id: int, text: str, photo_file_id: str,
                        notify_tg: int | None = None) -> None:
    maker = get_session_maker()
    async with maker() as session:
        user_ids = await repo.all_active_user_ids(session)
        from bot.database.models import Broadcast
        row = await session.get(Broadcast, broadcast_id)
        if row is None:
            return
        row.status = "sending"
        row.total = len(user_ids)
        await session.commit()

    sent = failed = 0
    for tg_id in user_ids:
        try:
            if photo_file_id:
                await bot.send_photo(chat_id=tg_id, photo=photo_file_id, caption=text[:1024], parse_mode=None)
            else:
                await bot.send_message(chat_id=tg_id, text=text, parse_mode=None)
            sent += 1
        except TelegramAPIError:
            failed += 1
        if (sent + failed) % 20 == 0:
            await asyncio.sleep(1)  # Telegram flood-limitdan saqlanish
    async with maker() as session:
        row = await session.get(Broadcast, broadcast_id)
        if row is not None:
            row.sent, row.failed, row.status = sent, failed, "done"
            await session.commit()
    log.info("Broadcast #%s: sent=%s failed=%s", broadcast_id, sent, failed)
    if notify_tg:
        try:
            await bot.send_message(notify_tg, f"✅ Broadcast #{broadcast_id} tugadi: "
                                              f"yuborildi {sent}, xato {failed} (jami {len(user_ids)}).")
        except TelegramAPIError:
            pass
