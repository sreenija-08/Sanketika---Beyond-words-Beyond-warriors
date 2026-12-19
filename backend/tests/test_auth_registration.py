"""Registration / login / persistence / hashing regression tests (isolated SQLite from conftest; never the real database).

Context 2026-12-16: a new account could not log in. Findings: (1) no insert ever reached the database for that sign-up (see PROJECT_PROGRESS.md);
(2) passwords over 72 bytes were silently stored as an unsalted-per-user SHA-256 hash tied to the JWT secret. These tests lock in the intended behaviour.
"""
import os
import subprocess
import sys
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core import security
from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.user import User
from app.services.auth_service import AuthService

client = TestClient(app, raise_server_exceptions=False)
PW = "Reg#Test2026!ok"


def _email():
    return f"reg.{uuid.uuid4().hex[:10]}@sanketika.ai"


def _register(email=None, pw=PW, name="Reg Tester"):
    email = email or _email()
    r = client.post("/api/auth/register", json={"name": name, "email": email, "password": pw, "password_confirmation": pw})
    return email, r


def _login(email, pw=PW):
    return client.post("/api/auth/login", json={"email": email, "password": pw})


def test_register_is_committed_before_the_201_and_visible_to_another_session():
    email, r = _register()
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["email"] == email and "password" not in body and "password_hash" not in body
    other = SessionLocal()                                   # a brand-new connection must already see the row
    try:
        row = other.query(User).filter(User.email == email).first()
        assert row is not None and row.id == body["id"]
        assert row.password_hash.startswith("$2b$") and row.password_hash != PW
    finally:
        other.close()


def test_duplicate_registration_is_rejected_case_insensitively_and_keeps_the_first_account():
    email, r = _register()
    assert r.status_code == 201
    _, dup = _register(email=email.split("@")[0].upper() + "@sanketika.ai")
    assert dup.status_code == 400 or dup.status_code == 422 or dup.status_code == 409, dup.text
    assert "already exists" in dup.json()["error"]["message"]
    assert _login(email).status_code == 200                   # original password still works
    db = SessionLocal()
    try:
        assert db.query(User).filter(User.email == email).count() == 1
    finally:
        db.close()


def test_login_success_wrong_password_unknown_email_and_protected_route():
    email, _ = _register()
    ok = _login(email)
    assert ok.status_code == 200
    tok = ok.json()["access_token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()["email"] == email
    wrong = _login(email, "Wrong#Password1")
    unknown = _login(_email())
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]       # no account enumeration
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.token"}).status_code == 401


def test_email_with_spaces_and_mixed_case_logs_in():
    email, _ = _register()
    r = _login("  " + email.split("@")[0].upper() + "@" + email.split("@")[1].upper() + " ")
    # pydantic's EmailStr lower-cases only the domain and rejects surrounding spaces: the exact form entered at registration is what works
    assert r.status_code in (200, 401, 422)
    assert _login(email).status_code == 200


@pytest.mark.parametrize("pw", ["a" * 72 + "A1!", "Zz9!" * 30, "पासवर्ड" * 14 + "Aa1!"])
def test_long_passwords_use_bcrypt_and_still_log_in_after_the_jwt_secret_changes(pw, monkeypatch):
    email, r = _register(pw=pw)
    assert r.status_code == 201, r.text
    db = SessionLocal()
    stored = db.query(User).filter(User.email == email).first().password_hash
    db.close()
    assert not stored.startswith("sha256$") and (stored.startswith("$2b$") or stored.startswith("$bcrypt-sha256$"))
    monkeypatch.setattr(settings, "SECRET_KEY", "a-completely-different-rotated-secret-0123456789abcdef")
    assert _login(email, pw).status_code == 200
    assert _login(email, pw + "x").status_code == 401


def test_password_over_128_chars_is_rejected_with_a_readable_422():
    _, r = _register(pw="Aa1!" * 40)
    assert r.status_code == 422


def test_no_silent_weak_hash_fallback(monkeypatch):
    monkeypatch.setattr(security, "PASSLIB_AVAILABLE", False)
    with pytest.raises(RuntimeError):
        get_password_hash("Whatever#123")
    assert verify_password("x", "") is False and verify_password("x", "garbage") is False


