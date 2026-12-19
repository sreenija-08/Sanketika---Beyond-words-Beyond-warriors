from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, LargeBinary, String
from sqlalchemy.orm import relationship
from app.database.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    token_version = Column(Integer, default=1, server_default="1", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Editable profile fields (all optional; NULL = "Not provided").
    phone = Column(String(20), nullable=True)
    preferred_language = Column(String(5), nullable=True)          # 'en' | 'te' | 'hi'
    updated_at = Column(DateTime, nullable=True)
    avatar_updated_at = Column(DateTime, nullable=True)            # set when a profile picture exists
    email_verified_at = Column(DateTime, nullable=True)            # set only when a verification link is opened

    # Relationships
    progress = relationship("LearningProgress", back_populates="user", cascade="all, delete-orphan")
    quiz_results = relationship("QuizResult", back_populates="user", cascade="all, delete-orphan")
    conversations = relationship("ConversationHistory", back_populates="user")
    practice_attempts = relationship("PracticeAttempt", back_populates="user", cascade="all, delete-orphan")
    password_reset_tokens = relationship("PasswordResetToken", back_populates="user", cascade="all, delete-orphan")
    email_verification_tokens = relationship("EmailVerificationToken", back_populates="user", cascade="all, delete-orphan")
    avatar = relationship("UserAvatar", back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="select")


class UserAvatar(Base):
    """Profile picture, kept out of the users row so normal user queries never load image bytes."""
    __tablename__ = "user_avatars"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    content_type = Column(String(30), nullable=False)
    data = Column(LargeBinary, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="avatar")
