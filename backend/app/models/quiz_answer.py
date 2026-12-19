"""One answered question of an ISL Academy quiz attempt (2026-12-18)."""
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database.base import Base


class QuizAnswer(Base):
    __tablename__ = "quiz_answers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    quiz_result_id = Column(Integer, ForeignKey("quiz_results.id", ondelete="CASCADE"), nullable=False, index=True)
    question_index = Column(Integer, nullable=False)
    module = Column(String(30), nullable=False, index=True)        # module the question tests (used for module-wise accuracy)
    item_ref = Column(String(120), nullable=False)                 # e.g. 'alphabet:A', 'grammar:questions'
    prompt = Column(String(300), nullable=False)
    selected_option = Column(String(200), nullable=True)           # NULL = left unanswered (counted as incorrect)
    correct_option = Column(String(200), nullable=False)
    is_correct = Column(Boolean, nullable=False)

    quiz_result = relationship("QuizResult", back_populates="answers")
