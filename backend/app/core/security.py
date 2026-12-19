import base64
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import secrets
from typing import Any, Dict, Optional, Union
from app.core.config import settings

# Safe optional imports for production JWT & Bcrypt libraries
try:
    from jose import jwt
    JOSE_AVAILABLE = True
except ImportError:
    try:
        import jwt
        JOSE_AVAILABLE = True
    except ImportError:
        jwt = None
        JOSE_AVAILABLE = False

try:
    from passlib.context import CryptContext
    # "bcrypt" for passwords up to 72 bytes (every existing account), "bcrypt_sha256" (SHA-256 pre-hash, then bcrypt) for longer ones: plain bcrypt cannot take >72 bytes.
    pwd_context = CryptContext(schemes=["bcrypt", "bcrypt_sha256"], default="bcrypt", deprecated="auto")
    PASSLIB_AVAILABLE = True
except ImportError:
    pwd_context = None
    PASSLIB_AVAILABLE = False


def _b64_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode('utf-8').rstrip('=')


def _b64_decode(data: str) -> bytes:
    padding = '=' * (4 - (len(data) % 4))
    return base64.urlsafe_b64decode(data + padding)


def get_password_hash(password: str) -> str:
    """bcrypt hash of a plaintext password. Never falls back to a weaker scheme: if hashing is impossible the request fails loudly.

    (History, 2026-12-16: passwords over 72 bytes used to be stored silently as "sha256$" + sha256(password + SECRET_KEY[:16]); such accounts would also have stopped
    logging in the moment the JWT secret was rotated. Long passwords now use bcrypt_sha256.)
    """
    if not (PASSLIB_AVAILABLE and pwd_context):
        raise RuntimeError("bcrypt (passlib) is not available; refusing to store a weaker password hash.")
    scheme = "bcrypt_sha256" if len(password.encode("utf-8")) > 72 else "bcrypt"
    return pwd_context.using(default=scheme).hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against the stored hash (bcrypt / bcrypt_sha256; legacy "sha256$" hashes are still accepted, never created)."""
    if not hashed_password:
        return False
    if hashed_password.startswith("sha256$"):
        expected = "sha256$" + hashlib.sha256((plain_password + settings.SECRET_KEY[:16]).encode("utf-8")).hexdigest()
        return hmac.compare_digest(expected, hashed_password)
    if PASSLIB_AVAILABLE and pwd_context:
        try:
            return pwd_context.verify(plain_password, hashed_password)
        except Exception:
            return False
    return False


def password_hash_scheme(hashed_password: str) -> str:
    """Name of the stored hash format (no secret material): bcrypt | bcrypt_sha256 | legacy_sha256 | unknown."""
    if not hashed_password:
        return "unknown"
    if hashed_password.startswith("sha256$"):
        return "legacy_sha256"
    if PASSLIB_AVAILABLE and pwd_context:
        try:
            return pwd_context.identify(hashed_password) or "unknown"
        except Exception:
            return "unknown"
    return "unknown"


def password_hash_needs_upgrade(hashed_password: str) -> bool:
    """True for a hash that should be re-created in the current format after the owner has just proved the password (legacy sha256$, deprecated or low-cost bcrypt)."""
    if not hashed_password:
        return False
    if hashed_password.startswith("sha256$"):
        return True
    if PASSLIB_AVAILABLE and pwd_context:
        try:
            return bool(pwd_context.needs_update(hashed_password))
        except Exception:
            return False
    return False


def create_access_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None,
    extra_claims: Optional[Dict[str, Any]] = None
) -> str:
    """Creates a signed JWT access token."""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "exp": int(expire.timestamp()),
        "type": "access"
    }
    if extra_claims:
        to_encode.update(extra_claims)

    if JOSE_AVAILABLE and jwt:
        try:
            return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
        except Exception:
            pass

    # Built-in Standard Library JWT HS256 Generator
    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64_encode(json.dumps(header).encode('utf-8'))
    payload_b64 = _b64_encode(json.dumps(to_encode).encode('utf-8'))
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(settings.SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    sig_b64 = _b64_encode(signature)
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def create_refresh_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """Creates a longer-lived signed JWT refresh token."""
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode: Dict[str, Any] = {
        "sub": str(subject),
        "exp": int(expire.timestamp()),
        "type": "refresh"
    }

    if JOSE_AVAILABLE and jwt:
        try:
            return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
        except Exception:
            pass

    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64_encode(json.dumps(header).encode('utf-8'))
    payload_b64 = _b64_encode(json.dumps(to_encode).encode('utf-8'))
    signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
    signature = hmac.new(settings.SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
    sig_b64 = _b64_encode(signature)
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Decodes and validates a signed JWT token signature and expiration."""
    if JOSE_AVAILABLE and jwt:
        try:
            return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        except Exception:
            pass

    # Built-in Standard Library JWT HS256 Validator
    try:
        parts = token.split('.')
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode('utf-8')
        expected_sig = hmac.new(settings.SECRET_KEY.encode('utf-8'), signing_input, hashlib.sha256).digest()
        actual_sig = _b64_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None

        payload = json.loads(_b64_decode(payload_b64).decode('utf-8'))
        exp = payload.get('exp')
        if exp and datetime.utcnow().timestamp() > exp:
            return None  # Token expired
        return payload
    except Exception:
        return None


def generate_reset_token() -> str:
    """Generates a cryptographically secure URL-safe password reset token."""
    return secrets.token_urlsafe(32)


def hash_reset_token(raw_token: str) -> str:
    """Hashes a plaintext reset token using SHA-256 before database storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
