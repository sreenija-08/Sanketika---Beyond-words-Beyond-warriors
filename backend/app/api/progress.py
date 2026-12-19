from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.models.progress import LearningProgress
from app.models.practice import PracticeAttempt
from app.models.quiz import QuizResult
from app.schemas.progress import ProgressResponse, ProgressSummaryResponse, ProgressUpdate
from app.services.progress_service import progress_service

router = APIRouter(prefix="/progress", tags=["Learning Progress"])


@router.get(
    "/",
    response_model=List[ProgressResponse],
    summary="Get learning progress for authenticated user"
)
def get_my_progress(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieves all lesson progress entries for the logged-in user."""
    return progress_service.get_user_progress(db, current_user.id)


@router.get(
    "/summary",
    response_model=ProgressSummaryResponse,
    summary="Read-only learning summary (quizzes, practised signs, lesson progress) for the authenticated user",
)
def get_my_progress_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uid = current_user.id
    quizzes = db.query(QuizResult).filter(QuizResult.user_id == uid).order_by(QuizResult.submitted_at.desc()).all()
    pct = [round(100.0 * q.quiz_score / q.total_questions, 1) for q in quizzes if q.total_questions]
    attempts = db.query(PracticeAttempt).filter(PracticeAttempt.user_id == uid).order_by(PracticeAttempt.attempt_date.desc()).all()
    recent: List[str] = []
    for a in attempts:
        if a.sign_name not in recent:
            recent.append(a.sign_name)
        if len(recent) == 8:
            break
    rows = db.query(LearningProgress).filter(LearningProgress.user_id == uid).all()
    return ProgressSummaryResponse(
        quizzes_taken=len(quizzes),
        best_quiz_percent=max(pct) if pct else None,
        last_quiz_percent=pct[0] if pct else None,
        practice_attempts=len(attempts),
        distinct_signs_practised=len({a.sign_name for a in attempts}),
        recent_signs=recent,
        lessons_started=sum(1 for r in rows if r.completion_percentage > 0 or r.completed),
        lessons_completed=sum(1 for r in rows if r.completed),
    )


@router.get(
    "/lesson/{lesson_id}",
    response_model=ProgressResponse,
    summary="Get progress on a specific lesson"
)
def get_lesson_progress(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieves progress on a single lesson."""
    progress = progress_service.get_progress_by_lesson(db, current_user.id, lesson_id)
    if not progress:
        # Default 0% response
        return ProgressResponse(
            id=0,
            user_id=current_user.id,
            lesson_id=lesson_id,
            completion_percentage=0.0,
            completed=False
        )
    return progress


@router.post(
    "/lesson/{lesson_id}",
    response_model=ProgressResponse,
    status_code=status.HTTP_200_OK,
    summary="Update or initialize lesson progress"
)
def update_lesson_progress(
    lesson_id: int,
    req: ProgressUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Updates completion percentage and completed status for a lesson."""
    return progress_service.upsert_progress(db, current_user.id, lesson_id, req)
