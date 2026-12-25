from bot.filters.admin_filter import is_owner_id
from bot.keyboards.inline import main_menu_kb, voice_kb
from bot.services.elevenlabs_service import VOICES
from config.config import settings


def test_owner_id_from_env_default():
    assert settings.owner_id == 8256467158
    assert is_owner_id(8256467158)
    assert not is_owner_id(123456)
    assert not is_owner_id(None)


def _callbacks(kb):
    return [btn.callback_data for row in kb.inline_keyboard for btn in row]


def test_owner_sees_admin_button():
    cbs = _callbacks(main_menu_kb(is_owner=True))
    assert "admin:home" in cbs
    assert "menu:create" in cbs
    assert "menu:ai_write" in cbs


def test_regular_user_no_admin_button():
    cbs = _callbacks(main_menu_kb())
    assert "admin:home" not in cbs
    assert "menu:voices" in cbs and "menu:settings" in cbs


def test_six_voices_present():
    assert len(VOICES) == 6
    cbs = _callbacks(voice_kb("sincere"))
    for key in VOICES:
        assert f"voice:set:{key}" in cbs
    assert "voice:preview" in cbs
