import os
import sys
from datetime import date

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot.database.models import Base, User  # noqa: E402


@pytest_asyncio.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as s:
        yield s
    await engine.dispose()


@pytest.fixture
def make_user():
    def _make(tg_id: int = 111222333, **kw) -> User:
        defaults = dict(username="testuser", full_name="Test User", usage_date=date.today())
        defaults.update(kw)
        return User(telegram_id=tg_id, **defaults)
    return _make
