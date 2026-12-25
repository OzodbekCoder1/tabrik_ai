"""Admin panel: faqat OWNER va ruxsatli yordamchi adminlar (IsAdminFilter).

OWNER ga tegishli amallar (bot yoqish/o'chirish, global limitlar, yordamchi
adminlar, backup tiklash) faqat OWNER_ID uchun — helper tekshiradi.
OWNER hech qachon bloklanmaydi; yordamchi adminlar OWNER huquqiga ega emas.
"""
import json
import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database import repositories as repo
from bot.database.models import AdminUser
from bot.filters.admin_filter import IsAdminFilter, IsOwnerFilter, is_owner_id
from bot.keyboards.admin_kb import (
    admin_home_kb, backup_kb, broadcast_menu_kb, confirm_kb, security_kb,
    settings_admin_kb, stats_period_kb, subadmin_perms_kb, user_profile_kb, users_list_kb,
)
from bot.keyboards.inline import back_kb
from bot.services import backup_service, stats_service
from bot.services.broadcast_service import run_broadcast
from bot.services.elevenlabs_service import ElevenLabsService
from bot.states import AdminFlow
from bot.utils.helpers import trunc
from config.config import settings

log = logging.getLogger(__name__)
router = Router(name="admin")
router.message.filter(IsAdminFilter())
router.callback_query.filter(IsAdminFilter())

PERM_LABELS = {"users": "👥 Foydalanuvchilar", "stats": "📊 Statistika",
               "broadcast": "📢 Broadcast", "elevenlabs": "🎙 ElevenLabs",
               "security": "🛡 Xavfsizlik", "backup": "💾 Backup"}


def _need(call: CallbackQuery, perms: list[str], perm: str) -> bool:
    if perm not in perms:
        return False
    return True


async def _deny(call: CallbackQuery, msg: str = "⛔ Bu bo'limga ruxsatingiz yo'q."):
    await call.answer(msg, show_alert=True)


def _home_kb(is_owner: bool, perms: list[str]):
    return admin_home_kb(perms, is_owner)


# ---------- Bosh sahifa ----------
@router.message(Command("admin"))
async def cmd_admin(message: Message, is_owner: bool = False, admin_permissions: list[str] | None = None):
    await message.answer("👑 <b>Admin panel</b>\nBo'limni tanlang:", reply_markup=_home_kb(is_owner, admin_permissions or []))


@router.callback_query(F.data == "admin:home")
async def admin_home(call: CallbackQuery, is_owner: bool = False, admin_permissions: list[str] | None = None,
                     session=None):
    s = await stats_service.admin_summary(session)
    text = (
        "👑 <b>Admin panel</b>\n\n"
        f"👥 Foydalanuvchilar: <b>{s['total_users']}</b> (bugun: {s['today_users']})\n"
        f"🟢 Faol (hafta): <b>{s['active_week']}</b>\n"
        f"🎙 Jami ovozlar: <b>{s['total_voices']}</b> (bugun: {s['today_voices']})\n"
        f"⚠️ Rad etilgan: <b>{s['rejected']}</b> · Xatolar: <b>{s['failed']}</b>\n"
        f"🔤 Bugungi belgilar: <b>{s['chars_today']}</b>"
    )
    await call.message.edit_text(text, reply_markup=_home_kb(is_owner, admin_permissions or []))
    await call.answer()


# ---------- Foydalanuvchilar ----------
@router.callback_query(F.data.startswith("admin:users:"))
async def users_list(call: CallbackQuery, session, admin_permissions: list[str] | None = None):
    if not _need(call, admin_permissions or [], "users"):
        return await _deny(call)
    try:
        page = int(call.data.split(":")[-1])
    except ValueError:
        page = 0
    page_size = 10
    users, total = await repo.list_users(session, page, page_size)
    total_pages = max(1, (total + page_size - 1) // page_size)
    lines = [f"👥 <b>Foydalanuvchilar</b> — jami {total} (sahifa {page + 1}/{total_pages})\n"]
    for u in users:
        status = "⛔" if u.is_blocked else "🟢"
        lines.append(f"{status} @{u.username or '-'} · <code>{u.telegram_id}</code> · {trunc(u.full_name, 25)}")
    lines.append("\nID ni nusxalab profilga o'tish uchun pastdagi qidiruvdan foydalaning.")
    await call.message.edit_text("\n".join(lines), reply_markup=users_list_kb(page, total_pages))
    await call.answer()


@router.callback_query(F.data == "admin:search")
async def search_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminFlow.waiting_search)
    await call.message.edit_text("🔍 Telegram ID ni yuboring (masalan: 123456789):",
                                 reply_markup=back_kb("admin:home", "🔙 Admin panel"))
    await call.answer()


