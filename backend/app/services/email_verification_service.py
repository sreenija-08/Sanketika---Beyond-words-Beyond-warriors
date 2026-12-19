"""Email verification for SANKETIKA's own accounts.

An address counts as verified only when the single-use link that was emailed to it is opened: sending an email never
marks anything verified. Links expire, a new link replaces the older ones, and only the SHA-256 hash of a token is stored.
"""
import re
import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.core.security import generate_reset_token, hash_reset_token
from app.models.email_verification import EmailVerificationToken
from app.models.user import User
from app.services.email_service import email_service

RESEND_COOLDOWN_SECONDS = 60
MAX_SENDS_PER_HOUR = 5
_LOOPBACK = re.compile(r"^http://(localhost|127\.0\.0\.1|\[::1\])(:\d{2,5})?$")

_lock = threading.Lock()
_verify_attempts: Dict[str, deque] = defaultdict(deque)


class VerificationError(Exception):
    def __init__(self, status: int, code: str, message: str, retry_after: Optional[int] = None):
        super().__init__(message)
        self.status, self.code, self.message, self.retry_after = status, code, message, retry_after


def link_base(request_origin: Optional[str]) -> str:
    """The address the emailed link opens.

    1. FRONTEND_URL from backend/.env, whenever it is set (a LAN address such as http://10.0.0.5:3001 for testing
       on a phone, or https://your-domain in production). It wins even when the request came from localhost,
       because the email is usually opened on another device.
    2. Otherwise, a request from this computer's own app (http://localhost:<port>) gets links to that address.
    3. Otherwise FRONTEND_BASE_URL. A request can never make the server email a link to someone else's site."""
    configured = (settings.FRONTEND_URL or "").strip()
    if configured:
        parsed = urlparse(configured)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
        logger.warning("FRONTEND_URL is not a valid http(s) address; it is ignored for email links.")
    origin = (request_origin or "").strip().rstrip("/")
    if origin and _LOOPBACK.match(origin):
        return origin
    fallback = urlparse((settings.FRONTEND_BASE_URL or "http://localhost:3000").strip())
    return f"{fallback.scheme}://{fallback.netloc}" if fallback.scheme and fallback.netloc else "http://localhost:3000"


def opens_only_on_this_computer(base: str) -> bool:
    return bool(_LOOPBACK.match(base))


def status_of(db: Session, user: User) -> Dict[str, Any]:
    latest = (db.query(EmailVerificationToken)
              .filter(EmailVerificationToken.user_id == user.id)
              .order_by(EmailVerificationToken.created_at.desc(), EmailVerificationToken.id.desc()).first())
    now = datetime.utcnow()
    pending = bool(latest and latest.used_at is None and latest.expires_at > now and latest.email == user.email)
    wait = 0
    if latest:
        wait = max(0, int(RESEND_COOLDOWN_SECONDS - (now - latest.created_at).total_seconds()))
    return {
        "email_verified": user.email_verified_at is not None,
        "email_verified_at": user.email_verified_at,
        "verification_sent_at": latest.created_at if latest else None,
        "verification_pending": pending,
        "verification_expires_at": latest.expires_at if pending else None,
        "resend_available_in": wait if not user.email_verified_at else 0,
    }


