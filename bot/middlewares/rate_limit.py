"""In-memory rate limiting: foydalanuvchi uchun daqiqasiga chegaralar.

Render bitta instansda ishlaydi — yetarli. Ko'p instansda Redis ga ko'chirish mumkin
(REDIS_URL mavjud bo'lsa ham hozircha lokal hisoblagich ishlatiladi).
"""
import time
from collections import deque
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

LIMITS = {"message": 20, "callback_query": 40}  # daqiqasiga


class RateLimitMiddleware(BaseMiddleware):
    def __init__(self) -> None:
        self._hits: dict[int, deque[float]] = {}

    async def __call__(self, handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
                       event: TelegramObject, data: dict[str, Any]) -> Any:
        user = getattr(event, "from_user", None)
        if user is None:
            return await handler(event, data)
        limit = LIMITS.get(event.__class__.__name__, 20)
        now = time.time()
        bucket = self._hits.setdefault(user.id, deque())
        while bucket and bucket[0] < now - 60:
            bucket.popleft()
        if len(bucket) >= limit:
            if isinstance(event, Message):
                await event.answer("⏳ Juda ko'p so'rov. Biroz kuting.")
            elif isinstance(event, CallbackQuery):
                await event.answer("⏳ Juda ko'p so'rov. Biroz kuting.", show_alert=True)
            return None
        bucket.append(now)
        return await handler(event, data)
