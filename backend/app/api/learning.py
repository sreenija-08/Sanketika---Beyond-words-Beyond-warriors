from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_active_user, get_db, require_roles
from app.models.lesson import LessonCategory
from app.models.user import User, UserRole
from app.schemas.learning import (
    LessonCreate,
    LessonResponse,
    ProgressResponse,
    ProgressUpdate,
    UserDashboardStats,
)
from app.services.learning_service import learning_service

router = APIRouter(prefix="/learning", tags=["ISL Learning Academy"])


@router.get("/lessons", response_model=List[LessonResponse])
def get_lessons(
    category: Optional[LessonCategory] = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Retrieves all active ISL learning modules, optionally filtered by category."""
    lessons = learning_service.get_lessons(db, category=category, skip=skip, limit=limit)
    return lessons


@router.get("/lessons/{lesson_id}", response_model=LessonResponse)
def get_lesson(
    lesson_id: int,
    db: Session = Depends(get_db)
):
    """Retrieves detailed instructional guide, gloss, and video for a specific lesson."""
    lesson = learning_service.get_lesson_by_id(db, lesson_id)
    return lesson


@router.post("/lessons", response_model=LessonResponse, status_code=status.HTTP_201_CREATED)
def create_lesson(
    req: LessonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.EDUCATOR]))
):
    """Creates a new ISL curriculum lesson. Requires ADMIN or EDUCATOR role."""
    lesson = learning_service.create_lesson(db, req)
    return lesson


@router.post("/progress/{lesson_id}", response_model=ProgressResponse)
def update_progress(
    lesson_id: int,
    req: ProgressUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Updates progress status, completion percentage, and awards XP for the authenticated user."""
    progress = learning_service.update_user_progress(db, current_user.id, lesson_id, req)
    return progress


@router.get("/dashboard/stats", response_model=UserDashboardStats)
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieves current user's daily streak, total XP, fluency level, and module completions."""
    stats = learning_service.get_user_dashboard_stats(db, current_user.id)
    return stats
