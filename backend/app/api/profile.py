"""Profile of the signed-in user. Every route works only on the user in the access token: there is no user id in
any path or body, so one user can never read or change another user's profile through these routes."""
import base64
import binascii
import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User, UserAvatar
from app.schemas.profile import LANGUAGES, AvatarUpload, ProfileResponse, ProfileUpdate

router = APIRouter(prefix="/profile", tags=["Profile"])

AVATAR_SIZE = 256
AVATAR_MAX_BYTES = 2 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}


def profile_of(user: User) -> ProfileResponse:
    return ProfileResponse(
        id=user.id, name=user.name, email=user.email, phone=user.phone or None,
        preferred_language=user.preferred_language, preferred_language_name=LANGUAGES.get(user.preferred_language or ""),
        created_at=user.created_at, updated_at=user.updated_at,
        has_avatar=user.avatar_updated_at is not None, avatar_updated_at=user.avatar_updated_at,
        # Signing in is the only account state SANKETIKA has (no suspension). Verified only via an emailed link.
        account_status="Active", email_verified=user.email_verified_at is not None,
        email_verified_at=user.email_verified_at,
    )


@router.get("", response_model=ProfileResponse, summary="Profile of the signed-in user")
def get_profile(current_user: User = Depends(get_current_user)):
    return profile_of(current_user)


@router.patch("", response_model=ProfileResponse, summary="Update full name, phone number or preferred language")
def update_profile(req: ProfileUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    sent = req.model_fields_set
    if not sent:
        raise HTTPException(status_code=422, detail="Nothing to update.")
    if "name" in sent:
        if req.name is None:
            raise HTTPException(status_code=422, detail="Full name cannot be empty.")
        current_user.name = req.name
    if "phone" in sent:
        current_user.phone = req.phone or None
    if "preferred_language" in sent:
        current_user.preferred_language = req.preferred_language
    current_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(current_user)
    return profile_of(current_user)


def _decode_picture(data_url: str) -> bytes:
    """Validates the upload and re-encodes it as a 256x256 JPEG (strips EXIF/GPS and anything hidden in the file)."""
    from PIL import Image, ImageOps, UnidentifiedImageError

    head, sep, b64 = data_url.partition(",")
    ctype = head[5:].split(";")[0].lower() if head.startswith("data:") else ""
    if not sep or ";base64" not in head or ctype not in ALLOWED_TYPES:
        raise HTTPException(status_code=422, detail="Upload a JPEG, PNG or WebP picture.")
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=422, detail="The picture could not be read.")
    if len(raw) > AVATAR_MAX_BYTES:
        raise HTTPException(status_code=413, detail="The picture is larger than 2 MB.")
    try:
        img = Image.open(io.BytesIO(raw))
        if img.format not in ("JPEG", "PNG", "WEBP"):
            raise HTTPException(status_code=422, detail="Upload a JPEG, PNG or WebP picture.")
        if img.width * img.height > 40_000_000:
            raise HTTPException(status_code=422, detail="The picture's dimensions are too large.")
        img = ImageOps.exif_transpose(img)
        img = ImageOps.fit(img.convert("RGB"), (AVATAR_SIZE, AVATAR_SIZE), Image.LANCZOS)
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(status_code=422, detail="The file is not a valid picture.")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue()


@router.put("/avatar", response_model=ProfileResponse, summary="Upload or replace the profile picture")
def put_avatar(req: AvatarUpload, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    data = _decode_picture(req.data_url)
    now = datetime.utcnow()
    row = db.query(UserAvatar).filter(UserAvatar.user_id == current_user.id).first()
    if row:
        row.data, row.content_type, row.updated_at = data, "image/jpeg", now
    else:
        db.add(UserAvatar(user_id=current_user.id, data=data, content_type="image/jpeg", updated_at=now))
    current_user.avatar_updated_at = now
    current_user.updated_at = now
    db.commit()
    db.refresh(current_user)
    return profile_of(current_user)


@router.get("/avatar", summary="The signed-in user's profile picture", responses={200: {"content": {"image/jpeg": {}}}})
def get_avatar(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    row = db.query(UserAvatar).filter(UserAvatar.user_id == current_user.id).first()
    if not row:
        raise HTTPException(status_code=404, detail="No profile picture.")
    return Response(content=row.data, media_type=row.content_type,
                    headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.delete("/avatar", response_model=ProfileResponse, summary="Remove the profile picture")
def delete_avatar(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db.query(UserAvatar).filter(UserAvatar.user_id == current_user.id).delete()
    current_user.avatar_updated_at = None
    current_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(current_user)
    return profile_of(current_user)
