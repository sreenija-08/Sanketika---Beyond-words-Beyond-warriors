from typing import List, Optional

from pydantic import BaseModel, Field


class ProgressBase(BaseModel):
    lesson_id: int
    completion_percentage: float = Field(0.0, ge=0.0, le=100.0, example=75.0)
    completed: bool = Field(False, example=False)


class ProgressCreate(ProgressBase):
    user_id: int


class ProgressUpdate(BaseModel):
    completion_percentage: float = Field(..., ge=0.0, le=100.0)
    completed: bool


class ProgressResponse(ProgressBase):
    id: int
    user_id: int

    class Config:
        from_attributes = True


class ProgressSummaryResponse(BaseModel):
    """Read-only learning summary computed from data that is actually stored for the user (nothing is invented)."""
    quizzes_taken: int = 0
    best_quiz_percent: Optional[float] = Field(None, description="Best saved quiz score as a percentage")
    last_quiz_percent: Optional[float] = None
    practice_attempts: int = 0
    distinct_signs_practised: int = 0
    recent_signs: List[str] = Field(default_factory=list, description="Most recently practised signs, newest first, without repeats")
    lessons_started: int = 0
    lessons_completed: int = 0