@router.message(AdminFlow.waiting_search, F.text)
async def do_search(message: Message, state: FSMContext, session):
    await state.clear()
    try:
        tg_id = int((message.text or "").strip())
    except ValueError:
        await message.answer("⚠️ ID raqam bo'lishi kerak.", reply_markup=back_kb("admin:users:0"))
        return
    await _show_profile(message, session, tg_id)


async def _show_profile(message_or_call, session, tg_id: int) -> None:
    user = await repo.get_user(session, tg_id)
    if user is None:
        text = "❌ Foydalanuvchi topilmadi."
        kb = back_kb("admin:users:0", "🔙 Foydalanuvchilar")
    else:
        repo.reset_daily_usage_if_needed(user)
        voices = await repo.count_generations(session, statuses=("success",), user_tg=tg_id)
        rejected = await repo.count_generations(session, statuses=("rejected",), user_tg=tg_id)
        text = (
            f"👤 <b>{trunc(user.full_name or '-', 40)}</b>\n"
            f"🆔 <code>{user.telegram_id}</code> · @{user.username or '-'}\n"
            f"⛔ Holat: {'Bloklangan' if user.is_blocked else 'Faol'}\n"
            f"🎙 Bugungi ovozlar: {user.daily_voice_used} · ✨ AI: {user.daily_ai_used}\n"
            f"🎚 Individual limit: {user.daily_limit_override if user.daily_limit_override is not None else 'standart'}\n"
            f"🏆 Jami ovozlar: {voices} · Rad etilgan: {rejected}\n"
            f"📅 Ro'yxatdan: {user.created_at:%d.%m.%Y %H:%M}\n"
            f"🕐 Oxirgi faollik: {user.last_seen_at:%d.%m.%Y %H:%M}"
        )
        kb = user_profile_kb(tg_id, user.is_blocked, is_owner_id(tg_id))
    if isinstance(message_or_call, Message):
        await message_or_call.answer(text, reply_markup=kb)
    else:
        await message_or_call.message.edit_text(text, reply_markup=kb)


@router.callback_query(F.data.startswith("admin:block:"))
async def block_user(call: CallbackQuery, session, db_user, admin_permissions=None):
    if not _need(call, admin_permissions or [], "users"):
        return await _deny(call)
    tg_id = int(call.data.split(":")[-1])
    if is_owner_id(tg_id):
        await call.answer("⛔ OWNER ni bloklab bo'lmaydi.", show_alert=True)
        return
    user = await repo.get_user(session, tg_id)
    if user:
        user.is_blocked, user.block_reason = True, "Admin tomonidan bloklandi"
        await repo.log_admin_action(session, db_user.telegram_id, "block_user", tg_id)
        await _show_profile(call, session, tg_id)
    await call.answer()


@router.callback_query(F.data.startswith("admin:unblock:"))
async def unblock_user(call: CallbackQuery, session, db_user, admin_permissions=None):
    if not _need(call, admin_permissions or [], "users"):
        return await _deny(call)
    tg_id = int(call.data.split(":")[-1])
    user = await repo.get_user(session, tg_id)
    if user:
        user.is_blocked, user.block_reason = False, ""
        await repo.log_admin_action(session, db_user.telegram_id, "unblock_user", tg_id)
        await _show_profile(call, session, tg_id)
    await call.answer()


@router.callback_query(F.data.startswith("admin:limit:"))
async def limit_prompt(call: CallbackQuery, state: FSMContext, admin_permissions=None):
    if not _need(call, admin_permissions or [], "users"):
        return await _deny(call)
    tg_id = int(call.data.split(":")[-1])
    await state.update_data(target_tg=tg_id)
    await state.set_state(AdminFlow.waiting_limit)
    await call.message.edit_text(
        f"🎚 <code>{tg_id}</code> uchun kunlik ovoz limitini son bilan yuboring.\n"
        "<b>-1</b> = standart limitga qaytarish.",
        reply_markup=back_kb(f"admin:profile:{tg_id}", "🔙 Profil"))
    await call.answer()


