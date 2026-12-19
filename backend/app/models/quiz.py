from datetime import datetime
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.base import Base


class QuizResult(Base):
    __tablename__ = "quiz_results"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    quiz_score = Column(Float, nullable=False)
    total_questions = Column(Integer, nullable=False)
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    # Added 2026-12-18 for the ISL Academy quizzes (NULL on rows saved by the earlier Academy quiz panel).
    quiz_key = Column(String(50), nullable=True, index=True)     # alphabet | numbers | vocabulary | phrases | grammar | mixed
    correct_count = Column(Integer, nullable=True)
    attempt_uuid = Column(String(36), nullable=True)               # client-generated; makes repeated Submit clicks idempotent
    started_at = Column(DateTime, nullable=True)

    __table_args__ = (UniqueConstraint("user_id", "attempt_uuid", name="uq_quiz_result_user_attempt"),)

    # Relationships
    user = relationship("User", back_populates="quiz_results")
    answers = relationship("QuizAnswer", back_populates="quiz_result", cascade="all, delete-orphan", order_by="QuizAnswer.question_index")
