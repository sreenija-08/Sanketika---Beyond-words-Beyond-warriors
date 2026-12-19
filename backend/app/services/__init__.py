from app.services.auth_service import auth_service
from app.services.user_service import user_service
from app.services.lesson_service import lesson_service
from app.services.progress_service import progress_service
from app.services.quiz_service import quiz_service
from app.services.conversation_service import conversation_service
from app.services.practice_service import practice_service

__all__ = [
    "auth_service",
    "user_service",
    "lesson_service",
    "progress_service",
    "quiz_service",
    "conversation_service",
    "practice_service",
]