@router.callback_query(F.data.startswith("admin:profile:"))
async def profile_cb(call: CallbackQuery, session):
    await _show_profile(call, session, int(call.data.split(":")[-1]))
    await call.answer()


@router.message(AdminFlow.waiting_limit, F.text)
async def set_limit(message: Message, state: FSMContext, session, db_user):
    data = await state.get_data()
    await state.clear()
    try:
        val = int((message.text or "").strip())
    except ValueError:
        await message.answer("⚠️ Son yuboring.")
        return
    user = await repo.get_user(session, int(data.get("target_tg", 0)))
    if user:
        user.daily_limit_override = None if val < 0 else val
        await repo.log_admin_action(session, db_user.telegram_id, "set_limit", user.telegram_id, str(val))
        await message.answer(f"✅ Limit yangilandi: {user.daily_limit_override if user.daily_limit_override is not None else 'standart'}",
                             reply_markup=back_kb("admin:users:0", "🔙 Foydalanuvchilar"))


@router.callback_query(F.data.startswith("admin:activity:"))
async def user_activity(call: CallbackQuery, session, admin_permissions=None):
    if not _need(call, admin_permissions or [], "users"):
        return await _deny(call)
    tg_id = int(call.data.split(":")[-1])
    rows = await repo.recent_generations(session, limit=50)
    rows = [r for r in rows if r.user_tg == tg_id][:10]
    if not rows:
        await call.answer("Faollik tarixi bo'sh.", show_alert=True)
        return
    lines = [f"📜 <b>Faollik:</b> <code>{tg_id}</code>\n"]
    for r in rows:
        lines.append(f"• {r.created_at:%d.%m %H:%M} — {r.status} ({r.char_count} belgi) {trunc(r.reason, 30)}")
    await call.message.edit_text("\n".join(lines), reply_markup=back_kb(f"admin:profile:{tg_id}", "🔙 Profil"))
    await call.answer()


# ---------- Statistika ----------
@router.callback_query(F.data.startswith("admin:stats:"))
async def admin_stats(call: CallbackQuery, session, admin_permissions=None):
    if not _need(call, admin_permissions or [], "stats"):
        return await _deny(call)
    period = call.data.split(":")[-1]
    days = {"day": 1, "week": 7, "month": 30}.get(period, 1)
    series = await stats_service.daily_series(session, days)
    total_ok = sum(x[1] for x in series)
    total_rej = sum(x[2] for x in series)
    if days == 1:
        bar_text = ""
    else:
        mx = max([x[1] for x in series] + [1])
        bar_text = "\n".join(f"{d}  {'█' * max(0, int(v / mx * 20))} {v}" for d, v, _ in series)
    text = (f"📊 <b>Statistika ({period})</b>\n\n"
            f"🎙 Ovozlar: <b>{total_ok}</b>\n⚠️ Rad etilgan: <b>{total_rej}</b>\n")
    if bar_text:
        text += "\n" + bar_text
    await call.message.edit_text(text, reply_markup=stats_period_kb())
    await call.answer()


# ---------- Broadcast ----------
@router.callback_query(F.data == "admin:bcast:menu")
async def bcast_menu(call: CallbackQuery, admin_permissions=None):
    if not _need(call, admin_permissions or [], "broadcast"):
        return await _deny(call)
    await call.message.edit_text("📢 Yuborish turini tanlang:\nYuborishdan oldin preview va tasdiq so'raladi.",
                                 reply_markup=broadcast_menu_kb())
    await call.answer()


@router.callback_query(F.data == "admin:bcast:text")
async def bcast_text_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminFlow.waiting_broadcast_text)
    await call.message.edit_text("✉️ Barcha foydalanuvchilarga yuboriladigan matnni yuboring:")
    await call.answer()


@router.message(AdminFlow.waiting_broadcast_text, F.text)
async def bcast_text_got(message: Message, state: FSMContext, session):
    text = (message.text or "").strip()
    if not text:
        return
    total = await repo.count_users(session)
    await state.update_data(bcast_text=text, bcast_photo="")
    await state.set_state(AdminFlow.waiting_broadcast_confirm)
    await message.answer(
        f"👀 <b>Preview</b> ({total} foydalanuvchiga):\n\n{text}",
        reply_markup=confirm_kb("admin:bcast:send", "admin:bcast:menu"))


