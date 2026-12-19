"""Profile of the signed-in user (GET/PATCH /api/v1/profile)."""
import re
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

LANGUAGES = {"en": "English", "te": "Telugu", "hi": "Hindi"}
_PHONE_CHARS = re.compile(r"^\+?[0-9 ()\-]{7,25}$")


def normalize_phone(value: str) -> str:
    """'+91 98765-43210' -> '+919876543210'. 7-15 digits (E.164 allows at most 15), optional leading +."""
    v = value.strip()
    if not _PHONE_CHARS.match(v):
        raise ValueError("Use digits only, optionally starting with + (spaces, hyphens and brackets are allowed).")
    digits = re.sub(r"\D", "", v)
    if not 7 <= len(digits) <= 15:
        raise ValueError("A phone number has 7 to 15 digits.")
    if not v.startswith("+") and len(digits) == 10 and digits[0] not in "6789":
        raise ValueError("A 10-digit Indian mobile number starts with 6, 7, 8 or 9 (or add the country code with +).")
    return ("+" if v.startswith("+") else "") + digits


class ProfileResponse(BaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str] = None
    preferred_language: Optional[str] = None
    preferred_language_name: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    has_avatar: bool = False
    avatar_updated_at: Optional[datetime] = None
    account_status: str
    email_verified: bool = False
    email_verified_at: Optional[datetime] = None


class ProfileUpdate(BaseModel):
    """Only the fields sent are changed. name cannot be blank; phone "" or null removes the phone number."""
    name: Optional[str] = Field(None, max_length=150)
    phone: Optional[str] = Field(None, max_length=30)
    preferred_language: Optional[Literal["en", "te", "hi"]] = None

    model_config = {"extra": "forbid"}          # id, email, created_at ... cannot be sent at all

    @field_validator("name")
    @classmethod
    def _name(cls, v):
        if v is None:
            return v
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Full name must have at least 2 characters.")
        if not re.search(r"[^\W\d_]", v):
            raise ValueError("Full name must contain letters.")
        return v

    @field_validator("phone")
    @classmethod
    def _phone(cls, v):
        if v is None or v.strip() == "":
            return ""                             # explicit removal
        return normalize_phone(v)


class AvatarUpload(BaseModel):
    """A data URL (data:image/jpeg;base64,...) of a JPEG, PNG or WebP picture, at most 2 MB."""
    data_url: str = Field(..., max_length=2_900_000)
