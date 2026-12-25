from datetime import date, timedelta

from bot.database import repositories as repo


async def test_register_and_limits(session, make_user):
    user = repo.get_or_create_user  # noqa: F841 (import tekshiruvi)
    u = make_user(usage_date=date.today() - timedelta(days=1), daily_voice_used=99, daily_ai_used=5)
    session.add(u)
    await session.commit()

    repo.reset_daily_usage_if_needed(u)
    assert u.daily_voice_used == 0 and u.daily_ai_used == 0 and u.usage_date == date.today()

    # Standart limit (settings default = 5)
    assert await repo.effective_voice_limit(session, u) == 5

    # Individual limit ustun turadi
    u.daily_limit_override = 42
    assert await repo.effective_voice_limit(session, u) == 42

    # Global limitni o'zgartirish
    await repo.set_setting(session, "free_daily_voice_limit", "7", updated_by=8256467158)
    u.daily_limit_override = None
    assert await repo.effective_voice_limit(session, u) == 7


async def test_owner_admin_permissions(session, make_user):
    perms = await repo.admin_permissions(session, 8256467158)
    assert "users" in perms and "subadmins" in perms
    assert await repo.is_admin(session, 8256467158)
    assert not await repo.is_admin(session, 999111)


async def test_generation_stats(session, make_user):
    session.add(make_user(555))
    await session.commit()
    await repo.log_generation(session, 555, "orig", "edited", "male", 100, "success")
    await repo.log_generation(session, 555, "orig2", "", "male", 50, "rejected", "profanity")
    assert await repo.count_generations(session, statuses=("success",)) == 1
    assert await repo.count_generations(session, statuses=("rejected",)) == 1
    assert await repo.count_generations(session, user_tg=555) == 2
    assert await repo.count_users(session) == 1


async def test_subadmin_roundtrip(session):
    from bot.database.models import AdminUser
    session.add(AdminUser(telegram_id=777, permissions='["stats"]', granted_by=8256467158))
    await session.commit()
    assert await repo.is_admin(session, 777)
    assert await repo.admin_permissions(session, 777) == ["stats"]
    # Yordamchi admin OWNER emas
    from bot.filters.admin_filter import is_owner_id
    assert not is_owner_id(777)
