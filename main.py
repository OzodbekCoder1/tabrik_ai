"""AI Tabrik Bot — kirish nuqtasi.

Ishga tushirish:
    python main.py

Polling (Render worker uchun tavsiya etiladi) yoki webhook (USE_WEBHOOK=true).
Bitta instansdan ortiq polling qilmaslik uchun lokal fayl-qulf ishlatiladi.
"""
import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

from config.config import settings

log = logging.getLogger("ai_tabrik_bot")


def _setup_logging() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)


def build_storage():
    """REDIS_URL bo'lsa Redis FSM storage, aks holda xotira (MemoryStorage)."""
    if settings.redis_url:
        try:
            from aiogram.fsm.storage.redis import RedisStorage
            from redis.asyncio import Redis
            log.info("FSM storage: Redis")
            return RedisStorage(redis=Redis.from_url(settings.redis_url))
        except Exception as exc:  # redis paketi/ulanish bo'lmasa — xotiraga tushamiz
            log.warning("Redis storage ishlamadi (%s), MemoryStorage ishlatiladi", type(exc).__name__)
    return MemoryStorage()


def build_dispatcher() -> Dispatcher:
    from bot.admin.panel import router as admin_router
    from bot.handlers.ai_write import router as ai_write_router
    from bot.handlers.settings_h import router as settings_router
    from bot.handlers.start import router as start_router
    from bot.handlers.tabrik import router as tabrik_router
    from bot.handlers.voices import router as voices_router
    from bot.middlewares.database import DatabaseMiddleware
    from bot.middlewares.rate_limit import RateLimitMiddleware
    from bot.middlewares.user_middleware import UserMiddleware

    dp = Dispatcher(storage=build_storage())
    dp.include_routers(start_router, tabrik_router, ai_write_router, voices_router,
                       settings_router, admin_router)

    # Tartib: Database (update darajasida, sessiya filtrlarga ham yetadi) ->
    # User/RateLimit (message/callback darajasida — u yerda from_user bor)
    dp.update.outer_middleware(DatabaseMiddleware())
    user_mw = UserMiddleware()
    rate_mw = RateLimitMiddleware()
    dp.message.outer_middleware(user_mw)
    dp.callback_query.outer_middleware(user_mw)
    dp.message.outer_middleware(rate_mw)
    dp.callback_query.outer_middleware(rate_mw)
    return dp


def build_bot() -> Bot:
    return Bot(token=settings.bot_token,
               default=DefaultBotProperties(parse_mode=ParseMode.HTML))


async def _set_commands(bot: Bot, is_owner: bool) -> None:
    commands = [
        BotCommand(command="start", description="🎉 Bosh menyu"),
        BotCommand(command="voices", description="🎧 Ovoz tanlash"),
        BotCommand(command="settings", description="⚙️ Sozlamalar"),
        BotCommand(command="mystats", description="📊 Mening statistikam"),
        BotCommand(command="help", description="💬 Yordam"),
        BotCommand(command="admin", description="👑 Admin panel"),
    ]
    await bot.set_my_commands(commands, scope=None)


def _pid_alive(pid: int) -> bool:
    if pid <= 0 or pid == os.getpid():
        return False
    if sys.platform.startswith("win"):
        import ctypes
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if handle:
            ctypes.windll.kernel32.CloseHandle(handle)
            return True
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


async def _acquire_single_instance_lock() -> bool:
    """Ikkinchi polling jarayonining oldini olish (lokal fayl-qulf)."""
    lock_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".bot.lock")
    if os.path.exists(lock_path):
        try:
            with open(lock_path) as f:
                pid = int((f.read() or "0").strip())
        except (ValueError, OSError):
            pid = 0
        if _pid_alive(pid):
            log.error("Bot allaqachon ishlamoqda (pid=%s). Ikkinchi nusxa to'xtatildi.", pid)
            return False
    with open(lock_path, "w") as f:
        f.write(str(os.getpid()))
    return True


def _release_lock() -> None:
    lock_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".bot.lock")
    try:
        os.remove(lock_path)
    except OSError:
        pass


async def run_polling(bot: Bot, dp: Dispatcher) -> None:
    await bot.delete_webhook(drop_pending_updates=False)
    await _set_commands(bot, settings.owner_id != 0)
    me = await bot.get_me()
    log.info("Bot ishga tushdi (polling): @%s", me.username)
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


async def run_webhook(bot: Bot, dp: Dispatcher) -> None:
    """Render web service rejimi: aiohttp server + Telegram webhook."""
    from aiohttp import web
    from aiogram.types import Update

    if not settings.webhook_url:
        raise RuntimeError("USE_WEBHOOK=true lekin WEBHOOK_URL berilmagan")

    async def handle(request: web.Request) -> web.Response:
        if settings.webhook_secret and request.headers.get("X-Telegram-Bot-Api-Secret-Token") != settings.webhook_secret:
            return web.Response(status=403, text="forbidden")
        data = await request.json()
        update = Update.model_validate(data)
        await dp.feed_update(bot, update)
        return web.Response(text="ok")

    async def health(_: web.Request) -> web.Response:
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_post("/webhook", handle)
    app.router.add_get("/health", health)
    app.router.add_get("/", health)

    secret = settings.webhook_secret or None
    await bot.set_webhook(url=settings.webhook_url.rstrip("/") + "/webhook",
                          secret_token=secret, drop_pending_updates=False,
                          allowed_updates=dp.resolve_used_update_types())
    await _set_commands(bot, True)
    log.info("Bot ishga tushdi (webhook): port=%s", settings.port)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", settings.port)
    await site.start()
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main() -> None:
    _setup_logging()
    if not settings.bot_token:
        log.error("BOT_TOKEN berilmagan! .env yoki Render env vars ga yozing (.env.example ga qarang).")
        sys.exit(2)

    from bot.database.session import dispose_engine, init_db
    await init_db()
    log.info("Ma'lumotlar bazasi tayyor: %s", settings.database_url.split("@")[-1][:60])

    bot = build_bot()
    dp = build_dispatcher()
    try:
        if await _acquire_single_instance_lock():
            try:
                if settings.use_webhook:
                    await run_webhook(bot, dp)
                else:
                    await run_polling(bot, dp)
            finally:
                _release_lock()
        else:
            log.error("Qulf band — chiqishda davom etilmoqda.")
    finally:
        await bot.session.close()
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