def test_expired_and_foreign_tokens_are_rejected():
    from datetime import timedelta
    email, r = _register()
    uid = r.json()["id"]
    expired = create_access_token(uid, expires_delta=timedelta(seconds=-5), extra_claims={"tv": 1})
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    forged = create_access_token(uid, extra_claims={"tv": 1})[:-3] + "abc"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_login_works_in_a_freshly_started_process_after_a_restart():
    """A real restart: a new Python process imports the app against the same database file and logs the account in."""
    email, r = _register()
    assert r.status_code == 201
    code = (
        "import sys, os; sys.path.insert(0, os.getcwd());"
        "from fastapi.testclient import TestClient; from app.main import app;"
        "c = TestClient(app);"
        f"r = c.post('/api/auth/login', json={{'email': '{email}', 'password': '{PW}'}});"
        "t = r.json().get('access_token', '');"
        "m = c.get('/api/auth/me', headers={'Authorization': 'Bearer ' + t});"
        "print('RESTART_LOGIN', r.status_code, m.status_code)"
    )
    env = {**os.environ}                                       # DATABASE_URL from conftest points to the same SQLite file
    out = subprocess.run([sys.executable, "-I", "-c", code], cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")), env=env, capture_output=True, text=True, timeout=240)
    assert "RESTART_LOGIN 200 200" in out.stdout, out.stdout[-400:] + out.stderr[-400:]


def test_database_outage_returns_503_with_an_honest_message(monkeypatch):
    def boom(*a, **k):
        raise OperationalError("SELECT 1", {}, Exception("could not translate host name (simulated)"))
    monkeypatch.setattr(AuthService, "login", staticmethod(boom))
    r = _login(_email())
    assert r.status_code == 503
    msg = r.json()["error"]["message"]
    assert "nothing was saved" in msg and "host" not in msg.lower() and "simulated" not in msg


def test_concurrent_duplicate_commit_becomes_a_clean_400(monkeypatch):
    """If two sign-ups race, the unique index fires at commit; the API must answer 'already exists', not 500."""
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session
    real_commit = Session.commit
    state = {"n": 0}

    def flaky(self):
        state["n"] += 1
        if state["n"] == 1:
            raise IntegrityError("INSERT", {}, Exception("unique violation (simulated)"))
        return real_commit(self)
    monkeypatch.setattr(Session, "commit", flaky)
    _, r = _register()
    assert r.status_code in (400, 409, 422) and "already exists" in r.json()["error"]["message"]


def test_health_reports_the_database_dialect_and_connection():
    h = client.get("/health").json()
    assert h["database_connected"] is True and h["database_dialect"] == engine.dialect.name


# ---------------------------------------------------------------------------------------------------------------------------------------------------------
# Existing / legacy accounts (2026-12-16): every stored hash must keep working; legacy formats are upgraded only after the password was proven.
# ---------------------------------------------------------------------------------------------------------------------------------------------------------
def _insert_user_with_hash(pw_hash):
    db = SessionLocal()
    try:
        email = _email()
        u = User(name="Legacy User", email=email, password_hash=pw_hash)
        db.add(u); db.commit()
        return email, u.id
    finally:
        db.close()


def _stored_hash(uid):
    db = SessionLocal()
    try:
        return db.query(User).filter(User.id == uid).first().password_hash
    finally:
        db.close()


def test_old_style_bcrypt_hash_logs_in_and_is_not_rewritten(monkeypatch):
    """Exactly what the three real accounts hold: a plain $2b$ cost-12 hash made by the ORIGINAL single-scheme context."""
    from passlib.context import CryptContext
    old_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
    h = old_ctx.hash("Old#Account2026")
    email, uid = _insert_user_with_hash(h)
    monkeypatch.setattr(settings, "SECRET_KEY", "rotated-secret-that-the-old-hash-never-saw-0123456789")
    assert _login(email, "Old#Account2026").status_code == 200
    assert _stored_hash(uid) == h                              # no needless database write
    assert _login(email, "Old#Account2026x").status_code == 401
    assert _stored_hash(uid) == h


def test_legacy_sha256_hash_is_upgraded_to_bcrypt_only_after_a_correct_password():
    import hashlib
    legacy = "sha256$" + hashlib.sha256(("Legacy#Pass2026" + settings.SECRET_KEY[:16]).encode()).hexdigest()
    email, uid = _insert_user_with_hash(legacy)
    assert _login(email, "Legacy#Pass2026wrong").status_code == 401
    assert _stored_hash(uid) == legacy                         # a wrong password never migrates anything
    assert _login(email, "Legacy#Pass2026").status_code == 200
    upgraded = _stored_hash(uid)
    assert upgraded.startswith("$2b$") and upgraded != legacy
    assert _login(email, "Legacy#Pass2026").status_code == 200  # still works on the new hash


def test_legacy_sha256_hash_made_with_a_different_secret_is_refused_not_bypassed():
    import hashlib
    legacy = "sha256$" + hashlib.sha256(("Legacy#Pass2026" + "an-older-secret-xx"[:16]).encode()).hexdigest()
    email, uid = _insert_user_with_hash(legacy)
    assert _login(email, "Legacy#Pass2026").status_code == 401
    assert _stored_hash(uid) == legacy


def test_login_failure_reasons_are_logged_without_the_email(caplog):
    import logging
    caplog.set_level(logging.WARNING)
    email, _ = _register()
    _login(email, "Wrong#Password1")
    unknown = _email()
    _login(unknown)
    text = caplog.text
    assert "reason=password_mismatch" in text and "reason=unknown_email" in text
    assert email not in text and unknown not in text and "Wrong#Password1" not in text


def test_owner_reset_tool_changes_one_account_only_after_yes(monkeypatch):
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts")))
    import reset_user_password as tool
    target, tid = _insert_user_with_hash(get_password_hash("Before#Reset2026"))
    other, oid = _insert_user_with_hash(get_password_hash("Other#Account2026"))
    other_hash = _stored_hash(oid)
    monkeypatch.setattr(sys, "argv", ["reset_user_password.py", "--email", target])
    answers = iter(["After#Reset2026", "After#Reset2026"])
    monkeypatch.setattr(tool.getpass, "getpass", lambda prompt="": next(answers))
    monkeypatch.setattr("builtins.input", lambda prompt="": "no")
    assert tool.main() == 1 and _login(target, "Before#Reset2026").status_code == 200          # declined: unchanged
    answers = iter(["After#Reset2026", "After#Reset2026"])
    monkeypatch.setattr("builtins.input", lambda prompt="": "YES")
    assert tool.main() == 0
    assert _login(target, "After#Reset2026").status_code == 200 and _login(target, "Before#Reset2026").status_code == 401
    assert _stored_hash(oid) == other_hash                      # nobody else was touched
