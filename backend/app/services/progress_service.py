from typing import List, Optional
from sqlalchemy.orm import Session
from app.core.exceptions import EntityNotFoundException
from app.models.lesson import Lesson
from app.models.progress import LearningProgress
from app.schemas.progress import ProgressUpdate


class ProgressService:
    """CRUD service for User Learning Progress."""

    @staticmethod
    def get_user_progress(db: Session, user_id: int) -> List[LearningProgress]:
        return db.query(LearningProgress).filter(LearningProgress.user_id == user_id).all()

    @staticmethod
    def get_progress_by_lesson(db: Session, user_id: int, lesson_id: int) -> Optional[LearningProgress]:
        return db.query(LearningProgress).filter(
            LearningProgress.user_id == user_id,
            LearningProgress.lesson_id == lesson_id
        ).first()

    @staticmethod
    def upsert_progress(
        db: Session,
        user_id: int,
        lesson_id: int,
        req: ProgressUpdate
    ) -> LearningProgress:
        # Verify lesson exists
        lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
        if not lesson:
            raise EntityNotFoundException("Lesson", lesson_id)

        progress = ProgressService.get_progress_by_lesson(db, user_id, lesson_id)
        if not progress:
            progress = LearningProgress(
                user_id=user_id,
                lesson_id=lesson_id,
                completion_percentage=req.completion_percentage,
                completed=req.completed
            )
            db.add(progress)
        else:
            progress.completion_percentage = req.completion_percentage
            progress.completed = req.completed

        db.commit()
        db.refresh(progress)
        return progress


progress_service = ProgressService()
