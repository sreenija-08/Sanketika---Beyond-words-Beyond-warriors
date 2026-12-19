from datetime import datetime
from pydantic import BaseModel, Field


class QuizResultBase(BaseModel):
    quiz_score: float = Field(..., ge=0.0, example=4.0)
    total_questions: int = Field(..., gt=0, example=5)


class QuizResultCreate(QuizResultBase):
    pass


class QuizResultResponse(QuizResultBase):
    id: int
    user_id: int
    submitted_at: datetime

    class Config:
        from_attributes = True
