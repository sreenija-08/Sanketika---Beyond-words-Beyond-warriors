"""Email verification: a real SMTP conversation (local trap server), single-use links, expiry, resend, errors.
An address must become verified only by opening the emailed link - never by sending it."""
import email
import re
import time
from datetime import datetime, timedelta
from email import policy

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.session import SessionLocal
from app.main import app
from app.models.email_verification import EmailVerificationToken
from app.models.user import User
from app.services import email_verification_service as ev
from tests.test_auth_recovery import LocalSMTPTrap


class MultiSMTPTrap(LocalSMTPTrap):
    """The shared trap stops after one QUIT; this one keeps accepting connections (one message per connection)."""

    def _serve(self):
        import socket
        while not self._stop:
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.sendall(b"220 127.0.0.1 ESMTP SanketikaTest\r\n")
                buf, in_data, lines, done = b"", False, [], False
                while not done:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                    while b"\r\n" in buf and not done:
                        line, buf = buf.split(b"\r\n", 1)
                        if in_data:
                            if line == b".":
                                in_data = False
                                self.messages.append(b"\r\n".join(lines))
                                lines = []
                                conn.sendall(b"250 2.0.0 OK queued\r\n")
                            else:
                                lines.append(line[1:] if line.startswith(b"..") else line)
                            continue
                        up = line.upper()
                        if up.startswith((b"EHLO", b"HELO")):
                            conn.sendall(b"250-127.0.0.1\r\n250 OK\r\n")
                        elif up == b"DATA":
                            in_data, lines = True, []
                            conn.sendall(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                        elif up == b"QUIT":
                            conn.sendall(b"221 Bye\r\n")
                            done = True
                        else:
                            conn.sendall(b"250 OK\r\n")

client = TestClient(app)
PW = "VerifyPass#2026"
SMTP_FIELDS = ("SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM_EMAIL", "SMTP_USE_TLS", "SMTP_USE_SSL")


@pytest.fixture()
def trap():
    saved = {f: getattr(settings, f) for f in SMTP_FIELDS}
    t = MultiSMTPTrap()
    settings.SMTP_HOST, settings.SMTP_PORT = "127.0.0.1", t.port
    settings.SMTP_USERNAME, settings.SMTP_PASSWORD = None, None
    settings.SMTP_FROM_EMAIL = "no-reply@sanketika.ai"
    settings.SMTP_USE_TLS, settings.SMTP_USE_SSL = False, False
    ev._verify_attempts.clear()
    yield t
    t.close()
    for f, v in saved.items():
        setattr(settings, f, v)


def _user(tag):
    addr = f"verify_{tag}_{int(time.time() * 1000)}@sanketika.ai"
    assert client.post("/api/auth/register", json={"name": f"Verify {tag.title()}", "email": addr, "password": PW,
                                                   "password_confirmation": PW}).status_code == 201
    r = client.post("/api/auth/login", json={"email": addr, "password": PW})
    return addr, {"Authorization": f"Bearer {r.json()['access_token']}"}


def _link_in(raw: bytes):
    msg = email.message_from_bytes(raw, policy=policy.default)
    body = msg.get_body(preferencelist=("plain",)).get_content()
    return msg, re.search(r"(https?://\S+/verify-email\?token=[\w\-]+)", body).group(1)


def _token(link):
    return link.split("token=", 1)[1]


def _age_links(addr, seconds):
    db = SessionLocal()
    try:
        uid = db.query(User).filter(User.email == addr).one().id
        for rec in db.query(EmailVerificationToken).filter(EmailVerificationToken.user_id == uid):
            rec.created_at -= timedelta(seconds=seconds)
        db.commit()
    finally:
        db.close()


def _verified(h):
    return client.get("/api/v1/profile", headers=h).json()["email_verified"]


def test_routes_need_login_except_confirm():
    assert client.get("/api/v1/email-verification/status").status_code in (401, 403)
    assert client.post("/api/v1/email-verification/send").status_code in (401, 403)
    assert client.post("/api/v1/email-verification/confirm", json={}).status_code == 422


def test_send_then_open_link_marks_verified_and_only_then(trap):
    addr, h = _user("flow")
    s = client.get("/api/v1/email-verification/status", headers=h).json()
    assert s["email_verified"] is False and s["verification_sent_at"] is None and s["email"] == addr

    r = client.post("/api/v1/email-verification/send", headers=h, json={})
    assert r.status_code == 200, r.text
    assert r.json()["sent_to"] == addr and r.json()["email_verified"] is False and r.json()["verification_pending"] is True
    assert len(trap.messages) == 1
    msg, link = _link_in(trap.messages[0])
    assert msg["To"] == addr and "Verify" in msg["Subject"]

    # sending did not verify anything
    assert _verified(h) is False and client.get("/api/auth/me", headers=h).json()["email_verified_at"] is None
    # only the hash is stored
    db = SessionLocal()
    try:
        assert db.query(EmailVerificationToken).filter(EmailVerificationToken.token_hash == _token(link)).count() == 0
    finally:
        db.close()

    c = client.post("/api/v1/email-verification/confirm", json={"token": _token(link)})   # no login needed
    assert c.status_code == 200 and c.json()["status"] == "verified" and c.json()["email"] == addr
    p = client.get("/api/v1/profile", headers=h).json()
    assert p["email_verified"] is True and p["email_verified_at"]
    assert client.get("/api/auth/me", headers=h).json()["email_verified_at"]

    again = client.post("/api/v1/email-verification/confirm", json={"token": _token(link)})
    assert again.status_code == 200 and again.json()["status"] == "already_verified"
    sent = client.post("/api/v1/email-verification/send", headers=h)
    assert sent.status_code == 409 and sent.json()["code"] == "already_verified" and len(trap.messages) == 1


def test_resend_cooldown_replaces_old_link_and_hourly_limit(trap):
    addr, h = _user("resend")
    assert client.post("/api/v1/email-verification/send", headers=h).status_code == 200
    cool = client.post("/api/v1/email-verification/send", headers=h)
    assert cool.status_code == 429 and cool.json()["code"] == "cooldown" and 0 < cool.json()["retry_after"] <= 60
    assert cool.headers.get("Retry-After") and len(trap.messages) == 1

    _age_links(addr, 61)
    assert client.post("/api/v1/email-verification/send", headers=h).status_code == 200
    _, first = _link_in(trap.messages[0])
    _, second = _link_in(trap.messages[1])
    assert first != second
    old = client.post("/api/v1/email-verification/confirm", json={"token": _token(first)})
    assert old.status_code == 410 and old.json()["code"] == "replaced" and _verified(h) is False

    for _ in range(3):                       # 5 emails per hour at most
        _age_links(addr, 61)
        assert client.post("/api/v1/email-verification/send", headers=h).status_code == 200
    _age_links(addr, 61)
    limit = client.post("/api/v1/email-verification/send", headers=h)
    assert limit.status_code == 429 and limit.json()["code"] == "hourly_limit" and len(trap.messages) == 5

    _, newest = _link_in(trap.messages[-1])
    assert client.post("/api/v1/email-verification/confirm", json={"token": _token(newest)}).json()["status"] == "verified"


def test_expired_and_invalid_links_do_not_verify(trap):
    addr, h = _user("expired")
    client.post("/api/v1/email-verification/send", headers=h)
    _, link = _link_in(trap.messages[0])
    db = SessionLocal()
    try:
        uid = db.query(User).filter(User.email == addr).one().id
        rec = db.query(EmailVerificationToken).filter(EmailVerificationToken.user_id == uid).one()
        rec.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.commit()
    finally:
        db.close()
    r = client.post("/api/v1/email-verification/confirm", json={"token": _token(link)})
    assert r.status_code == 410 and r.json()["code"] == "expired" and _verified(h) is False
    st = client.get("/api/v1/email-verification/status", headers=h).json()
    assert st["verification_pending"] is False and st["verification_sent_at"]

    for bad in ("short", "x" * 43, _token(link)[:-1] + ("A" if _token(link)[-1] != "A" else "B"), "a" * 300):
        b = client.post("/api/v1/email-verification/confirm", json={"token": bad})
        assert b.status_code in (400, 422), bad
    assert _verified(h) is False
    assert client.post("/api/v1/email-verification/confirm", json={"token": _token(link), "user_id": 1}).status_code == 422


def test_send_failures_are_reported_and_leave_no_usable_link(trap):
    addr, h = _user("fail")
    settings.SMTP_HOST, settings.SMTP_FROM_EMAIL = None, None          # not configured
    r = client.post("/api/v1/email-verification/send", headers=h)
    assert r.status_code == 503 and "not configured" in r.json()["detail"]

    settings.SMTP_HOST, settings.SMTP_FROM_EMAIL = "127.0.0.1", "no-reply@sanketika.ai"
    settings.SMTP_PORT = 1                                             # nothing listens there
    r = client.post("/api/v1/email-verification/send", headers=h)
    assert r.status_code == 503 and r.json()["code"] == "send_failed"
    st = client.get("/api/v1/email-verification/status", headers=h).json()
    assert st["email_verified"] is False and st["verification_sent_at"] is None and st["resend_available_in"] == 0

    settings.SMTP_PORT = trap.port                                     # works again at once: no cooldown after a failure
    assert client.post("/api/v1/email-verification/send", headers=h).status_code == 200 and _verified(h) is False


def test_link_address_follows_frontend_url_and_cannot_be_steered(trap):
    saved = (settings.FRONTEND_URL, settings.FRONTEND_BASE_URL)
    try:
        # FRONTEND_URL set (LAN address for phone testing): used even when the request came from localhost
        settings.FRONTEND_URL = "http://10.20.30.40:3001/"
        _, h = _user("lan")
        r = client.post("/api/v1/email-verification/send", headers={**h, "Origin": "http://localhost:3001"}).json()
        assert _link_in(trap.messages[-1])[1].startswith("http://10.20.30.40:3001/verify-email?token=")
        assert r["link_opens_at"] == "http://10.20.30.40:3001" and r["link_local_only"] is False

        settings.FRONTEND_URL = "https://sanketika.example.org/app"       # production HTTPS domain
        _, h = _user("https")
        client.post("/api/v1/email-verification/send", headers={**h, "Origin": "https://evil.example"})
        assert _link_in(trap.messages[-1])[1].startswith("https://sanketika.example.org/verify-email?token=")

        # FRONTEND_URL not set: this computer's own localhost origin is used; a foreign origin never is
        settings.FRONTEND_URL, settings.FRONTEND_BASE_URL = None, "http://localhost:3000"
        _, h = _user("local")
        r = client.post("/api/v1/email-verification/send", headers={**h, "Origin": "http://localhost:3001"}).json()
        assert _link_in(trap.messages[-1])[1].startswith("http://localhost:3001/verify-email?token=")
        assert r["link_local_only"] is True
        _, h = _user("foreign")
        client.post("/api/v1/email-verification/send", headers={**h, "Origin": "https://evil.example"})
        assert _link_in(trap.messages[-1])[1].startswith("http://localhost:3000/verify-email?token=")

        settings.FRONTEND_URL = "javascript:alert(1)"                     # invalid value is ignored
        _, h = _user("badcfg")
        client.post("/api/v1/email-verification/send", headers={**h, "Origin": "http://127.0.0.1:3001"})
        assert _link_in(trap.messages[-1])[1].startswith("http://127.0.0.1:3001/verify-email?token=")
    finally:
        settings.FRONTEND_URL, settings.FRONTEND_BASE_URL = saved


def test_a_link_verifies_only_its_own_account(trap):
    a, ha = _user("owner")
    b, hb = _user("other")
    client.post("/api/v1/email-verification/send", headers=ha)
    _, link = _link_in(trap.messages[0])
    r = client.post("/api/v1/email-verification/confirm", json={"token": _token(link)}, headers=hb)   # opened while signed in as B
    assert r.status_code == 200 and r.json()["email"] == a
    assert _verified(ha) is True and _verified(hb) is False
