"""Bot konfiguratsiyasi. Barcha maxfiy kalitlar faqat .env / server env dan o'qiladi."""
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str = ""
    # Bot egasi — faqat server konfiguratsiyasidan. Kodda o'zgartirib bo'lmaydi.
    owner_id: int = 8256467158

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    elevenlabs_api_key: str = ""
    elevenlabs_model_id: str = "eleven_multilingual_v2"
    # Standart ElevenLabs ovozlari (https://elevenlabs.io/app/voice-library dagi umumiy ID'lar).
    # O'zingizning ovozlaringiz ID sini .env orqali almashtiring.
    elevenlabs_voice_male: str = "pNInz6obpgDQGcFmaJgB"        # Adam
    elevenlabs_voice_female: str = "EXAVITQu4vr4xnSDxNSR2"     # Bella
    elevenlabs_voice_sincere: str = "21m00Tcm4TlvDq8ikWAM"     # Rachel
    elevenlabs_voice_emotional: str = "MF3mGyEYClSDll38fRt"    # Elli
    elevenlabs_voice_cheerful: str = "ErXwobaYiN019PkySvjV"    # Antoni
    elevenlabs_voice_serious: str = "pqHfZYPtSCh38hLqp9ZZ"     # Bill

    database_url: str = "sqlite+aiosqlite:///./data/bot.db"
    redis_url: str = ""

    use_webhook: bool = False
    webhook_url: str = ""
    webhook_secret: str = ""
    port: int = 10000

    # Standart limitlar (OWNER admin paneldan o'zgartirishi mumkin, bazada saqlanadi)
    default_daily_voice_limit: int = 5
    default_daily_ai_limit: int = 10
    max_text_length: int = 1000

    @field_validator("owner_id")
    @classmethod
    def _owner_positive(cls, v: int) -> int:
        if not v or v <= 0:
            raise ValueError("OWNER_ID musbat son bo'lishi kerak")
        return v

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, v: str) -> str:
        # Render/Heroku klassik postgres:// sxemasini asyncpg sxemasiga o'tkazish
        if v.startswith("postgres://"):
            return "postgresql+asyncpg://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            return "postgresql+asyncpg://" + v[len("postgresql://"):]
        return v

    @property
    def is_polling(self) -> bool:
        return not self.use_webhook


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
