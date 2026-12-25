"""AI orqali yangi tabrik yozish: ism -> munosabat -> uslub -> qo'shimcha tilak."""
import html

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database import repositories as repo
from bot.keyboards.inline import edit_confirm_kb, main_menu_kb, relation_kb, skip_extra_kb, style_pick_kb
from bot.services import ai_service
from bot.services.ai_service import AIServiceError
from bot.services.elevenlabs_service import ElevenLabsError
from bot.services.voice_delivery import LimitExceeded, deliver_voice
from bot.states import AiWrite
from bot.utils import texts

router = Router(name="ai_write")


@router.callback_query(F.data == "menu:ai_write")
async def start_ai_write(call: CallbackQuery, state: FSMContext):
    await state.set_state(AiWrite.waiting_name)
    await call.message.edit_text("✨ <b>AI tabrik yozish</b>\n\nTabrik kim uchun? Ismini yozing:")
    await call.answer()


@router.message(AiWrite.waiting_name, F.text)
async def got_name(message: Message, state: FSMContext):
    name = (message.text or "").strip()[:60]
    if len(name) < 2:
        await message.answer("Ism juda qisqa. To'liq ism yozing:")
        return
    await state.update_data(name=name)
    await state.set_state(AiWrite.waiting_relation_text)
    await message.answer("Qarindoshlik / munosabat turini tanlang:", reply_markup=relation_kb())


@router.callback_query(AiWrite.waiting_relation_text, F.data.startswith("aiwrite:rel:"))
async def got_relation(call: CallbackQuery, state: FSMContext):
    rel = call.data.split(":")[-1]
    if rel == "boshqa":
        await call.message.edit_text("Munosabatni o'z so'zingiz bilan yozing (masalan: tog'am, ustozim):")
        await call.answer()
        return  # waiting_relation_text holatida qoladi, keyingi matn qabul qilinadi
    await state.update_data(relation=rel)
    await state.set_state(AiWrite.waiting_extra)  # uslub bosqichi shu holatda callback orqali
    await call.message.edit_text("Tabrik uslubini tanlang:", reply_markup=style_pick_kb())
    await call.answer()


@router.message(AiWrite.waiting_relation_text, F.text)
async def got_relation_text(message: Message, state: FSMContext):
    rel = (message.text or "").strip()[:40]
    if len(rel) < 2:
        await message.answer("Biroz batafsilroq yozing:")
        return
    await state.update_data(relation=rel)
    await state.set_state(AiWrite.waiting_extra)
    await message.answer("Tabrik uslubini tanlang:", reply_markup=style_pick_kb())


@router.callback_query(AiWrite.waiting_extra, F.data.startswith("aiwrite:style:"))
async def got_style(call: CallbackQuery, state: FSMContext):
    await state.update_data(style=call.data.split(":")[-1])
    await call.message.edit_text(
        "Qo'shimcha tilak bo'lsa yozing (masalan: «sog'liq tilayman») yoki o'tkazib yuboring:",
        reply_markup=skip_extra_kb())
    await call.answer()


@router.callback_query(AiWrite.waiting_extra, F.data == "aiwrite:extra:skip")
async def skip_extra(call: CallbackQuery, state: FSMContext, session, db_user, bot: Bot):
    await state.update_data(extra="")
    await _generate(call.message, state, session, db_user, bot)
    await call.answer()


@router.message(AiWrite.waiting_extra, F.text)
async def got_extra(message: Message, state: FSMContext, session, db_user, bot: Bot):
    await state.update_data(extra=(message.text or "").strip()[:200])
    await _generate(message, state, session, db_user, bot)


async def _generate(message: Message, state: FSMContext, session, db_user, bot: Bot) -> None:
    data = await state.get_data()
    repo.reset_daily_usage_if_needed(db_user)
    ai_limit = await repo.effective_ai_limit(session)
    if db_user.daily_ai_used >= ai_limit:
        await message.answer(f"⚠️ Kunlik AI tabrik limiti tugadi ({db_user.daily_ai_used}/{ai_limit}).",
                             reply_markup=main_menu_kb())
        await state.clear()
        return
    status = await message.answer(texts.STATUS_CHECKING)
    try:
        result = await ai_service.generate_tabrik(
            data.get("name", ""), data.get("relation", "yaqin inson"),
            data.get("style", "samimiy"), data.get("extra", ""))
    except AIServiceError as exc:
        await status.edit_text(f"⚠️ {exc}")
        await state.clear()
        return
    if not result.approved:
        await repo.log_generation(session, db_user.telegram_id, f"AI yozuv: {data.get('name','')}", "",
                                  db_user.voice_key, 0, "rejected", result.category)
        await status.edit_text(texts.REJECTED)
        await state.clear()
        return
    db_user.daily_ai_used += 1
    await state.update_data(edited_text=result.edited_text,
                            original_text=f"AI tabrik ({data.get('name','')})")
    await state.set_state(AiWrite.confirming)
    await status.edit_text("✍️ <b>AI tayyorlagan tabrik:</b>\n\n" + html.escape(result.edited_text),
                           reply_markup=edit_confirm_kb("aiwrite"))


@router.callback_query(AiWrite.confirming, F.data == "aiwrite:approve")
async def approve(call: CallbackQuery, state: FSMContext, session, db_user, bot: Bot):
    data = await state.get_data()
    edited = data.get("edited_text", "")
    if not edited:
        await call.answer("Matn topilmadi.", show_alert=True)
        return
    await call.message.edit_text(texts.STATUS_VOICE)
    try:
        await deliver_voice(bot, call.message, session, db_user,
                            data.get("original_text", edited), edited)
    except LimitExceeded as exc:
        await call.message.edit_text(f"⚠️ {exc}", reply_markup=main_menu_kb())
    except ElevenLabsError as exc:
        await call.message.edit_text(f"⚠️ {exc}", reply_markup=edit_confirm_kb("aiwrite"))
        await call.answer()
        return
    await state.clear()
    try:
        await call.message.edit_text(texts.STATUS_DONE)
    except Exception:
        pass
    await call.answer()


@router.callback_query(AiWrite.confirming, F.data == "aiwrite:reedit")
async def reedit(call: CallbackQuery, state: FSMContext):
    await state.set_state(AiWrite.waiting_name)
    await call.message.edit_text("✨ Qaytadan boshlaymiz. Tabrik kim uchun? Ismini yozing:")
    await call.answer()


@router.callback_query(AiWrite.confirming, F.data.in_({"aiwrite:cancel"}))
async def cancel(call: CallbackQuery, state: FSMContext, is_owner: bool = False, is_admin: bool = False):
    await state.clear()
    await call.message.edit_text("❌ Bekor qilindi.", reply_markup=main_menu_kb(is_owner, is_admin))
    await call.answer()


@router.callback_query(F.data == "aiwrite:cancel")
async def cancel_any(call: CallbackQuery, state: FSMContext, is_owner: bool = False, is_admin: bool = False):
    await state.clear()
    await call.message.edit_text("❌ Bekor qilindi.", reply_markup=main_menu_kb(is_owner, is_admin))
    await call.answer()
