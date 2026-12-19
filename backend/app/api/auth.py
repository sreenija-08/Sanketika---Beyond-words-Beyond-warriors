from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    ResetPasswordResponse,
    Token,
    UserProfileResponse,
    VerifyResetTokenResponse,
)
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account"
)
def register(
    req: RegisterRequest,
    db: Session = Depends(get_db)
):
    """
    Registers a new user:
    - Validates name, email, password, and password confirmation
    - Hashes password securely using bcrypt
    - Persists user in the database
    - Returns sanitized user profile
    """
    user = auth_service.register(db, req)
    return user


@router.post(
    "/login",
    response_model=Token,
    status_code=status.HTTP_200_OK,
    summary="User login with email and password"
)
def login(
    req: LoginRequest,
    db: Session = Depends(get_db)
):
    """
    Authenticates user credentials:
    - Verifies email and password using bcrypt
    - Issues signed JWT access token with user claims
    """
    token = auth_service.login(db, req)
    return token


@router.get(
    "/profile",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile"
)
def get_profile(
    current_user: User = Depends(get_current_user)
):
    """
    Protected endpoint:
    - Requires valid Bearer JWT token in Authorization header
    - Returns authenticated user's profile
    """
    return current_user


@router.put(
    "/profile",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update current user profile"
)
def update_profile(
    req: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Protected endpoint to update profile:
    - Update display name
    - Email address cannot be changed (no verification of a new address yet); sending a different one gives 422
    - Change password (requires current password verification and confirmation)
    """
    updated_user = auth_service.update_profile(db, current_user, req)
    return updated_user


@router.get(
    "/me",
    response_model=UserProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile (alias for /profile)"
)
def get_me(
    current_user: User = Depends(get_current_user)
):
    """Alias for /profile returning current user details."""
    return current_user


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    status_code=status.HTTP_200_OK,
    summary="Request password reset email"
)
def forgot_password(
    req: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """
    Sends a single-use password reset link via configured SMTP.
    Prevents email enumeration with a generic success message.
    """
    client_ip = request.client.host if request.client else None
    return auth_service.request_password_reset(db, req.email, client_ip=client_ip)


@router.get(
    "/verify-reset-token",
    response_model=VerifyResetTokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify password reset token validity"
)
def verify_reset_token(
    token: str = Query(..., min_length=1),
    db: Session = Depends(get_db)
):
    """Checks whether the password reset token is valid, unused, and unexpired."""
    return auth_service.verify_reset_token(db, token)


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
    status_code=status.HTTP_200_OK,
    summary="Reset password with valid token"
)
def reset_password(
    req: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Verifies single-use reset token, hashes new password, and invalidates prior sessions."""
    client_ip = request.client.host if request.client else None
    return auth_service.reset_password(db, req, client_ip=client_ip)
