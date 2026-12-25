import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def test_render_yaml():
    y = _read("render.yaml")
    assert "8256467158" in y
    assert "fromDatabase" in y and "DATABASE_URL" in y
    assert "BOT_TOKEN" in y and "ELEVENLABS_API_KEY" in y and "OPENAI_API_KEY" in y
    assert "alembic upgrade head" in y and "python main.py" in y


def test_env_example_and_gitignore():
    env = _read(".env.example")
    for key in ("BOT_TOKEN=", "OWNER_ID=8256467158", "OPENAI_API_KEY=", "ELEVENLABS_API_KEY=", "DATABASE_URL="):
        assert key in env
    gi = _read(".gitignore")
    assert ".env" in gi and "*.db" in gi


def test_required_files_exist():
    for name in ("requirements.txt", "render.yaml", "Procfile", "README.md", "main.py", "alembic.ini"):
        assert os.path.exists(os.path.join(ROOT, name)), name
    for name in ("bot/handlers/start.py", "bot/handlers/tabrik.py", "bot/admin/panel.py",
                 "bot/services/ai_service.py", "bot/services/elevenlabs_service.py",
                 "bot/services/safety.py", "bot/database/models.py",
                 "migrations/versions/0001_initial.py"):
        assert os.path.exists(os.path.join(ROOT, name)), name


def test_no_hardcoded_secrets():
    # Kodda haqiqiy bot-token pattern'i (123456789:AA...) bo'lmasligi kerak
    pattern = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b")
    for dirpath, _, files in os.walk(ROOT):
        if ".venv" in dirpath or "__pycache__" in dirpath:
            continue
        for fn in files:
            if fn.endswith(".py"):
                src = _read(os.path.relpath(os.path.join(dirpath, fn), ROOT))
                assert not pattern.search(src), fn


def test_requirements():
    req = _read("requirements.txt").lower()
    for pkg in ("aiogram", "sqlalchemy", "alembic", "openai", "httpx", "asyncpg"):
        assert pkg in req
