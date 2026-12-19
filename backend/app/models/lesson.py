from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database.base import Base


class Lesson(Base):
    __tablename__ = "lessons"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(100), nullable=False, index=True)
    video_url = Column(String(500), nullable=True)
    # Stable key of an ISL Academy lesson (e.g. 'alphabet-a'); NULL for lessons created before the Academy catalog (2026-12-18).
    slug = Column(String(120), nullable=True, unique=True, index=True)

    # Relationships
    progress = relationship("LearningProgress", back_populates="lesson", cascade="all, delete-orphan")
