"""Email verification routes.

- GET  /api/v1/email-verification/status   signed-in user's verification state
- POST /api/v1/email-verification/send     email a new single-use link to the signed-in user's own address
- POST /api/v1/email-verification/confirm  open a link (no sign-in needed: the token itself proves the mailbox)

An address is marked verified only by /confirm with a valid, unexpired, unused token. Sending never marks anything.
"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.services import email_verification_service as ev

router = APIRouter(prefix="/email-verification", tags=["Email verification"])


class VerificationStatus(BaseModel):
    email: str
    email_verified: bool
    email_verified_at: Optional[datetime] = None
    verification_sent_at: Optional[datetime] = None
    verification_pending: bool = False
    verification_expires_at: Optional[datetime] = None
    resend_available_in: int = 0


class SendResult(VerificationStatus):
    sent_to: str
    expires_minutes: int
    link_opens_at: str          # site address the emailed link opens (no token)
    link_local_only: bool       # True when that address works only on this computer (localhost)
    message: str


class ConfirmRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=400)
    model_config = {"extra": "forbid"}


class ConfirmResult(BaseModel):
    status: str
    email: str
    email_verified_at: datetime
    message: str


def _error(e: ev.VerificationError) -> JSONResponse:
    headers = {"Retry-After": str(e.retry_after)} if e.retry_after else None
    return JSONResponse(status_code=e.status, content={"detail": e.message, "code": e.code,
                                                       "retry_after": e.retry_after}, headers=headers)


@router.get("/status", response_model=VerificationStatus, summary="Email verification state of the signed-in user")
def verification_status(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return VerificationStatus(email=current_user.email, **ev.status_of(db, current_user))


@router.post("/send", response_model=SendResult, summary="Send (or resend) a verification link to your own email")
def send_verification(request: Request, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        result = ev.send_verification(db, current_user, request.headers.get("origin"))
    except ev.VerificationError as e:
        return _error(e)
    return SendResult(email=current_user.email, message=f"A verification link was sent to {current_user.email}.", **result)


@router.post("/confirm", response_model=ConfirmResult, summary="Confirm an email address with the emailed link")
def confirm_verification(req: ConfirmRequest, request: Request, db: Session = Depends(get_db)):
    try:
        return ConfirmResult(**ev.verify_token(db, req.token, request.client.host if request.client else None))
    except ev.VerificationError as e:
        return _error(e)
