"""Tabrik yaratish: matn -> AI tekshiruv/tahrir -> tasdiq -> ElevenLabs voice."""
import html
import logging
from datetime import datetime, timezone

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database import repositories as repo
from bot.keyboards.inline import back_kb, edit_confirm_kb, main_menu_kb
from bot.services import ai_service
from bot.services.ai_service import AIServiceError
from bot.services.elevenlabs_service import ElevenLabsError
from bot.services.voice_delivery import LimitExceeded, deliver_voice
from bot.states import CreateTabrik
from bot.utils import texts
from bot.utils.helpers import text_hash

log = logging.getLogger(__name__)
router = Router(name="tabrik")


async def _process_text(message: Message, state: FSMContext, session, db_user, text: str) -> None:
    """Kiritilgan matnni AI orqali tekshirib, tahrirlanganini tasdiqqa chiqaradi."""
    max_len = await repo.get_int_setting(session, "max_text_length", 1000)
    status = await message.answer(texts.STATUS_RECEIVED)
    # Takroriy matn himoyasi: 60 soniya ichida bir xil matn ikkinchi marta ishlatilmaydi
    h = text_hash(text)
    now = datetime.now(timezone.utc)
    if db_user.last_text_hash == h and db_user.last_text_at and (now - db_user.last_text_at).total_seconds() < 60:
        await status.edit_text("⏳ Bu matn allaqachon yuborilgan. Biroz kuting yoki matnni o'zgartiring.")
        return
    db_user.last_text_hash, db_user.last_text_at = h, now

    await status.edit_text(texts.STATUS_CHECKING)
    try:
        result = await ai_service.check_and_edit(text, max_len)
    except AIServiceError as exc:
        await status.edit_text(f"⚠️ {exc}")
        await state.set_state(CreateTabrik.waiting_text)
        return

    if not result.approved:
        await repo.log_generation(session, db_user.telegram_id, text, "", db_user.voice_key,
                                  len(text), "rejected", result.category)
        await status.edit_text(texts.REJECTED)
        await state.set_state(CreateTabrik.waiting_text)
        return

    await status.edit_text(texts.STATUS_EDITING)
    await state.update_data(original_text=text, edited_text=result.edited_text)
    await state.set_state(CreateTabrik.confirming)
    await status.delete()
    await message.answer(
        "✍️ <b>Tahrirlangan matn:</b>\n\n" + html.escape(result.edited_text),
        reply_markup=edit_confirm_kb("tabrik"))


@router.message(CreateTabrik.waiting_text, F.text)
async def got_text(message: Message, state: FSMContext, session, db_user):
    await _process_text(message, state, session, db_user, message.text or "")


@router.message(CreateTabrik.waiting_reedit, F.text)
async def got_reedit(message: Message, state: FSMContext, session, db_user):
    await _process_text(message, state, session, db_user, message.text or "")


@router.callback_query(CreateTabrik.confirming, F.data == "tabrik:approve")
async def approve(call: CallbackQuery, state: FSMContext, session, db_user, bot: Bot):
    data = await state.get_data()
    edited = data.get("edited_text", "")
    original = data.get("original_text", edited)
    if not edited:
        await call.answer("Matn topilmadi. Qayta yuboring.", show_alert=True)
        return
    await call.message.edit_text(texts.STATUS_VOICE)
    try:
        await deliver_voice(bot, call.message, session, db_user, original, edited)
    except LimitExceeded as exc:
        await call.message.edit_text(f"⚠️ {exc}", reply_markup=main_menu_kb())
    except ElevenLabsError as exc:
        await call.message.edit_text(f"⚠️ {exc}\nKeyinroq qayta urinib ko'ring.",
                                     reply_markup=edit_confirm_kb("tabrik"))
        await state.set_state(CreateTabrik.confirming)
        await call.answer()
        return
    await state.clear()
    try:
        await call.message.edit_text(texts.STATUS_DONE)
    except Exception:
        pass
    await call.answer()


@router.callback_query(CreateTabrik.confirming, F.data == "tabrik:reedit")
async def reedit(call: CallbackQuery, state: FSMContext):
    await state.set_state(CreateTabrik.waiting_reedit)
    await call.message.edit_text("✏️ Yangi matnni yuboring — AI uni qayta tahrirlaydi.",
                                 reply_markup=back_kb("menu:home"))
    await call.answer()


@router.callback_query(CreateTabrik.confirming, F.data == "tabrik:cancel")
async def cancel(call: CallbackQuery, state: FSMContext, is_owner: bool = False, is_admin: bool = False):
    await state.clear()
    await call.message.edit_text("❌ Bekor qilindi.", reply_markup=main_menu_kb(is_owner, is_admin))
    await call.answer()


@router.message(StateFilter(None), F.text)
async def plain_text_hint(message: Message, is_owner: bool = False, is_admin: bool = False):
    """Holat tanlanmay yuborilgan oddiy matn — menyuga yo'naltirish."""
    await message.answer("🎙 Tabrik yaratish uchun «Tabrik yaratish» tugmasini bosing va matnni yuboring.",
                         reply_markup=main_menu_kb(is_owner, is_admin))