def send_verification(db: Session, user: User, request_origin: Optional[str]) -> Dict[str, Any]:
    if user.email_verified_at is not None:
        raise VerificationError(409, "already_verified", "Your email address is already verified.")
    now = datetime.utcnow()
    recent = (db.query(EmailVerificationToken)
              .filter(EmailVerificationToken.user_id == user.id, EmailVerificationToken.created_at > now - timedelta(hours=1))
              .order_by(EmailVerificationToken.created_at.desc()).all())
    if recent:
        wait = int(RESEND_COOLDOWN_SECONDS - (now - recent[0].created_at).total_seconds())
        if wait > 0:
            raise VerificationError(429, "cooldown", f"Please wait {wait} seconds before asking for another email.", wait)
    if len(recent) >= MAX_SENDS_PER_HOUR:
        oldest = recent[-1].created_at
        wait = max(1, int(3600 - (now - oldest).total_seconds()))
        raise VerificationError(429, "hourly_limit", f"Too many verification emails in the last hour. Try again in {max(1, wait // 60)} minutes.", wait)

    # A new link replaces every earlier unused one.
    db.query(EmailVerificationToken).filter(
        EmailVerificationToken.user_id == user.id, EmailVerificationToken.used_at.is_(None)
    ).update({"used_at": now}, synchronize_session=False)
    minutes = int(settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES)
    raw = generate_reset_token()
    record = EmailVerificationToken(user_id=user.id, email=user.email, token_hash=hash_reset_token(raw),
                                    expires_at=now + timedelta(minutes=minutes), created_at=now)
    db.add(record)
    db.commit()

    base = link_base(request_origin)
    link = f"{base}/verify-email?token={raw}"
    try:
        email_service.send_verification_email(recipient_email=user.email, recipient_name=user.name,
                                              verify_link=link, expires_minutes=minutes)
    except Exception as exc:
        # Nothing was sent, so the link must not stay usable; and the cooldown should not punish a failed send.
        db.delete(record)
        db.commit()
        status = getattr(exc, "status_code", 503)
        raise VerificationError(503 if status >= 500 else status, "send_failed",
                                getattr(exc, "detail", None) or "The verification email could not be sent. Please try again later.")
    logger.info(f"Verification email sent for user id {user.id}.")
    return {"sent_to": user.email, "expires_minutes": minutes, "link_opens_at": base,
            "link_local_only": opens_only_on_this_computer(base), **status_of(db, user)}


def _limit_verify_attempts(client_ip: Optional[str]) -> None:
    now = datetime.utcnow().timestamp()
    with _lock:
        dq = _verify_attempts[client_ip or "unknown"]
        while dq and dq[0] < now - 60:
            dq.popleft()
        if len(dq) >= 20:
            raise VerificationError(429, "too_many_attempts", "Too many attempts. Please wait a minute and open the link again.", 60)
        dq.append(now)


def verify_token(db: Session, raw_token: str, client_ip: Optional[str] = None) -> Dict[str, Any]:
    _limit_verify_attempts(client_ip)
    cleaned = (raw_token or "").strip()
    if not 16 <= len(cleaned) <= 200:
        raise VerificationError(400, "invalid", "This verification link is not valid. Please check that you copied the whole link.")
    record = db.query(EmailVerificationToken).filter(EmailVerificationToken.token_hash == hash_reset_token(cleaned)).first()
    if not record:
        raise VerificationError(400, "invalid", "This verification link is not valid. Please check that you copied the whole link.")
    user = db.query(User).filter(User.id == record.user_id).first()
    if not user or user.email != record.email:
        raise VerificationError(400, "invalid", "This verification link was for a different email address.")

    now = datetime.utcnow()
    if record.used_at is not None:
        if user.email_verified_at is not None:
            return {"status": "already_verified", "email": user.email, "email_verified_at": user.email_verified_at,
                    "message": "Your email address is already verified."}
        raise VerificationError(410, "replaced", "This link was replaced by a newer one. Use the latest verification email, or send a new one from your profile.")
    if now > record.expires_at:
        raise VerificationError(410, "expired", "This verification link has expired. Send a new one from Profile → Account & security.")

    # Atomic single-use claim, so two clicks at the same moment cannot both count.
    claimed = (db.query(EmailVerificationToken)
               .filter(EmailVerificationToken.id == record.id, EmailVerificationToken.used_at.is_(None))
               .update({"used_at": now}, synchronize_session=False))
    if claimed != 1:
        db.rollback()
        db.refresh(user)
        if user.email_verified_at is not None:
            return {"status": "already_verified", "email": user.email, "email_verified_at": user.email_verified_at,
                    "message": "Your email address is already verified."}
        raise VerificationError(410, "replaced", "This link was already used. Send a new one from your profile.")
    db.query(EmailVerificationToken).filter(
        EmailVerificationToken.user_id == user.id, EmailVerificationToken.used_at.is_(None)
    ).update({"used_at": now}, synchronize_session=False)
    if user.email_verified_at is None:
        user.email_verified_at = now
    db.commit()
    db.refresh(user)
    logger.info(f"Email address verified for user id {user.id}.")
    return {"status": "verified", "email": user.email, "email_verified_at": user.email_verified_at,
            "message": "Your email address is verified."}
