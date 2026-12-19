from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, model_validator

try:
    import email_validator
    from pydantic import EmailStr
except ImportError:
    EmailStr = str


class RegisterRequest(BaseModel):
    """User registration schema with password confirmation validation."""
    name: str = Field(..., min_length=2, max_length=150, example="Aarav Sharma")
    email: EmailStr = Field(..., example="aarav@sanketika.ai")
    password: str = Field(..., min_length=8, max_length=128, example="SecurePassword123", description="8-128 characters")
    password_confirmation: str = Field(..., min_length=8, max_length=128, example="SecurePassword123", description="Must match password")

    @model_validator(mode="after")
    def verify_password_match(self):
        if self.password != self.password_confirmation:
            raise ValueError("password and password_confirmation do not match.")
        return self


class LoginRequest(BaseModel):
    """User authentication schema."""
    email: EmailStr = Field(..., example="aarav@sanketika.ai")
    password: str = Field(..., min_length=1, example="SecurePassword123")


class Token(BaseModel):
    """JWT Token response schema."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: int
    email: EmailStr
    name: str


class TokenPayload(BaseModel):
    """Decoded JWT payload structure."""
    sub: Optional[str] = None
    exp: Optional[int] = None
    email: Optional[str] = None
    name: Optional[str] = None


class ProfileUpdateRequest(BaseModel):
    """User profile update schema."""
    name: Optional[str] = Field(None, min_length=2, max_length=150, example="Aarav Sharma Updated")
    email: Optional[EmailStr] = Field(None, example="aarav.new@sanketika.ai")
    current_password: Optional[str] = Field(None, min_length=1, description="Required when changing password")
    new_password: Optional[str] = Field(None, min_length=8, max_length=128, description="New password (at least 8 characters)")
    new_password_confirmation: Optional[str] = Field(None, min_length=8, max_length=128, description="Confirmation of new password")

    @model_validator(mode="after")
    def verify_new_password(self):
        if self.new_password:
            if not self.current_password:
                raise ValueError("current_password is required when updating to a new password.")
            if self.new_password != self.new_password_confirmation:
                raise ValueError("new_password and new_password_confirmation do not match.")
            if self.current_password == self.new_password:
                raise ValueError("new_password must be different from current_password.")
        return self


class UserProfileResponse(BaseModel):
    """Standardized user profile response."""
    id: int
    name: str
    email: EmailStr
    created_at: datetime
    preferred_language: Optional[str] = None       # applied as the app language after sign-in
    avatar_updated_at: Optional[datetime] = None   # set when a profile picture exists
    email_verified_at: Optional[datetime] = None   # set only when an emailed verification link was opened

    class Config:
        from_attributes = True


class ForgotPasswordRequest(BaseModel):
    """Password reset email request schema."""
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    """Generic password reset response (prevents email enumeration)."""
    message: str


class VerifyResetTokenResponse(BaseModel):
    """Verification status for a password reset token."""
    valid: bool
    message: str


class ResetPasswordRequest(BaseModel):
    """Password reset submission schema with password confirmation."""
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)
    new_password_confirmation: str = Field(..., min_length=8, max_length=128)

    @model_validator(mode="after")
    def verify_passwords_match(self):
        if self.new_password != self.new_password_confirmation:
            raise ValueError("new_password and new_password_confirmation do not match.")
        return self


class ResetPasswordResponse(BaseModel):
    """Success response after resetting password."""
    message: str
