from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.lesson import LessonCreate, LessonResponse, LessonUpdate
from app.services.lesson_service import lesson_service

router = APIRouter(prefix="/lessons", tags=["Lessons"])


@router.get(
    "/",
    response_model=List[LessonResponse],
    summary="List all curriculum lessons"
)
def list_lessons(
    category: Optional[str] = Query(None, description="Filter lessons by category (e.g. healthcare, emergency, transit)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Retrieves all curriculum lessons, optionally filtered by category."""
    return lesson_service.list_all(db, category=category, skip=skip, limit=limit)


@router.get(
    "/{lesson_id}",
    response_model=LessonResponse,
    summary="Get lesson by ID"
)
def get_lesson(
    lesson_id: int,
    db: Session = Depends(get_db)
):
    """Retrieves details of a specific lesson."""
    return lesson_service.get_by_id(db, lesson_id)


@router.post(
    "/",
    response_model=LessonResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new lesson"
)
def create_lesson(
    req: LessonCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Creates a new curriculum lesson."""
    # Lessons are shared by every user (and progress rows cascade from them), and there is no admin role,
    # so no signed-in user may create, change or delete them (2026-12-18). Academy lessons come from the content catalog.
    raise HTTPException(status_code=403, detail="Lessons are managed by the ISL Academy content catalog.")


@router.put(
    "/{lesson_id}",
    response_model=LessonResponse,
    summary="Update an existing lesson"
)
def update_lesson(
    lesson_id: int,
    req: LessonUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Updates attributes of a curriculum lesson."""
    # Lessons are shared by every user (and progress rows cascade from them), and there is no admin role,
    # so no signed-in user may create, change or delete them (2026-12-18). Academy lessons come from the content catalog.
    raise HTTPException(status_code=403, detail="Lessons are managed by the ISL Academy content catalog.")


@router.delete(
    "/{lesson_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a lesson"
)
def delete_lesson(
    lesson_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Deletes a curriculum lesson by ID."""
    # Lessons are shared by every user (and progress rows cascade from them), and there is no admin role,
    # so no signed-in user may create, change or delete them (2026-12-18). Academy lessons come from the content catalog.
    raise HTTPException(status_code=403, detail="Lessons are managed by the ISL Academy content catalog.")
