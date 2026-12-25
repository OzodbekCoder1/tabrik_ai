"""Barcha DB amallari shu yerda. SQLAlchemy parametrik so'rovlar — SQL injection mumkin emas."""
import json
from datetime import date, datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import (
    AdminAction, AdminUser, BotSetting, Broadcast, User, VoiceGeneration, utcnow,
)
from config.config import settings


# ---------- Foydalanuvchi ----------
async def get_or_create_user(session: AsyncSession, tg_id: int, username: str = "", full_name: str = "") -> User:
    user = (await session.execute(select(User).where(User.telegram_id == tg_id))).scalar_one_or_none()
    if user is None:
        user = User(telegram_id=tg_id, username=username or "", full_name=full_name or "",
                    usage_date=date.today())
        session.add(user)
        await session.flush()
    else:
        if username:
            user.username = username
        if full_name:
            user.full_name = full_name
        user.last_seen_at = utcnow()
    return user


async def get_user(session: AsyncSession, tg_id: int) -> User | None:
    return (await session.execute(select(User).where(User.telegram_id == tg_id))).scalar_one_or_none()


async def list_users(session: AsyncSession, page: int = 0, page_size: int = 10) -> tuple[list[User], int]:
    total = (await session.execute(select(func.count()).select_from(User))).scalar_one()
    rows = (await session.execute(
        select(User).order_by(User.id.desc()).offset(page * page_size).limit(page_size))).scalars().all()
    return list(rows), int(total)


def reset_daily_usage_if_needed(user: User) -> None:
    today = date.today()
    if user.usage_date != today:
        user.usage_date = today
        user.daily_voice_used = 0
        user.daily_ai_used = 0


async def effective_voice_limit(session: AsyncSession, user: User) -> int:
    if user.daily_limit_override is not None and user.daily_limit_override >= 0:
        return user.daily_limit_override
    return await get_int_setting(session, "free_daily_voice_limit", settings.default_daily_voice_limit)


async def effective_ai_limit(session: AsyncSession) -> int:
    return await get_int_setting(session, "free_daily_ai_limit", settings.default_daily_ai_limit)


# ---------- Sozlamalar (key-value, bazada) ----------
async def get_setting(session: AsyncSession, key: str, default: str = "") -> str:
    row = (await session.execute(select(BotSetting).where(BotSetting.key == key))).scalar_one_or_none()
    return row.value if row is not None else default


async def get_int_setting(session: AsyncSession, key: str, default: int) -> int:
    raw = await get_setting(session, key, "")
    try:
        return int(raw) if raw != "" else default
    except ValueError:
        return default


async def get_bool_setting(session: AsyncSession, key: str, default: bool = False) -> bool:
    raw = await get_setting(session, key, "")
    if raw == "":
        return default
    return raw.lower() in ("1", "true", "yes", "on")


async def set_setting(session: AsyncSession, key: str, value: str, updated_by: int = 0) -> None:
    row = (await session.execute(select(BotSetting).where(BotSetting.key == key))).scalar_one_or_none()
    if row is None:
        session.add(BotSetting(key=key, value=value, updated_by=updated_by))
    else:
        row.value = value
        row.updated_by = updated_by
        row.updated_at = utcnow()


# ---------- Yordamchi adminlar ----------
async def get_admin(session: AsyncSession, tg_id: int) -> AdminUser | None:
    return (await session.execute(select(AdminUser).where(AdminUser.telegram_id == tg_id))).scalar_one_or_none()


async def is_admin(session: AsyncSession, tg_id: int) -> bool:
    if tg_id == settings.owner_id:
        return True
    row = await get_admin(session, tg_id)
    return bool(row and row.is_active)


async def admin_permissions(session: AsyncSession, tg_id: int) -> list[str]:
    """OWNER uchun barcha ruxsatlar. [] = ruxsat yo'q (oddiy foydalanuvchi / ruxsatlanmagan admin)."""
    if tg_id == settings.owner_id:
        return ["users", "stats", "broadcast", "elevenlabs", "security", "backup",
                "settings", "subadmins"]
    row = await get_admin(session, tg_id)
    if row is None or not row.is_active:
        return []
    try:
        perms = json.loads(row.permissions or "[]")
        return list(perms) if isinstance(perms, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


async def list_admins(session: AsyncSession) -> list[AdminUser]:
    rows = (await session.execute(select(AdminUser).order_by(AdminUser.id))).scalars().all()
    return list(rows)


async def log_admin_action(session: AsyncSession, admin_tg: int, action: str,
                           target: str = "", details: str = "") -> None:
    session.add(AdminAction(admin_tg=admin_tg, action=action, target=str(target)[:128],
                            details=details[:1000]))


# ---------- Generatsiyalar / statistika ----------
async def log_generation(session: AsyncSession, user_tg: int, original: str, edited: str,
                         voice_key: str, char_count: int, status: str, reason: str = "") -> VoiceGeneration:
    row = VoiceGeneration(user_tg=user_tg, original_text=original[:4000], edited_text=edited[:4000],
                          voice_key=voice_key, char_count=char_count, status=status, reason=reason[:255])
    session.add(row)
    await session.flush()
    return row


async def count_generations(session: AsyncSession, since: datetime | None = None,
                            statuses: tuple[str, ...] | None = None, user_tg: int | None = None) -> int:
    stmt = select(func.count()).select_from(VoiceGeneration)
    if since is not None:
        stmt = stmt.where(VoiceGeneration.created_at >= since)
    if statuses:
        stmt = stmt.where(VoiceGeneration.status.in_(statuses))
    if user_tg is not None:
        stmt = stmt.where(VoiceGeneration.user_tg == user_tg)
    return int((await session.execute(stmt)).scalar_one())


async def count_users(session: AsyncSession, since: datetime | None = None) -> int:
    stmt = select(func.count()).select_from(User)
    if since is not None:
        stmt = stmt.where(User.last_seen_at >= since)
    return int((await session.execute(stmt)).scalar_one())


async def recent_generations(session: AsyncSession, limit: int = 20,
                             statuses: tuple[str, ...] | None = None) -> list[VoiceGeneration]:
    stmt = select(VoiceGeneration).order_by(VoiceGeneration.id.desc()).limit(limit)
    if statuses:
        stmt = stmt.where(VoiceGeneration.status.in_(statuses))
    return list((await session.execute(stmt)).scalars().all())


async def blocked_users(session: AsyncSession) -> list[User]:
    rows = (await session.execute(
        select(User).where(User.is_blocked.is_(True)).order_by(User.id.desc()))).scalars().all()
    return list(rows)


async def all_active_user_ids(session: AsyncSession) -> list[int]:
    rows = (await session.execute(
        select(User.telegram_id).where(User.is_blocked.is_(False)))).scalars().all()
    return [int(r) for r in rows]


async def create_broadcast(session: AsyncSession, text: str, photo_file_id: str, created_by: int) -> Broadcast:
    row = Broadcast(text=text, photo_file_id=photo_file_id, status="pending", created_by=created_by)
    session.add(row)
    await session.flush()
    return row
