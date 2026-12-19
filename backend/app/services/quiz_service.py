from typing import List
from sqlalchemy.orm import Session
from app.models.quiz import QuizResult
from app.schemas.quiz import QuizResultCreate


class QuizService:
    """CRUD service for Quiz Results."""

    @staticmethod
    def record_result(db: Session, user_id: int, req: QuizResultCreate) -> QuizResult:
        result = QuizResult(
            user_id=user_id,
            quiz_score=req.quiz_score,
            total_questions=req.total_questions
        )
        db.add(result)
        db.commit()
        db.refresh(result)
        return result

    @staticmethod
    def list_user_results(db: Session, user_id: int, skip: int = 0, limit: int = 50) -> List[QuizResult]:
        return db.query(QuizResult).filter(
            QuizResult.user_id == user_id
        ).order_by(QuizResult.submitted_at.desc()).offset(skip).limit(limit).all()


quiz_service = QuizService()
