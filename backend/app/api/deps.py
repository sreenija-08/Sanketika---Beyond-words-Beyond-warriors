from typing import Generator, Optional
from fastapi import Depends, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.exceptions import AuthenticationException
from app.core.security import decode_token
from app.database.session import get_db
from app.models.user import User

# Bearer security scheme
security = HTTPBearer(auto_error=False)


def get_current_user(
    auth: Optional[HTTPAuthorizationCredentials] = Security(security),
    db: Session = Depends(get_db)
) -> User:
    """Validates JWT access token and returns authenticated User."""
    if not auth or not auth.credentials:
        raise AuthenticationException("Authorization header with Bearer token is required.")

    payload = decode_token(auth.credentials)
    if not payload or payload.get("type") != "access":
        raise AuthenticationException("Invalid or expired access token.")

    user_id = payload.get("sub")
    if not user_id:
        raise AuthenticationException("Token missing subject identifier.")

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user:
        raise AuthenticationException("User associated with this token does not exist.")

    token_ver = int(payload.get("tv", 1))
    if token_ver != int(getattr(user, "token_version", 1)):
        raise AuthenticationException("Session invalidated after password update. Please log in again.")

    return user


def get_optional_user_id(
    auth: Optional[HTTPAuthorizationCredentials] = Security(security),
) -> Optional[int]:
    """User id from a validly signed, unexpired access token, WITHOUT touching the database.

    Live recognition runs for every camera frame; it must not depend on (or wait for) the database. This only decides *whose*
    practice attempt to save afterwards; the save itself is a best-effort background task. Returns None for a missing/invalid token.
    """
    if not auth or not auth.credentials:
        return None
    payload = decode_token(auth.credentials)
    if not payload or payload.get("type") != "access" or not payload.get("sub"):
        return None
    try:
        return int(payload["sub"])
    except (TypeError, ValueError):
        return None


def get_optional_current_user(
    auth: Optional[HTTPAuthorizationCredentials] = Security(security),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Returns User if valid Bearer token provided, otherwise None."""
    if not auth or not auth.credentials:
        return None

    payload = decode_token(auth.credentials)
    if not payload or payload.get("type") != "access":
        return None

    user_id = payload.get("sub")
    if not user_id:
        return None

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or int(payload.get("tv", 1)) != int(getattr(user, "token_version", 1)):
        return None
    return user
