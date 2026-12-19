from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ConversationBase(BaseModel):
    sender_type: str = Field(..., max_length=50, example="deaf_user", description="'deaf_user' or 'hearing_user'")
    message: str = Field(..., min_length=1, example="I need assistance at this counter.")
    source_type: str = Field(..., max_length=50, example="sign", description="'sign', 'speech', or 'text'")


class ConversationCreate(ConversationBase):
    pass


class ConversationResponse(ConversationBase):
    id: int
    user_id: Optional[int] = None
    timestamp: datetime

    class Config:
        from_attributes = True