@router.callback_query(F.data == "admin:bcast:photo")
async def bcast_photo_prompt(call: CallbackQuery, state: FSMContext):
    await state.set_state(AdminFlow.waiting_broadcast_photo)
    await call.message.edit_text("🖼 Rasm yuboring (izohga matn yozishingiz mumkin):")
    await call.answer()


@router.message(AdminFlow.waiting_broadcast_photo, F.photo)
async def bcast_photo_got(message: Message, state: FSMContext, session):
    photo_id = message.photo[-1].file_id
    caption = (message.caption or "").strip()
    total = await repo.count_users(session)
    await state.update_data(bcast_text=caption, bcast_photo=photo_id)
    await state.set_state(AdminFlow.waiting_broadcast_confirm)
    await message.answer_photo(photo=photo_id, caption=f"👀 Preview ({total} foydalanuvchiga):\n\n{caption}",
                               reply_markup=confirm_kb("admin:bcast:send", "admin:bcast:menu"))


@router.callback_query(F.data == "admin:bcast:send")
async def bcast_send(call: CallbackQuery, state: FSMContext, session, db_user, bot: Bot, admin_permissions=None):
    if not _need(call, admin_permissions or [], "broadcast"):
        return await _deny(call)
    data = await state.get_data()
    await state.clear()
    row = await repo.create_broadcast(session, data.get("bcast_text", ""), data.get("bcast_photo", ""),
                                      db_user.telegram_id)
    await repo.log_admin_action(session, db_user.telegram_id, "broadcast", row.id)
    await session.commit()  # broadcast alohida sessiyada ishlashi uchun
    await call.message.edit_text("🚀 Yuborish boshlandi. Tugagach shu yerga hisobot yuboriladi.")
    await call.answer()
    import asyncio
    asyncio.create_task(run_broadcast(bot, row.id, row.text, row.photo_file_id,
                                      notify_tg=db_user.telegram_id))


# ---------- ElevenLabs ----------
@router.callback_query(F.data == "admin:el:status")
async def el_status(call: CallbackQuery, session, admin_permissions=None):
    if not _need(call, admin_permissions or [], "elevenlabs"):
        return await _deny(call)
    await call.answer("🔍 ElevenLabs holati tekshirilmoqda...")
    st = await ElevenLabsService().account_status()
    fails = await repo.count_generations(session, statuses=("failed",))
    last = await repo.recent_generations(session, limit=5)
    lines = ["🎙 <b>ElevenLabs boshqaruvi</b>\n"]
    if st.ok:
        lines.append(f"✅ API holati: <b>ulangan</b>\n🔤 Belgilar: {st.character_used} / {st.character_limit}\n"
                     f"🎧 Ovozlar soni: {st.voices_count}\n❌ Xato generatsiyalar: {fails}")
    else:
        lines.append(f"❌ API holati: <b>ulanib bo'lmadi</b> ({st.detail})\nKalitni tekshiring (ELEVENLABS_API_KEY).")
    if last:
        lines.append("\n<b>So'nggi generatsiyalar:</b>")
        for r in last:
            lines.append(f"• {r.created_at:%d.%m %H:%M} — {r.voice_key} · {r.status} · {r.char_count} belgi")
    await call.message.edit_text("\n".join(lines), reply_markup=back_kb("admin:home", "🔙 Admin panel"))


