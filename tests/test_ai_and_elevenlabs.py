import httpx
import pytest

from bot.services import ai_service
from bot.services.elevenlabs_service import ElevenLabsError, ElevenLabsService, voice_id_for
from config.config import settings


async def test_ai_fallback_no_key(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "")
    ok = await ai_service.check_and_edit(
        "assalomu alaykum, tug'ilgan kuningiz muborak bo'lsin. sizga sog'liq tilayman")
    assert ok.approved and ok.edited_text.startswith("Assalomu")

    bad = await ai_service.check_and_edit("Bugun kinoga boramiz, keyin parkda sayr qilamiz, ajoyib kun!")
    assert not bad.approved and bad.category == "off_topic"

    prof = await ai_service.check_and_edit("Tabriklayman axmoq tug'ilgan kuning bilan do'stim jonim mening")
    assert not prof.approved


async def test_ai_generate_fallback(monkeypatch):
    monkeypatch.setattr(settings, "openai_api_key", "")
    res = await ai_service.generate_tabrik("Dilnoza", "do'st", "samimiy")
    assert res.approved and "Dilnoza" in res.edited_text


def test_voice_ids_configured():
    for key in ("male", "female", "sincere", "emotional", "cheerful", "serious"):
        assert voice_id_for(key)
    assert voice_id_for("unknown-key")  # fallback sincere


async def test_elevenlabs_missing_key():
    svc = ElevenLabsService(api_key="")
    with pytest.raises(ElevenLabsError):
        await svc.synthesize("salom tabriklayman sizni bugun", "male")


async def test_elevenlabs_mock_success():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get("xi-api-key") == "test-key"
        assert "/text-to-speech/" in str(request.url)
        return httpx.Response(200, content=b"FAKE-MP3-BYTES")

    svc = ElevenLabsService(api_key="test-key", transport=httpx.MockTransport(handler))
    data = await svc.synthesize("Tug'ilgan kuningiz muborak bo'lsin!", "female", 1.0)
    assert data == b"FAKE-MP3-BYTES"


async def test_elevenlabs_mock_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"detail": {"message": "bad key"}})

    svc = ElevenLabsService(api_key="bad", transport=httpx.MockTransport(handler))
    with pytest.raises(ElevenLabsError) as excinfo:
        await svc.synthesize("Tug'ilgan kuningiz muborak bo'lsin!", "male")
    assert excinfo.value.status == 401


async def test_elevenlabs_account_status_mock():
    def handler(request: httpx.Request) -> httpx.Response:
        if "/user/subscription" in str(request.url):
            return httpx.Response(200, json={"character_limit": 10000, "character_count": 123})
        return httpx.Response(200, json={"voices": [{"voice_id": "1"}, {"voice_id": "2"}]})

    svc = ElevenLabsService(api_key="test-key", transport=httpx.MockTransport(handler))
    st = await svc.account_status()
    assert st.ok and st.character_limit == 10000 and st.character_used == 123 and st.voices_count == 2
