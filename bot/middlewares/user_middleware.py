"""Foydalanuvchini ro'yxatdan o'tkazadi; bloklangan va texnik rejimni tekshiradi.

data ga: db_user, is_owner, is_admin, admin_permissions qo'yadi.
OWNER hech qachon bloklanmaydi va texnik rejimdan ta'sirlanmaydi.
"""
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from bot.database import repositories as repo
from bot.filters.admin_filter import is_owner_id
from bot.utils import texts


class UserMiddleware(BaseMiddleware):
    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        user = getattr(event, "from_user", None)
        session = data.get("session")
        if user is None or session is None:
            return await handler(event, data)

        db_user = await repo.get_or_create_user(session, user.id, user.username or "",
                                                getattr(user, "full_name", "") or "")
        # get_or_create flush qildi; blok tekshiruvidan oldin commit middleware'da
        data["db_user"] = db_user
        data["is_owner"] = is_owner_id(user.id)
        data["admin_permissions"] = await repo.admin_permissions(session, user.id)
        data["is_admin"] = bool(data["admin_permissions"])

        if not data["is_owner"] and db_user.is_blocked:
            if isinstance(event, Message):
                await event.answer(texts.BLOCKED)
            elif isinstance(event, CallbackQuery):
                await event.answer(texts.BLOCKED, show_alert=True)
            return None

        if not data["is_owner"]:
            bot_off = await repo.get_bool_setting(session, "bot_off", False)
            maintenance = await repo.get_bool_setting(session, "maintenance_mode", False)
            cmd = ""
            if isinstance(event, Message) and event.text:
                cmd = event.text.strip().split()[0].lower() if event.text.strip() else ""
            # Adminlar texnik rejimda ham kira oladi; oddiy foydalanuvchi /start dan boshqa buyruqqa javob olmaydi
            if (bot_off or maintenance) and not data["is_admin"] and cmd != "/start":
                note = texts.BOT_OFF if bot_off else texts.MAINTENANCE
                if isinstance(event, Message):
                    await event.answer(note)
                elif isinstance(event, CallbackQuery):
                    await event.answer(note, show_alert=True)
                return None

        return await handler(event, data)
