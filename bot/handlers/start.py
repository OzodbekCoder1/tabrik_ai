""" /start, asosiy menyu callbacklari, yordam, haqida, mening statistikam."""
import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.database import repositories as repo
from bot.keyboards.inline import back_kb, main_menu_kb
from bot.states import CreateTabrik
from bot.utils import texts
from config.config import settings

log = logging.getLogger(__name__)
router = Router(name="start")


def _menu(db_user=None, is_owner: bool = False, is_admin: bool = False):
    return main_menu_kb(is_owner=is_owner, is_admin=is_admin)


@router.message(CommandStart())
async def cmd_start(message: Message, is_owner: bool = False, is_admin: bool = False,
                    state: FSMContext | None = None):
    if state:
        await state.clear()
    await message.answer(texts.WELCOME, reply_markup=_menu(is_owner=is_owner, is_admin=is_admin))


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(texts.HELP, reply_markup=_menu())


@router.callback_query(F.data == "menu:home")
async def cb_home(call: CallbackQuery, is_owner: bool = False, is_admin: bool = False,
                  state: FSMContext | None = None):
    if state:
        await state.clear()
    await call.message.edit_text(texts.WELCOME, reply_markup=_menu(is_owner=is_owner, is_admin=is_admin))
    await call.answer()


@router.callback_query(F.data == "menu:create")
async def cb_create(call: CallbackQuery, state: FSMContext):
    await state.set_state(CreateTabrik.waiting_text)
    await state.update_data(original_text="", edited_text="")
    await call.message.edit_text(texts.SEND_TEXT_PROMPT,
                                 reply_markup=back_kb("menu:home"))
    await call.answer()


@router.callback_query(F.data == "menu:about")
async def cb_about(call: CallbackQuery):
    await call.message.edit_text(texts.ABOUT, reply_markup=_menu())
    await call.answer()


@router.callback_query(F.data == "menu:help")
async def cb_help(call: CallbackQuery):
    await call.message.edit_text(texts.HELP, reply_markup=_menu())
    await call.answer()


@router.callback_query(F.data == "menu:my_stats")
async def cb_my_stats(call: CallbackQuery, session, db_user):
    repo.reset_daily_usage_if_needed(db_user)
    v_limit = await repo.effective_voice_limit(session, db_user)
    a_limit = await repo.effective_ai_limit(session)
    total = await repo.count_generations(session, statuses=("success",), user_tg=db_user.telegram_id)
    text = (
        "📊 <b>Mening statistikam</b>\n\n"
        f"🎙 Bugungi ovozlar: <b>{db_user.daily_voice_used}</b> / {v_limit}\n"
        f"✨ Bugungi AI tabriklar: <b>{db_user.daily_ai_used}</b> / {a_limit}\n"
        f"🏆 Jami tayyor tabriklar: <b>{total}</b>\n"
        f"🎧 Tanlangan ovoz: <b>{db_user.voice_key}</b>\n"
        f"✨ Uslub: <b>{db_user.style}</b>"
    )
    await call.message.edit_text(text, reply_markup=back_kb("menu:home", "🔙 Bosh menyu"))
    await call.answer()
