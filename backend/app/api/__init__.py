from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.conversations import router as conversations_router
from app.api.lessons import router as lessons_router
from app.api.progress import router as progress_router
from app.api.quizzes import router as quizzes_router
from app.api.practice import router as practice_router
from app.api.sign_recognition import router as sign_recognition_router
from app.api.speech import router as speech_router
from app.api.ai_assistant import router as ai_assistant_router
from app.api.academy import router as academy_router
from app.api.profile import router as profile_router
from app.api.email_verification import router as email_verification_router
from app.api.translator import router as translator_router

api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(conversations_router)
api_router.include_router(lessons_router)
api_router.include_router(progress_router)
api_router.include_router(quizzes_router)
api_router.include_router(practice_router)
api_router.include_router(sign_recognition_router)
api_router.include_router(speech_router)
api_router.include_router(ai_assistant_router)
api_router.include_router(academy_router)
api_router.include_router(profile_router)
api_router.include_router(email_verification_router)
api_router.include_router(translator_router)

__all__ = ["api_router"]
