from typing import List
from sqlalchemy.orm import Session
from app.models.practice import PracticeAttempt
from app.schemas.practice import PracticeAttemptCreate


class PracticeService:
    """CRUD service for Practice Attempts."""

    @staticmethod
    def record_attempt(
        db: Session,
        user_id: int,
        req: PracticeAttemptCreate
    ) -> PracticeAttempt:
        attempt = PracticeAttempt(
            user_id=user_id,
            sign_name=req.sign_name.strip(),
            confidence_score=req.confidence_score
        )
        db.add(attempt)
        db.commit()
        db.refresh(attempt)
        return attempt

    @staticmethod
    def list_user_attempts(
        db: Session,
        user_id: int,
        skip: int = 0,
        limit: int = 50
    ) -> List[PracticeAttempt]:
        return db.query(PracticeAttempt).filter(
            PracticeAttempt.user_id == user_id
        ).order_by(PracticeAttempt.attempt_date.desc()).offset(skip).limit(limit).all()


practice_service = PracticeService()
