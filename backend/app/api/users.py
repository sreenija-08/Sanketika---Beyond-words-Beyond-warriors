from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.user import UserProfileResponse, UserResponse, UserUpdate
from app.services.user_service import user_service

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/",
    response_model=List[UserResponse],
    summary="List all users"
)
def list_users(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Listing every account's name and email is not available to normal users (there are no admin roles)."""
    raise HTTPException(status_code=403, detail="Listing users is not available.")


@router.get(
    "/me",
    response_model=UserProfileResponse,
    summary="Get current user profile"
)
def get_current_user_profile(
    current_user: User = Depends(get_current_user)
):
    """Returns profile details of the authenticated user."""
    return current_user


@router.put(
    "/me",
    response_model=UserProfileResponse,
    summary="Update current user profile"
)
def update_current_user_profile(
    req: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Updates profile of the authenticated user."""
    if req.password is not None:
        # This route never checked the current password or ended other sessions. Use PUT /api/auth/profile.
        raise HTTPException(status_code=400, detail="Change your password with PUT /api/auth/profile (needs your current password).")
    updated = user_service.update(db, current_user.id, req)
    return updated


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get user by ID"
)
def get_user_by_id(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Returns the caller's own record only; other users' profiles are not readable."""
    if user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only read your own profile.")
    return current_user
