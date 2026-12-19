"""ISL Academy API (2026-12-18). Every progress/quiz endpoint acts only on the signed-in user's own records."""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.services.academy_service import AcademyError, academy_service, catalog

router = APIRouter(prefix="/academy", tags=["ISL Academy"])


class LessonStatusUpdate(BaseModel):
    status: Literal["in_progress", "completed"]


class QuizSubmission(BaseModel):
    seed: int = Field(..., ge=1, le=2**31)
    version: str = Field(..., min_length=1, max_length=40)
    attempt_uuid: str = Field(..., pattern=r"^[0-9a-fA-F-]{8,36}$")
    answers: List[Optional[int]] = Field(..., max_length=50)
    started_at: Optional[datetime] = None


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except AcademyError as e:
        raise HTTPException(status_code=e.status, detail=e.message)


@router.get("/catalog", summary="Academy modules, lessons, sources and quizzes (content only)")
def get_catalog() -> Dict[str, Any]:
    return catalog.public()


@router.get("/lessons/progress", summary="The signed-in user's status for every Academy lesson")
def get_lesson_progress(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Dict[str, Any]:
    return {"lessons": academy_service.lesson_statuses(db, user.id)}


@router.put("/lessons/{slug}/progress", summary="Mark a lesson in progress (opened) or completed (Mark as Learned)")
def put_lesson_progress(slug: str, body: LessonStatusUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _run(academy_service.set_lesson_status, db, user.id, slug, body.status)


@router.delete("/lessons/{slug}/progress/completed", summary="Mark as not learned (completed -> in progress)")
def unmark_lesson(slug: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _run(academy_service.unmark_lesson, db, user.id, slug)


@router.post("/quizzes/{quiz_key}/start", summary="New quiz attempt: questions without the answers")
def start_quiz(quiz_key: str, user: User = Depends(get_current_user)):
    if quiz_key.startswith("practice-"):
        raise HTTPException(status_code=404, detail="Use /academy/practice for practice sets.")
    return _run(academy_service.start_quiz, quiz_key)


@router.post("/quizzes/{quiz_key}/submit", status_code=201, summary="Grade and save a quiz attempt (repeat submits return the saved attempt)")
def submit_quiz(quiz_key: str, body: QuizSubmission, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _run(academy_service.submit_quiz, db, user.id, quiz_key, body.seed, body.version, body.attempt_uuid.lower(),
                body.answers, body.started_at)


@router.get("/quiz-attempts", summary="The signed-in user's quiz attempts, newest first")
def list_attempts(quiz_key: Optional[str] = Query(None, max_length=50), limit: int = Query(100, ge=1, le=200),
                  db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return academy_service.list_attempts(db, user.id, quiz_key, limit)


@router.get("/quiz-attempts/{attempt_id}", summary="One of the signed-in user's attempts with every answer")
def get_attempt(attempt_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _run(academy_service.attempt_detail, db, user.id, attempt_id)


@router.get("/practice/{module}", summary="Practice set with answers shown (not scored or saved)")
def practice_set(module: Literal["alphabet", "numbers", "vocabulary", "phrases", "grammar", "mixed"], seed: Optional[int] = Query(None, ge=1, le=2**31)):
    return _run(academy_service.start_quiz, f"practice-{module}", seed, practice=True)


@router.get("/dashboard", summary="My Progress: lesson completion and quiz accuracy (separate metrics)")
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return academy_service.dashboard(db, user.id)
