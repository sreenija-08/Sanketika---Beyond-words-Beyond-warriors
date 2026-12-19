from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.practice import PracticeAttemptCreate, PracticeAttemptResponse
from app.services.practice_service import practice_service

router = APIRouter(prefix="/practice", tags=["Practice Attempts"])


@router.post(
    "/attempts",
    response_model=PracticeAttemptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a sign practice attempt"
)
def record_practice_attempt(
    req: PracticeAttemptCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Stores an evaluated sign practice attempt with sign_name, confidence_score, and attempt_date.
    """
    return practice_service.record_attempt(db, current_user.id, req)


@router.get(
    "/attempts/me",
    response_model=List[PracticeAttemptResponse],
    summary="Get practice attempts for authenticated user"
)
def get_my_practice_attempts(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieves practice attempt history for the logged-in user."""
    return practice_service.list_user_attempts(db, current_user.id, skip=skip, limit=limit)


@router.get(
    "/attempts",
    response_model=List[PracticeAttemptResponse],
    summary="List practice attempts"
)
def list_practice_attempts(
    user_id: Optional[int] = Query(None, description="Filter by user ID"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lists the signed-in user's practice attempts (user_id may only be the caller's own id)."""
    if user_id is not None and user_id != current_user.id:
        # Reading another user's records is not allowed (fixed 2026-12-18; there is no admin role).
        raise HTTPException(status_code=403, detail="You can only read your own records.")
    return practice_service.list_user_attempts(db, current_user.id, skip=skip, limit=limit)
