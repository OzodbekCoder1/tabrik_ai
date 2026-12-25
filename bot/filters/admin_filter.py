"""OWNER / admin tekshiruvi. OWNER faqat OWNER_ID env orqali aniqlanadi —
bazada o'zgartirib bo'lmaydi, hech kim OWNER bo'la olmaydi."""
from typing import Any

from aiogram.filters import BaseFilter
from aiogram.types import CallbackQuery, Message

from config.config import settings


def is_owner_id(telegram_id: int | None) -> bool:
    return telegram_id is not None and int(telegram_id) == settings.owner_id


def _event_user_id(event) -> int | None:
    user = getattr(event, "from_user", None)
    return getattr(user, "id", None) if user else None


class IsOwnerFilter(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        return is_owner_id(_event_user_id(event))


class IsAdminFilter(BaseFilter):
    """OWNER yoki faol yordamchi admin. Ruxsat darajasi handler ichida tekshiriladi."""

    async def __call__(self, event: Message | CallbackQuery, session: Any = None, **_) -> bool:
        tg_id = _event_user_id(event)
        if is_owner_id(tg_id):
            return True
        if session is None or tg_id is None:
            return False
        from bot.database import repositories as repo
        return await repo.is_admin(session, tg_id)
