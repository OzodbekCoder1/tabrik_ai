"""Async engine/session. URL config dan olinadi: PostgreSQL (Render) yoki SQLite (lokal)."""
import os

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from config.config import settings

_engine = None
_session_maker = None


def _ensure_sqlite_dir(url: str) -> None:
    # sqlite+aiosqlite:///./data/bot.db kabi nisbiy yo'l uchun papkani yaratish
    if url.startswith("sqlite"):
        path = url.split(":///", 1)[-1].split("?", 1)[0]
        if path and path != ":memory:":
            directory = os.path.dirname(path)
            if directory:
                os.makedirs(directory, exist_ok=True)


def get_engine():
    global _engine
    if _engine is None:
        _ensure_sqlite_dir(settings.database_url)
        _engine = create_async_engine(settings.database_url, pool_pre_ping=True, future=True)
    return _engine


def get_session_maker():
    global _session_maker
    if _session_maker is None:
        _session_maker = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_maker


async def init_db() -> None:
    """Jadvallar yo'q bo'lsa yaratadi (Alembic migratsiyalar ham mavjud)."""
    from bot.database.models import Base

    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_engine() -> None:
    global _engine, _session_maker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_maker = None
