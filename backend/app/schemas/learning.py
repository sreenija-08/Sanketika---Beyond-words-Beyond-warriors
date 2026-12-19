from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel
from app.models.lesson import DifficultyLevel, LessonCategory
from app.models.learning_progress import ProgressStatus


class LessonBase(BaseModel):
    title: str
    slug: str
    description: Optional[str] = None
    category: LessonCategory
    difficulty_level: DifficultyLevel = DifficultyLevel.BEGINNER
    sequence_order: int = 1
    gesture_gloss: str
    video_url: Optional[str] = None
    instruction_text: str
    xp_reward: int = 20
    is_active: bool = True


class LessonCreate(LessonBase):
    pass


class LessonUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    difficulty_level: Optional[DifficultyLevel] = None
    sequence_order: Optional[int] = None
    gesture_gloss: Optional[str] = None
    instruction_text: Optional[str] = None
    xp_reward: Optional[int] = None
    is_active: Optional[bool] = None


class LessonResponse(LessonBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProgressUpdate(BaseModel):
    status: ProgressStatus
    completion_percentage: float
    score: Optional[float] = 0.0


class ProgressResponse(BaseModel):
    id: int
    user_id: int
    lesson_id: int
    status: ProgressStatus
    completion_percentage: float
    score: float
    xp_earned: int
    last_practiced_at: datetime

    class Config:
        from_attributes = True


class UserDashboardStats(BaseModel):
    streak_days: int
    completed_lessons: int
    total_lessons: int
    total_xp: int
    fluency_level: str
    recent_progress: List[ProgressResponse] = []
