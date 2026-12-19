from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.quiz import QuizResultCreate, QuizResultResponse
from app.services.quiz_service import quiz_service

router = APIRouter(prefix="/quizzes", tags=["Quiz Results"])


@router.post(
    "/results",
    response_model=QuizResultResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit and record a quiz score"
)
def record_quiz_result(
    req: QuizResultCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Stores quiz performance (quiz_score, total_questions, submitted_at) for authenticated user."""
    return quiz_service.record_result(db, current_user.id, req)


@router.get(
    "/results/me",
    response_model=List[QuizResultResponse],
    summary="Get quiz results for authenticated user"
)
def get_my_quiz_results(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieves all past quiz attempts for the logged-in user."""
    return quiz_service.list_user_results(db, current_user.id, skip=skip, limit=limit)


@router.get(
    "/results",
    response_model=List[QuizResultResponse],
    summary="List quiz results"
)
def list_quiz_results(
    user_id: Optional[int] = Query(None, description="Filter by user ID"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lists the signed-in user's quiz results (user_id may only be the caller's own id)."""
    if user_id is not None and user_id != current_user.id:
        # Reading another user's records is not allowed (fixed 2026-12-18; there is no admin role).
        raise HTTPException(status_code=403, detail="You can only read your own records.")
    return quiz_service.list_user_results(db, current_user.id, skip=skip, limit=limit)
