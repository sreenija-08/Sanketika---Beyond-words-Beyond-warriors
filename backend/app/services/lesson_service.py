from typing import List, Optional
from sqlalchemy.orm import Session
from app.core.exceptions import EntityNotFoundException
from app.models.lesson import Lesson
from app.schemas.lesson import LessonCreate, LessonUpdate


class LessonService:
    """CRUD service for Curriculum Lessons."""

    @staticmethod
    def get_by_id(db: Session, lesson_id: int) -> Lesson:
        lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
        if not lesson:
            raise EntityNotFoundException("Lesson", lesson_id)
        return lesson

    @staticmethod
    def list_all(
        db: Session,
        category: Optional[str] = None,
        skip: int = 0,
        limit: int = 50
    ) -> List[Lesson]:
        query = db.query(Lesson)
        if category:
            query = query.filter(Lesson.category == category.lower().strip())
        return query.offset(skip).limit(limit).all()

    @staticmethod
    def create(db: Session, req: LessonCreate) -> Lesson:
        lesson = Lesson(
            title=req.title.strip(),
            description=req.description.strip() if req.description else None,
            category=req.category.lower().strip(),
            video_url=req.video_url.strip() if req.video_url else None
        )
        db.add(lesson)
        db.commit()
        db.refresh(lesson)
        return lesson

    @staticmethod
    def update(db: Session, lesson_id: int, req: LessonUpdate) -> Lesson:
        lesson = LessonService.get_by_id(db, lesson_id)
        if req.title is not None:
            lesson.title = req.title.strip()
        if req.description is not None:
            lesson.description = req.description.strip()
        if req.category is not None:
            lesson.category = req.category.lower().strip()
        if req.video_url is not None:
            lesson.video_url = req.video_url.strip()

        db.commit()
        db.refresh(lesson)
        return lesson

    @staticmethod
    def delete(db: Session, lesson_id: int) -> bool:
        lesson = LessonService.get_by_id(db, lesson_id)
        db.delete(lesson)
        db.commit()
        return True


lesson_service = LessonService()
