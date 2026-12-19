"""
Integration tests for Sanketika Authentication, Forgot Password (real SMTP),
Token Expiry, Single-Use Enforcement, Session Invalidation, and Rate Limiting.
"""
import email
from email import policy
import importlib
import os
import re
import socket
import sys
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.core.security import hash_reset_token
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.password_reset import PasswordResetToken
from app.models.user import User

auth_service_mod = importlib.import_module("app.services.auth_service")


class LocalSMTPTrap:
    """Minimal real RFC-5321 TCP SMTP server to verify genuine smtplib delivery."""

    def __init__(self):
        self.messages = []
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(5)
        self._sock.settimeout(0.5)
        self.port = self._sock.getsockname()[1]
        self._stop = False
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self):
        while not self._stop:
            try:
                conn, _ = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            with conn:
                conn.sendall(b"220 127.0.0.1 ESMTP SanketikaTest\r\n")
                buf = b""
                in_data = False
                data_lines = []
                while True:
                    chunk = conn.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
                    while b"\r\n" in buf:
                        line, buf = buf.split(b"\r\n", 1)
                        if in_data:
                            if line == b".":
                                in_data = False
                                raw_msg = b"\r\n".join(data_lines)
                                self.messages.append(raw_msg)
                                data_lines = []
                                conn.sendall(b"250 2.0.0 OK queued\r\n")
                            else:
                                data_lines.append(line[1:] if line.startswith(b"..") else line)
                            continue
                        upper = line.upper()
                        if upper.startswith((b"EHLO", b"HELO")):
                            conn.sendall(b"250-127.0.0.1\r\n250 OK\r\n")
                        elif upper.startswith((b"MAIL FROM:", b"RCPT TO:")):
                            conn.sendall(b"250 OK\r\n")
                        elif upper == b"DATA":
                            in_data = True
                            data_lines = []
                            conn.sendall(b"354 End data with <CR><LF>.<CR><LF>\r\n")
                        elif upper == b"QUIT":
                            conn.sendall(b"221 Bye\r\n")
                            return
                        else:
                            conn.sendall(b"250 OK\r\n")

    def close(self):
        self._stop = True
        try:
            self._sock.close()
        except OSError:
            pass
        self._thread.join(timeout=2)


client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_rate_limiter_buckets():
    auth_service_mod._RATE_BUCKETS.clear()
    yield
    auth_service_mod._RATE_BUCKETS.clear()


