"""Statistika hisoblashlari (admin panel va foydalanuvchi statistikasi)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database import repositories as repo
from bot.database.models import VoiceGeneration


def _day_start(dt: datetime) -> datetime:
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


async def admin_summary(session: AsyncSession) -> dict:
    now = datetime.now(timezone.utc)
    today = _day_start(now)
    week = today - timedelta(days=6)
    month = today - timedelta(days=29)
    return {
        "total_users": await repo.count_users(session),
        "today_users": await repo.count_users(session, since=today),
        "active_week": await repo.count_users(session, since=week),
        "total_voices": await repo.count_generations(session, statuses=("success",)),
        "today_voices": await repo.count_generations(session, since=today, statuses=("success",)),
        "rejected": await repo.count_generations(session, statuses=("rejected",)),
        "failed": await repo.count_generations(session, statuses=("failed",)),
        "chars_today": await _chars_since(session, today),
        "week_voices": await repo.count_generations(session, since=week, statuses=("success",)),
        "month_voices": await repo.count_generations(session, since=month, statuses=("success",)),
    }


async def _chars_since(session: AsyncSession, since: datetime) -> int:
    rows = (await session.execute(
        select(VoiceGeneration.char_count).where(VoiceGeneration.created_at >= since,
                                                 VoiceGeneration.status == "success"))).scalars().all()
    return int(sum(int(r or 0) for r in rows))


async def daily_series(session: AsyncSession, days: int) -> list[tuple[str, int, int]]:
    """(sana, ovozlar, rad etilganlar) — oxirgi N kun."""
    now = datetime.now(timezone.utc)
    out = []
    for offset in range(days - 1, -1, -1):
        day = _day_start(now - timedelta(days=offset))
        nxt = day + timedelta(days=1)
        ok = await repo.count_generations(session, since=day, statuses=("success",))
        # count_generations faqat >= beradi; keyingi kun chegarasini alohida hisoblaymiz
        ok_next = await repo.count_generations(session, since=nxt, statuses=("success",))
        rej = await repo.count_generations(session, since=day, statuses=("rejected",))
        rej_next = await repo.count_generations(session, since=nxt, statuses=("rejected",))
        out.append((day.strftime("%d.%m"), ok - ok_next, rej - rej_next))
    return out
