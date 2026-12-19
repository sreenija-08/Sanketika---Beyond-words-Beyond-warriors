from collections import defaultdict, deque
from datetime import datetime, timedelta
import threading
from typing import Deque, Dict, Optional
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.exceptions import AppException, AuthenticationException, ValidationException
from app.core.logging import logger
from app.core.security import (
    create_access_token,
    generate_reset_token,
    get_password_hash,
    hash_reset_token,
    password_hash_needs_upgrade,
    password_hash_scheme,
    verify_password,
)
from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
    Token,
    VerifyResetTokenResponse,
)
from app.services.email_service import email_service


_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


def enforce_rate_limit(bucket_key: str, max_requests: int = 5, window_seconds: int = 60) -> None:
    """Thread-safe sliding window rate limiter for password recovery endpoints."""
    now_ts = datetime.utcnow().timestamp()
    cutoff = now_ts - window_seconds
    with _RATE_LOCK:
        dq = _RATE_BUCKETS[bucket_key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= max_requests:
            raise AppException(
                status_code=429,
                detail="Too many password reset requests. Please wait a minute before trying again."
            )
        dq.append(now_ts)


class AuthService:
    """Authentication service managing user registration, login, and profile management."""

    @staticmethod
    def register(db: Session, req: RegisterRequest) -> User:
        """Registers a new user after verifying unique email and hashing password with bcrypt."""
        email = req.email.lower().strip()
        existing_user = db.query(User).filter(User.email == email).first()
        if existing_user:
            raise ValidationException("An account with this email address already exists.")

        user = User(
            name=req.name.strip(),
            email=email,
            password_hash=get_password_hash(req.password)
        )
        db.add(user)
        try:
            db.commit()                       # the account exists only once this returns; the API answers 201 after it, never before
        except IntegrityError:
            db.rollback()                     # two simultaneous sign-ups with the same address: the unique index decides
            raise ValidationException("An account with this email address already exists.")
        except Exception:
            db.rollback()
            raise
        db.refresh(user)
        return user

    @staticmethod
    def login(db: Session, req: LoginRequest) -> Token:
        """Authenticates user credentials using bcrypt and issues a signed JWT access token."""
        user = db.query(User).filter(User.email == req.email.lower().strip()).first()
        if not user:
            # The client always gets the same generic message (no account enumeration); the SERVER log says which case it was, without the email address.
            logger.warning("Login rejected: reason=unknown_email")
            raise AuthenticationException("Invalid email or password.")
        if not verify_password(req.password, user.password_hash):
            logger.warning(f"Login rejected: reason=password_mismatch user_id={user.id} hash_scheme={password_hash_scheme(user.password_hash)}")
            raise AuthenticationException("Invalid email or password.")

        # Only reached after the password was verified. Upgrade a legacy / outdated hash to the current bcrypt format with the SAME password.
        if password_hash_needs_upgrade(user.password_hash):
            try:
                user.password_hash = get_password_hash(req.password)
                db.commit()
                logger.info(f"Password hash upgraded to bcrypt after successful login (user_id={user.id}).")
            except Exception as exc:  # noqa: BLE001  never block a valid login because the upgrade failed
                db.rollback()
                logger.warning(f"Password hash upgrade skipped (user_id={user.id}): {type(exc).__name__}")

        access_token = create_access_token(
            subject=user.id,
            extra_claims={"email": user.email, "name": user.name, "tv": int(getattr(user, "token_version", 1))}
        )

        return Token(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user_id=user.id,
            email=user.email,
            name=user.name
        )

    @staticmethod
    def update_profile(db: Session, user: User, req: ProfileUpdateRequest) -> User:
        """Updates user profile information, email, and password."""
        if req.name is not None:
            user.name = req.name.strip()

        if req.email is not None and req.email.lower().strip() != user.email:
            # Changing the sign-in email needs proof that the new address belongs to the user (a confirmation link).
            # SANKETIKA cannot send one yet, and a stolen session could otherwise take over the account by
            # switching the email and then using "Forgot password". So the email cannot be changed here.
            raise ValidationException(
                "The sign-in email cannot be changed yet: SANKETIKA cannot verify a new email address."
            )

        if req.new_password is not None:
            if not req.current_password or not verify_password(req.current_password, user.password_hash):
                raise AuthenticationException("Current password provided is incorrect.")
            user.password_hash = get_password_hash(req.new_password)
            user.token_version = int(getattr(user, "token_version", 1)) + 1

        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def request_password_reset(
        db: Session,
        email: str,
        client_ip: Optional[str] = None,
    ) -> ForgotPasswordResponse:
        """
        Initiates password reset via configured SMTP without enumerating registered emails.
        Fails honestly (503) if SMTP is not configured.
        """
        generic_msg = (
            "If an account with that email address exists, a password reset link has been sent."
        )
        normalized_email = email.lower().strip()
        enforce_rate_limit(f"forgot:{client_ip or 'unknown'}", max_requests=5, window_seconds=60)

        # Require real SMTP configuration before querying or pretending an email was sent
        if not email_service.is_configured():
            email_service.send_password_reset_email(
                recipient_email=normalized_email,
                recipient_name="User",
                reset_link="",
                expires_minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
            )

        user = db.query(User).filter(User.email == normalized_email).first()
        if not user:
            return ForgotPasswordResponse(message=generic_msg)

        now = datetime.utcnow()
        expires_minutes = int(settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES)

        # Invalidate any previously issued unused reset tokens for this user
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        ).update({"used_at": now}, synchronize_session=False)

        raw_token = generate_reset_token()
        token_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=now + timedelta(minutes=expires_minutes),
            request_ip=client_ip[:64] if client_ip else None,
        )
        db.add(token_record)
        db.commit()

        base_url = settings.effective_frontend_url
        reset_link = f"{base_url}/reset-password?token={raw_token}"

        try:
            email_service.send_password_reset_email(
                recipient_email=user.email,
                recipient_name=user.name,
                reset_link=reset_link,
                expires_minutes=expires_minutes,
            )
        except Exception:
            # Invalidate the token if email delivery failed so dead tokens do not linger
            token_record.used_at = datetime.utcnow()
            db.commit()
            raise

        return ForgotPasswordResponse(message=generic_msg)

    @staticmethod
    def verify_reset_token(db: Session, raw_token: str) -> VerifyResetTokenResponse:
        """Checks whether a reset token exists, is unused, and has not expired."""
        cleaned = (raw_token or "").strip()
        if len(cleaned) < 16:
            return VerifyResetTokenResponse(valid=False, message="Invalid password reset token.")

        token_hash = hash_reset_token(cleaned)
        record = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()
        if not record:
            return VerifyResetTokenResponse(valid=False, message="Invalid password reset link.")
        if record.used_at is not None:
            return VerifyResetTokenResponse(valid=False, message="This password reset link has already been used.")
        if datetime.utcnow() > record.expires_at:
            return VerifyResetTokenResponse(valid=False, message="This password reset link has expired.")

        return VerifyResetTokenResponse(valid=True, message="Password reset token is valid.")

    @staticmethod
    def reset_password(
        db: Session,
        req: ResetPasswordRequest,
        client_ip: Optional[str] = None,
    ) -> ResetPasswordResponse:
        """
        Validates single-use token, updates user password hash, marks token used,
        and bumps token_version to invalidate pre-existing JWT sessions.
        """
        enforce_rate_limit(f"reset:{client_ip or 'unknown'}", max_requests=8, window_seconds=60)

        cleaned = req.token.strip()
        token_hash = hash_reset_token(cleaned)
        now = datetime.utcnow()

        record = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()
        if not record:
            raise ValidationException("Invalid password reset link.")
        if record.used_at is not None:
            raise ValidationException("This password reset link has already been used.")
        if now > record.expires_at:
            raise ValidationException("This password reset link has expired. Please request a new one.")

        user = db.query(User).filter(User.id == record.user_id).first()
        if not user:
            raise ValidationException("Account associated with this reset link no longer exists.")

        # Atomic single-use claim to prevent concurrent double redemption
        claimed = (
            db.query(PasswordResetToken)
            .filter(
                PasswordResetToken.id == record.id,
                PasswordResetToken.used_at.is_(None),
            )
            .update({"used_at": now}, synchronize_session=False)
        )
        if claimed != 1:
            db.rollback()
            raise ValidationException("This password reset link has already been used.")

        # Also invalidate any other unused reset tokens for this user
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        ).update({"used_at": now}, synchronize_session=False)

        user.password_hash = get_password_hash(req.new_password)
        user.token_version = int(getattr(user, "token_version", 1)) + 1
        db.commit()

        return ResetPasswordResponse(
            message="Your password has been reset successfully. Please log in with your new password."
        )


auth_service = AuthService()
