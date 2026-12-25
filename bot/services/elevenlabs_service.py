"""ElevenLabs TTS — faqat rasmiy API (api.elevenlabs.io). Kalit .env dan.

Xatolar ElevenLabsError sifatida beriladi; Telegramga texnik tafsilotlar sizmaydi,
logga faqat holat kodi yoziladi (kalit hech qachon loglanmaydi).
"""
import asyncio
import logging
import shutil
import subprocess
import tempfile
from dataclasses import dataclass

import httpx

from config.config import settings

log = logging.getLogger(__name__)
BASE = "https://api.elevenlabs.io/v1"

# Ovoz katalogi: key -> (emoji+nom, tavsif, namuna matni)
VOICES: dict[str, dict] = {
    "male": {"label": "👨 Erkak ovozi", "desc": "Ishonchli erkak ovozi",
             "sample": "Assalomu alaykum! Bugun sizni chin dildan tabriklayman. Tug'ilgan kuningiz muborak bo'lsin!"},
    "female": {"label": "👩 Ayol ovozi", "desc": "Yumshoq ayol ovozi",
               "sample": "Assalomu alaykum! Bugun sizni chin dildan tabriklayman. Tug'ilgan kuningiz muborak bo'lsin!"},
    "sincere": {"label": "🎙 Samimiy ovoz", "desc": "Samimiy va iliq ovoz",
                "sample": "Assalomu alaykum! Bugun sizni chin dildan tabriklayman. Tug'ilgan kuningiz muborak bo'lsin!"},
    "emotional": {"label": "🥹 Ta'sirli ovoz", "desc": "His-tuyg'uga boy ovoz",
                  "sample": "Azizim, bugun yuragim siz uchun quvonch bilan to'ldi. Tug'ilgan kuningiz muborak bo'lsin!"},
    "cheerful": {"label": "🎭 Quvnoq ovoz", "desc": "Quvnoq va jonli ovoz",
                 "sample": "Assalomu alaykum! Katta bayram, katta quvonch! Tug'ilgan kuningiz muborak bo'lsin!"},
    "serious": {"label": "👑 Jiddiy ovoz", "desc": "Jiddiy va rasmiy ovoz",
                "sample": "Hurmatli do'stim, sizni tug'ilgan kuningiz bilan rasmiy tabriklayman. Muvaffaqiyat tilayman!"},
}


def voice_id_for(key: str) -> str:
    mapping = {
        "male": settings.elevenlabs_voice_male,
        "female": settings.elevenlabs_voice_female,
        "sincere": settings.elevenlabs_voice_sincere,
        "emotional": settings.elevenlabs_voice_emotional,
        "cheerful": settings.elevenlabs_voice_cheerful,
        "serious": settings.elevenlabs_voice_serious,
    }
    return mapping.get(key) or settings.elevenlabs_voice_sincere


class ElevenLabsError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


@dataclass
class AccountStatus:
    ok: bool
    character_limit: int = 0
    character_used: int = 0
    voices_count: int = 0
    detail: str = ""


class ElevenLabsService:
    def __init__(self, api_key: str | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self.api_key = api_key if api_key is not None else settings.elevenlabs_api_key
        self._transport = transport

    def _headers(self) -> dict:
        return {"xi-api-key": self.api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"}

    def _require_key(self) -> None:
        if not self.api_key:
            raise ElevenLabsError("ElevenLabs API kaliti sozlanmagan (ELEVENLABS_API_KEY).", status=0)

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=90.0, transport=self._transport)

    async def synthesize(self, text: str, voice_key: str = "sincere", speed: float = 1.0) -> bytes:
        self._require_key()
        voice_id = voice_id_for(voice_key)
        payload = {
            "text": text,
            "model_id": settings.elevenlabs_model_id,
            "voice_settings": {"stability": 0.5, "similarity_boost": 0.75,
                               "speed": max(0.7, min(1.2, float(speed)))},
        }
        last_exc: Exception | None = None
        for attempt in range(2):  # 429/5xx da bitta qayta urinish
            try:
                async with self._client() as client:
                    resp = await client.post(f"{BASE}/text-to-speech/{voice_id}",
                                             json=payload, headers=self._headers())
                if resp.status_code == 200 and resp.content:
                    return resp.content
                log.warning("ElevenLabs TTS status=%s", resp.status_code)
                if resp.status_code in (429, 500, 502, 503) and attempt == 0:
                    await asyncio.sleep(2)
                    continue
                hints = {401: "ElevenLabs kaliti noto'g'ri.", 403: "ElevenLabs ruxsat yo'q.",
                         422: "Ovoz/matn parametri xato.", 429: "ElevenLabs limiti tugagan."}
                raise ElevenLabsError(hints.get(resp.status_code, "Ovoz yaratishda xatolik."), resp.status_code)
            except ElevenLabsError:
                raise
            except Exception as exc:
                last_exc = exc
                if attempt == 0:
                    await asyncio.sleep(1.5)
                    continue
                break
        raise ElevenLabsError("ElevenLabsga ulanib bo'lmadi.") from last_exc

    async def account_status(self) -> AccountStatus:
        self._require_key()
        try:
            async with self._client() as client:
                sub = await client.get(f"{BASE}/user/subscription", headers=self._headers())
                if sub.status_code != 200:
                    return AccountStatus(False, detail=f"status {sub.status_code}")
                data = sub.json()
                voices = await client.get(f"{BASE}/voices", headers=self._headers())
                count = len(voices.json().get("voices", [])) if voices.status_code == 200 else 0
                return AccountStatus(True, int(data.get("character_limit") or 0),
                                     int(data.get("character_count") or 0), count)
        except Exception as exc:
            return AccountStatus(False, detail=type(exc).__name__)

    async def to_telegram_voice(self, mp3: bytes) -> tuple[bytes, str]:
        """ffmpeg bo'lsa OGG/Opus (Telegram voice) ga aylantiradi, bo'lmasa MP3 qaytaradi."""
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            return mp3, "tabrik.mp3"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                src, dst = f"{tmp}/in.mp3", f"{tmp}/out.ogg"
                with open(src, "wb") as f:
                    f.write(mp3)
                await asyncio.to_thread(subprocess.run,
                                        [ffmpeg, "-y", "-i", src, "-c:a", "libopus", "-b:a", "64k", dst],
                                        capture_output=True, timeout=60)
                with open(dst, "rb") as f:
                    data = f.read()
                if data:
                    return data, "tabrik.ogg"
        except Exception as exc:
            log.warning("ffmpeg konvertatsiya xatosi: %s", type(exc).__name__)
        return mp3, "tabrik.mp3"
