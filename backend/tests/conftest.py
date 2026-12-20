"""Test isolation: the suite NEVER touches the configured (Supabase/PostgreSQL) database.

The app builds its SQLAlchemy engine from settings.DATABASE_URL at import time, and environment variables win over backend/.env, so setting
DATABASE_URL here, before any test module imports `app`, points every test at a throw-away local SQLite file. Tests create and delete their own
users there; nothing is written to the real database. GEMINI_API_KEY is blanked so no test can spend the owner's Gemini quota.
"""
import os
import sys
import tempfile

_TEST_DB = os.path.join(tempfile.gettempdir(), "sanketika_pytest.db")
if os.path.exists(_TEST_DB):
    os.remove(_TEST_DB)
os.environ["DATABASE_URL"] = "sqlite:///" + _TEST_DB.replace("\\", "/")
# Never call the paid/external Gemini API from tests: an empty key makes the assistant use its grounded local curriculum engine.
os.environ["GEMINI_API_KEY"] = ""
os.environ["TRANSLATOR_WARMUP"] = "0"   # no background model loading during tests
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _isolated_database():
    from app.database.base import Base
    from app.database.session import engine
    import app.models  # noqa: F401  (registers every table)
    assert engine.url.get_backend_name() == "sqlite", "tests must run on the isolated SQLite database, never the configured one"
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def _isolated_live_capture_and_teach_dirs(tmp_path, monkeypatch):
    """Tests never write live captures or Teach-mode samples/models into the real backend/data or models folders."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "SEQUENCE_LIVE_CAPTURE_DIR", str(tmp_path / "live_captures"))
    monkeypatch.setattr(settings, "TEACH_DATA_DIR", str(tmp_path / "teach"))
    monkeypatch.setattr(settings, "WORD_MODEL_PERSONAL_PATH", str(tmp_path / "isl_word_personal.pt"))