# ---------- Bot sozlamalari (faqat OWNER) ----------
@router.callback_query(F.data == "admin:settings:home")
async def bot_settings_home(call: CallbackQuery, session, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Bu bo'lim faqat OWNER uchun.")
    maint = await repo.get_bool_setting(session, "maintenance_mode", False)
    bot_off = await repo.get_bool_setting(session, "bot_off", False)
    vlim = await repo.get_int_setting(session, "free_daily_voice_limit", settings.default_daily_voice_limit)
    alim = await repo.get_int_setting(session, "free_daily_ai_limit", settings.default_daily_ai_limit)
    maxlen = await repo.get_int_setting(session, "max_text_length", settings.max_text_length)
    bot_state = "O'CHIQ" if bot_off else "YOQILGAN"
    text = (f"⚙️ <b>Bot sozlamalari</b>\n\n🎙 Kunlik ovoz limiti: <b>{vlim}</b>\n"
            f"✨ Kunlik AI limiti: <b>{alim}</b>\n🔤 Maks. matn: <b>{maxlen}</b> belgi\n"
            f"🔧 Texnik rejim: <b>{'ON' if maint else 'OFF'}</b> · ⏻ Bot: <b>{bot_state}</b>")
    await call.message.edit_text(text, reply_markup=settings_admin_kb(maint, bot_off))
    await call.answer()


@router.callback_query(F.data.startswith("admin:set:"))
async def bot_setting_action(call: CallbackQuery, state: FSMContext, session, db_user, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Faqat OWNER.")
    key = call.data.split(":")[-1]
    if key in ("maintenance", "bot_off"):
        setting_key = "maintenance_mode" if key == "maintenance" else "bot_off"
        cur = await repo.get_bool_setting(session, setting_key, False)
        await repo.set_setting(session, setting_key, "false" if cur else "true", db_user.telegram_id)
        await repo.log_admin_action(session, db_user.telegram_id, f"setting_{setting_key}", "", str(not cur))
        await bot_settings_home(call, session, is_owner)
        return
    prompts = {
        "voice_limit": (AdminFlow.waiting_voice_limit, "🎙 Kunlik bepul ovoz limitini son bilan yuboring:"),
        "ai_limit": (AdminFlow.waiting_ai_limit, "✨ Kunlik AI limitini son bilan yuboring:"),
        "max_len": (AdminFlow.waiting_max_len, "🔤 Maksimal matn uzunligini (belgi) son bilan yuboring:"),
    }
    st, prompt = prompts[key]
    await state.set_state(st)
    await call.message.edit_text(prompt)
    await call.answer()


async def _set_int_setting(message: Message, state: FSMContext, session, db_user, key: str):
    await state.clear()
    try:
        val = int((message.text or "").strip())
        if not (0 < val <= 100000):
            raise ValueError
    except ValueError:
        await message.answer("⚠️ 1 dan 100000 gacha son yuboring.")
        return
    await repo.set_setting(session, key, str(val), db_user.telegram_id)
    await repo.log_admin_action(session, db_user.telegram_id, f"setting_{key}", "", str(val))
    await message.answer("✅ Saqlandi.", reply_markup=back_kb("admin:settings:home", "🔙 Sozlamalar"))


@router.message(AdminFlow.waiting_voice_limit, F.text)
async def _sv(message: Message, state: FSMContext, session, db_user):
    await _set_int_setting(message, state, session, db_user, "free_daily_voice_limit")


@router.message(AdminFlow.waiting_ai_limit, F.text)
async def _sa(message: Message, state: FSMContext, session, db_user):
    await _set_int_setting(message, state, session, db_user, "free_daily_ai_limit")


@router.message(AdminFlow.waiting_max_len, F.text)
async def _sm(message: Message, state: FSMContext, session, db_user):
    await _set_int_setting(message, state, session, db_user, "max_text_length")


# ---------- Xavfsizlik ----------
@router.callback_query(F.data == "admin:sec:home")
async def sec_home(call: CallbackQuery, admin_permissions=None):
    if not _need(call, admin_permissions or [], "security"):
        return await _deny(call)
    await call.message.edit_text("🛡 <b>Xavfsizlik</b>\n\nSpam nazorati, rate limiting faol. "
                                 "Shubhali urinishlar va admin faoliyati:", reply_markup=security_kb())
    await call.answer()


@router.callback_query(F.data == "admin:sec:blocked")
async def sec_blocked(call: CallbackQuery, session, admin_permissions=None):
    if not _need(call, admin_permissions or [], "security"):
        return await _deny(call)
    rows = await repo.blocked_users(session)
    if not rows:
        text = "⛔ Bloklangan foydalanuvchilar yo'q."
    else:
        text = "⛔ <b>Bloklanganlar:</b>\n" + "\n".join(
            f"• @{u.username or '-'} · <code>{u.telegram_id}</code>" for u in rows[:20])
    await call.message.edit_text(text, reply_markup=back_kb("admin:sec:home", "🔙 Xavfsizlik"))
    await call.answer()


@router.callback_query(F.data == "admin:sec:rejected")
async def sec_rejected(call: CallbackQuery, session, admin_permissions=None):
    if not _need(call, admin_permissions or [], "security"):
        return await _deny(call)
    rows = await repo.recent_generations(session, limit=15, statuses=("rejected", "failed"))
    if not rows:
        text = "⚠️ Rad etilgan yozuvlar yo'q."
    else:
        text = "⚠️ <b>So'nggi rad etilganlar:</b>\n" + "\n".join(
            f"• <code>{r.user_tg}</code> — {r.reason or r.status}" for r in rows)
    await call.message.edit_text(text, reply_markup=back_kb("admin:sec:home", "🔙 Xavfsizlik"))
    await call.answer()


@router.callback_query(F.data == "admin:sec:actions")
async def sec_actions(call: CallbackQuery, session, admin_permissions=None, is_owner: bool = False):
    if not _need(call, admin_permissions or [], "security"):
        return await _deny(call)
    from sqlalchemy import select
    from bot.database.models import AdminAction
    rows = (await session.execute(select(AdminAction).order_by(AdminAction.id.desc()).limit(15))).scalars().all()
    if not rows:
        text = "📜 Admin faoliyati tarixi bo'sh."
    else:
        text = "📜 <b>Admin faoliyati:</b>\n" + "\n".join(
            f"• {r.created_at:%d.%m %H:%M} — <code>{r.admin_tg}</code> {r.action} {trunc(r.target, 20)}" for r in rows)
    await call.message.edit_text(text, reply_markup=back_kb("admin:sec:home", "🔙 Xavfsizlik"))
    await call.answer()


# ---------- Backup ----------
@router.callback_query(F.data == "admin:backup:home")
async def backup_home(call: CallbackQuery, admin_permissions=None):
    if not _need(call, admin_permissions or [], "backup"):
        return await _deny(call)
    files = backup_service.list_backups()
    text = f"💾 <b>Backup</b>\n\nMavjud zaxiralar: <b>{len(files)}</b>"
    if files:
        text += "\n" + "\n".join(f"• {f}" for f in files[:10])
    await call.message.edit_text(text, reply_markup=backup_kb(files))
    await call.answer()


@router.callback_query(F.data == "admin:backup:create")
async def backup_create(call: CallbackQuery, session, db_user, admin_permissions=None):
    if not _need(call, admin_permissions or [], "backup"):
        return await _deny(call)
    await call.answer("💾 Backup yaratilmoqda...")
    path = await backup_service.create_backup(session)
    await repo.log_admin_action(session, db_user.telegram_id, "backup_create", path)
    await call.message.edit_text(f"✅ Backup yaratildi:\n<code>{path}</code>\n\n"
                                 "Eslatma: Render'da fayl tizimi vaqtinchalik — backupni "
                                 "lokal nusxalab oling yoki Postgres'ning o'z backupidan foydalaning.",
                                 reply_markup=back_kb("admin:backup:home", "🔙 Backup"))


@router.callback_query(F.data.startswith("admin:backup:restore:"))
async def backup_restore_prompt(call: CallbackQuery, state: FSMContext, is_owner: bool = False, admin_permissions=None):
    if not is_owner:
        return await _deny(call, "⛔ Tiklash faqat OWNER uchun (xavfsizlik).")
    filename = call.data.split(":", 3)[-1]
    await state.update_data(restore_file=filename)
    await state.set_state(AdminFlow.waiting_restore_confirm)
    await call.message.edit_text(
        f"⚠️ <b>{filename}</b> zaxirasini tiklash joriy ma'lumotlarni almashtiradi. Ishonchingiz komilmi?",
        reply_markup=confirm_kb("admin:backup:restore_confirm", "admin:backup:home"))
    await call.answer()


@router.callback_query(F.data == "admin:backup:restore_confirm")
async def backup_restore_do(call: CallbackQuery, state: FSMContext, session, db_user, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Faqat OWNER.")
    data = await state.get_data()
    await state.clear()
    try:
        count = await backup_service.restore_backup(session, data.get("restore_file", ""))
    except Exception as exc:
        await call.message.edit_text(f"❌ Tiklash xatosi: {type(exc).__name__}",
                                     reply_markup=back_kb("admin:backup:home", "🔙 Backup"))
        return
    await repo.log_admin_action(session, db_user.telegram_id, "backup_restore", data.get("restore_file", ""), str(count))
    await call.message.edit_text(f"✅ Tiklandi ({count} yozuv). Botni qayta ishga tushiring.",
                                 reply_markup=back_kb("admin:home", "🔙 Admin panel"))
    await call.answer()


# ---------- Yordamchi adminlar (faqat OWNER) ----------
@router.callback_query(F.data == "admin:subadmins:home")
async def subadmins_home(call: CallbackQuery, session, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Faqat OWNER.")
    rows = await repo.list_admins(session)
    lines = ["👑 <b>Yordamchi adminlar</b>\n"]
    if not rows:
        lines.append("Hozircha yordamchi adminlar yo'q.")
    for r in rows:
        try:
            perms = ", ".join(json.loads(r.permissions or "[]"))
        except json.JSONDecodeError:
            perms = ""
        lines.append(f"• <code>{r.telegram_id}</code> — {perms or 'ruxsatsiz'} {'🟢' if r.is_active else '🔴'}")
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Admin qo'shish", callback_data="admin:subadmins:add")],
        *[ [InlineKeyboardButton(text=f"🗑 {r.telegram_id} ni o'chirish",
                                  callback_data=f"admin:subadmins:remove:{r.telegram_id}")] for r in rows],
        [InlineKeyboardButton(text="🔙 Admin panel", callback_data="admin:home")],
    ])
    await call.message.edit_text("\n".join(lines), reply_markup=kb)
    await call.answer()


@router.callback_query(F.data == "admin:subadmins:add")
async def subadmin_add_prompt(call: CallbackQuery, state: FSMContext, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Faqat OWNER.")
    await state.set_state(AdminFlow.waiting_new_admin_id)
    await state.update_data(new_admin_perms=[])
    await call.message.edit_text("👤 Yordamchi admin Telegram ID sini yuboring:")
    await call.answer()


@router.message(AdminFlow.waiting_new_admin_id, F.text)
async def subadmin_add_id(message: Message, state: FSMContext):
    try:
        tg_id = int((message.text or "").strip())
    except ValueError:
        await message.answer("⚠️ Raqam yuboring.")
        return
    if tg_id == settings.owner_id:
        await message.answer("👑 OWNER allaqachon to'liq huquqga ega.")
        await state.clear()
        return
    await state.update_data(new_admin_tg=tg_id, new_admin_perms=[])
    await state.set_state(AdminFlow.waiting_restore_confirm)  # holat sifatida qayta ishlatiladi? yo'q — alohida:
    # Eslatma: holat nomi muhim emas, callbacklar perms tanlaydi; saqlashda tozalanadi.
    await message.answer("🔑 Ruxsatlarni belgilang (tugmalarni bosing), keyin «Saqlash»:", reply_markup=subadmin_perms_kb(set()))


@router.callback_query(F.data.startswith("admin:subadmins:perm:"))
async def subadmin_perm_toggle(call: CallbackQuery, state: FSMContext, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Faqat OWNER.")
    data = await state.get_data()
    perms = set(data.get("new_admin_perms") or [])
    key = call.data.split(":")[-1]
    perms.discard(key) if key in perms else perms.add(key)
    await state.update_data(new_admin_perms=sorted(perms))
    await call.message.edit_reply_markup(reply_markup=subadmin_perms_kb(perms))
    await call.answer()


@router.callback_query(F.data == "admin:subadmins:save")
async def subadmin_save(call: CallbackQuery, state: FSMContext, session, db_user, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Faqat OWNER.")
    data = await state.get_data()
    tg_id = int(data.get("new_admin_tg", 0) or 0)
    if not tg_id or tg_id == settings.owner_id:
        await call.answer("ID topilmadi.", show_alert=True)
        return
    existing = await repo.get_admin(session, tg_id)
    perms = json.dumps(data.get("new_admin_perms") or [])
    if existing is None:
        session.add(AdminUser(telegram_id=tg_id, permissions=perms, is_active=True, granted_by=db_user.telegram_id))
    else:
        existing.permissions, existing.is_active = perms, True
    await repo.log_admin_action(session, db_user.telegram_id, "subadmin_save", tg_id, perms)
    await state.clear()
    await call.answer("✅ Saqlandi", show_alert=True)
    await subadmins_home(call, session, is_owner=True)


@router.callback_query(F.data.startswith("admin:subadmins:remove:"))
async def subadmin_remove(call: CallbackQuery, session, db_user, is_owner: bool = False):
    if not is_owner:
        return await _deny(call, "⛔ Faqat OWNER.")
    tg_id = int(call.data.split(":")[-1])
    if tg_id == settings.owner_id:
        await call.answer("⛔ OWNER o'chirilmaydi.", show_alert=True)
        return
    row = await repo.get_admin(session, tg_id)
    if row:
        await session.delete(row)
        await repo.log_admin_action(session, db_user.telegram_id, "subadmin_remove", tg_id)
    await call.answer("O'chirildi")
    await subadmins_home(call, session, is_owner=True)
