"""Kichik yordamchi funksiyalar."""
import hashlib


def text_hash(text: str) -> str:
    return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()


def plural(n: int) -> str:
    return "ta" if n != 1 else ""


def trunc(text: str, n: int = 60) -> str:
    text = (text or "").replace("\n", " ")
    return text if len(text) <= n else text[:n] + "…"
