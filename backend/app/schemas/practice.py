from datetime import datetime
from pydantic import BaseModel, Field


class PracticeAttemptBase(BaseModel):
    sign_name: str = Field(..., max_length=100, example="Doctor")
    confidence_score: float = Field(..., ge=0.0, le=1.0, example=0.94)


class PracticeAttemptCreate(PracticeAttemptBase):
    pass


class PracticeAttemptResponse(PracticeAttemptBase):
    id: int
    user_id: int
    attempt_date: datetime

    class Config:
        from_attributes = True
