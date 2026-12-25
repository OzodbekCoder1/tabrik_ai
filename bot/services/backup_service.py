"""Zaxira: barcha jadvallarni JSON eksport + SQLite fayl nusxasi (agar SQLite bo'lsa).

Tiklash: JSON eksporti orqali (PostgreSQL'da ham ishlaydi) — OWNER tasdig'i bilan,
bitta tranzaksiyada. Fayl nusxasi faqat lokal SQLite uchun qo'shimcha nusxa.
"""
import json
import os
import shutil
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.models import (
    AdminAction, AdminUser, Base, BotSetting, Broadcast, User, VoiceGeneration,
)
from config.config import settings

BACKUP_DIR = os.path.join("backups")
TABLES = [User, AdminUser, VoiceGeneration, BotSetting, Broadcast, AdminAction]


def _row_to_dict(row) -> dict:
    out = {}
    for col in row.__table__.columns:
        val = getattr(row, col.name)
        out[col.name] = val.isoformat() if isinstance(val, datetime) else val
    return out


async def create_backup(session: AsyncSession) -> str:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = os.path.join(BACKUP_DIR, f"backup_{stamp}.json")
    data = {"created_at": datetime.now(timezone.utc).isoformat(), "tables": {}}
    for model in TABLES:
        rows = (await session.execute(select(model))).scalars().all()
        data["tables"][model.__tablename__] = [_row_to_dict(r) for r in rows]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, default=str)
    # SQLite bo'lsa fayl nusxasi ham
    if settings.database_url.startswith("sqlite"):
        src = settings.database_url.split(":///", 1)[-1].split("?", 1)[0]
        if src and os.path.exists(src):
            shutil.copy2(src, os.path.join(BACKUP_DIR, f"bot_{stamp}.db"))
    return path


def list_backups() -> list[str]:
    if not os.path.isdir(BACKUP_DIR):
        return []
    return sorted((f for f in os.listdir(BACKUP_DIR) if f.endswith(".json")), reverse=True)


async def restore_backup(session: AsyncSession, filename: str) -> int:
    """JSON zaxirani tiklaydi. Xavfsizlik: faqat backups/ ichidagi .json fayl."""
    safe = os.path.basename(filename)
    if not safe.endswith(".json"):
        raise ValueError("Faqat .json zaxira tiklanishi mumkin")
    path = os.path.join(BACKUP_DIR, safe)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    counts = 0
    for model in TABLES:
        rows_data = data.get("tables", {}).get(model.__tablename__, [])
        await session.execute(model.__table__.delete())
        for item in rows_data:
            row = model(**{k: v for k, v in item.items() if k in model.__table__.columns})
            # date/datetime stringlarini python turiga qaytarish
            for col in model.__table__.columns:
                val = getattr(row, col.name)
                if isinstance(val, str) and "T" in val and "datetime" in str(col.type.python_type):
                    setattr(row, col.name, datetime.fromisoformat(val))
                elif isinstance(val, str) and str(col.type.python_type).endswith("date") and len(val) == 10:
                    from datetime import date as _date
                    setattr(row, col.name, _date.fromisoformat(val))
            session.add(row)
            counts += 1
    await session.flush()
    return counts