def test_full_auth_and_password_recovery_lifecycle():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    unique_email = f"recovery_test_{int(time.time() * 1000)}@sanketika.ai"
    old_pw = "InitialPass#2026"
    new_pw = "UpdatedPass#2026"

    orig_smtp = (
        settings.SMTP_HOST,
        settings.SMTP_PORT,
        settings.SMTP_USERNAME,
        settings.SMTP_PASSWORD,
        settings.SMTP_FROM_EMAIL,
        settings.SMTP_USE_TLS,
        settings.SMTP_USE_SSL,
    )
    smtp_trap = None

    try:
        # 1. Registration + Duplicate check
        r_reg = client.post(
            "/api/auth/register",
            json={
                "name": "Recovery Audit User",
                "email": unique_email,
                "password": old_pw,
                "password_confirmation": old_pw,
            },
        )
        assert r_reg.status_code == 201
        r_dup = client.post(
            "/api/auth/register",
            json={
                "name": "Duplicate User",
                "email": unique_email,
                "password": old_pw,
                "password_confirmation": old_pw,
            },
        )
        assert r_dup.status_code == 422

        # 2. Invalid & Valid Login
        r_bad_login = client.post(
            "/api/auth/login",
            json={"email": unique_email, "password": "WrongPassword123"},
        )
        assert r_bad_login.status_code == 401

        r_login = client.post(
            "/api/auth/login",
            json={"email": unique_email, "password": old_pw},
        )
        assert r_login.status_code == 200
        old_token = r_login.json()["access_token"]
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 200

        # 3. Unconfigured SMTP must NOT fake email delivery
        settings.SMTP_HOST = None
        settings.SMTP_FROM_EMAIL = None
        r_unconfigured = client.post("/api/auth/forgot-password", json={"email": unique_email})
        assert r_unconfigured.status_code == 503

        # 4. Real SMTP delivery with enumeration protection
        smtp_trap = LocalSMTPTrap()
        settings.SMTP_HOST = "127.0.0.1"
        settings.SMTP_PORT = smtp_trap.port
        settings.SMTP_USERNAME = None
        settings.SMTP_PASSWORD = None
        settings.SMTP_FROM_EMAIL = "noreply@sanketika.ai"
        settings.SMTP_USE_TLS = False
        settings.SMTP_USE_SSL = False

        r_unknown = client.post(
            "/api/auth/forgot-password",
            json={"email": "nonexistent_account_xyz@sanketika.ai"},
        )
        r_forgot = client.post("/api/auth/forgot-password", json={"email": unique_email})
        assert r_unknown.status_code == 200
        assert r_forgot.status_code == 200
        assert r_unknown.json()["message"] == r_forgot.json()["message"]
        assert len(smtp_trap.messages) == 1

        parsed_email = email.message_from_bytes(smtp_trap.messages[0], policy=policy.default)
        assert parsed_email["To"] == unique_email
        plain_part = parsed_email.get_body(preferencelist=("plain",)).get_content()
        match = re.search(r"https?://[^\s]+/reset-password\?token=([^\s]+)", plain_part)
        assert match is not None
        raw_token = parse_qs(urlparse(match.group(0)).query)["token"][0]

        # Ensure DB stored only SHA-256 hash, never plaintext token
        expected_hash = hash_reset_token(raw_token)
        token_row = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == expected_hash).first()
        assert token_row is not None
        assert token_row.used_at is None

        # 5. Token verification + mismatch guard
        r_verify = client.get(f"/api/auth/verify-reset-token?token={raw_token}")
        assert r_verify.status_code == 200
        assert r_verify.json()["valid"] is True

        r_mismatch = client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": new_pw,
                "new_password_confirmation": "Different123",
            },
        )
        assert r_mismatch.status_code == 422

        # 6. Successful password reset invalidates token + old JWT + old password
        r_reset = client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": new_pw,
                "new_password_confirmation": new_pw,
            },
        )
        assert r_reset.status_code == 200

        # Old JWT session invalidated via token_version increment
        r_old_session = client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"})
        assert r_old_session.status_code == 401

        # Single-use token cannot be reused
        r_verify_used = client.get(f"/api/auth/verify-reset-token?token={raw_token}")
        assert r_verify_used.json()["valid"] is False
        r_reuse = client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": new_pw,
                "new_password_confirmation": new_pw,
            },
        )
        assert r_reuse.status_code == 422

        # Old password rejected, new password succeeds
        assert client.post("/api/auth/login", json={"email": unique_email, "password": old_pw}).status_code == 401
        r_new_login = client.post("/api/auth/login", json={"email": unique_email, "password": new_pw})
        assert r_new_login.status_code == 200
        assert client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {r_new_login.json()['access_token']}"},
        ).status_code == 200

        # 7. Token expiry rejection check
        db.expire_all()
        user_obj = db.query(User).filter(User.email == unique_email).first()
        expired_raw = "expired_token_check_" + str(int(time.time()))
        exp_row = PasswordResetToken(
            user_id=user_obj.id,
            token_hash=hash_reset_token(expired_raw),
            expires_at=datetime.utcnow() - timedelta(minutes=5),
        )
        db.add(exp_row)
        db.commit()

        assert client.get(f"/api/auth/verify-reset-token?token={expired_raw}").json()["valid"] is False
        assert client.post(
            "/api/auth/reset-password",
            json={
                "token": expired_raw,
                "new_password": "AnotherPass#2026",
                "new_password_confirmation": "AnotherPass#2026",
            },
        ).status_code == 422

        # 8. Rate limiting enforcement (max 5/min on forgot-password)
        auth_service_mod._RATE_BUCKETS.clear()
        for _ in range(5):
            assert client.post("/api/auth/forgot-password", json={"email": "nobody@sanketika.ai"}).status_code == 200
        assert client.post("/api/auth/forgot-password", json={"email": "nobody@sanketika.ai"}).status_code == 429

    finally:
        (
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            settings.SMTP_USERNAME,
            settings.SMTP_PASSWORD,
            settings.SMTP_FROM_EMAIL,
            settings.SMTP_USE_TLS,
            settings.SMTP_USE_SSL,
        ) = orig_smtp
        if smtp_trap:
            smtp_trap.close()
        user_to_clean = db.query(User).filter(User.email == unique_email).first()
        if user_to_clean:
            db.delete(user_to_clean)
            db.commit()
        db.close()
