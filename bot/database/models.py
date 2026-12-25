"""SQLAlchemy modellar. PostgreSQL (prod) va SQLite (lokal/test) — ikkalasida ham ishlaydi."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="uz", nullable=False)
    voice_key: Mapped[str] = mapped_column(String(32), default="sincere", nullable=False)
    style: Mapped[str] = mapped_column(String(32), default="samimiy", nullable=False)
    voice_speed: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    block_reason: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    # Individual kunlik ovoz limiti. NULL = global standart limit.
    daily_limit_override: Mapped[int | None] = mapped_column(Integer, nullable=True)

    daily_voice_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_ai_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    usage_date: Mapped[object] = mapped_column(Date, nullable=True)

    last_text_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    last_text_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AdminUser(Base):
    """Yordamchi admin. OWNER huquqiga ega emas; ruxsatlar permissions JSON ichida."""
    __tablename__ = "admin_users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True, index=True, nullable=False)
    permissions: Mapped[str] = mapped_column(Text, default="[]", nullable=False)  # JSON list
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    granted_by: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VoiceGeneration(Base):
    __tablename__ = "voice_generations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_tg: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    original_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    edited_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    voice_key: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), index=True, default="success", nullable=False)  # success|failed|rejected
    reason: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)


class BotSetting(Base):
    __tablename__ = "bot_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_by: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Broadcast(Base):
    __tablename__ = "broadcasts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    photo_file_id: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)  # pending|sending|done
    total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_by: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AdminAction(Base):
    __tablename__ = "admin_actions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    admin_tg: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)
