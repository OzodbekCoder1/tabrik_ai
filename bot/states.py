from aiogram.fsm.state import State, StatesGroup


class CreateTabrik(StatesGroup):
    waiting_text = State()
    confirming = State()          # tabrik:text approve/reedit/cancel
    waiting_reedit = State()


class AiWrite(StatesGroup):
    waiting_name = State()
    waiting_relation_text = State()   # relation = "boshqa" tanlansa erkin matn
    confirming = State()              # aiwrite:approve/reedit/cancel
    waiting_extra = State()


class AdminFlow(StatesGroup):
    waiting_search = State()
    waiting_limit = State()
    waiting_new_admin_id = State()
    waiting_broadcast_text = State()
    waiting_broadcast_photo = State()
    waiting_broadcast_confirm = State()
    waiting_voice_limit = State()
    waiting_ai_limit = State()
    waiting_max_len = State()
    waiting_restore_confirm = State()
