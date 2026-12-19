from typing import Optional
from pydantic import BaseModel, Field


class LessonBase(BaseModel):
    title: str = Field(..., max_length=200, example="Basic Healthcare Greetings")
    description: Optional[str] = Field(None, example="Learn how to sign Doctor, Hospital, and Pharmacy in ISL.")
    category: str = Field(..., max_length=100, example="healthcare")
    video_url: Optional[str] = Field(None, max_length=500, example="https://assets.sanketika.ai/lessons/healthcare_01.mp4")


class LessonCreate(LessonBase):
    pass


class LessonUpdate(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = Field(None, max_length=100)
    video_url: Optional[str] = Field(None, max_length=500)


class LessonResponse(LessonBase):
    id: int

    class Config:
        from_attributes = True
