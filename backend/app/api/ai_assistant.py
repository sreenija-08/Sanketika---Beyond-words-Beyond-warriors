from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_optional_current_user
from app.core.exceptions import ValidationException
from app.models.user import User
from app.schemas.ai_assistant import (
    AIHistoryResponse,
    AskAIRequest,
    AskAIResponse,
    GenerateQuizRequest,
    GenerateQuizResponse,
)
from app.services.ai_assistant_service import ai_assistant_service

router = APIRouter(prefix="/ai-assistant", tags=["AI Learning Assistant (Gemini Flash + RAG)"])


@router.post(
    "/ask-ai",
    response_model=AskAIResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask AI Learning Assistant (Retrieval-First ISL Knowledge)",
    response_description="Strictly grounded explanation synthesized from verified ISLRTC Indian Sign Language curriculum"
)
def ask_ai_endpoint(
    req: AskAIRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    RAG-Powered AI Learning Assistant for Indian Sign Language:
    - Retrieves relevant verified ISL curriculum documents using semantic vector similarity.
    - If relevant knowledge is unavailable, strictly informs the user instead of hallucinating.
    - Prompts Google Gemini Flash with strict retrieval grounding instructions.
    - Stores the question and answer interaction in the `conversation_history` database table.
    - Associates the interaction with the authenticated user if Bearer token is provided.
    """
    if not req.query.strip():
        raise ValidationException("Query string cannot be empty.")

    user_id = current_user.id if current_user else None
    result = ai_assistant_service.ask_ai(req=req, db=db, user_id=user_id)
    return result


@router.post(
    "/generate-quiz",
    response_model=GenerateQuizResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate Grounded ISL Multiple-Choice Quiz",
    response_description="Returns 4-option multiple choice questions formulated strictly from verified ISL curriculum"
)
def generate_quiz_endpoint(
    req: GenerateQuizRequest
):
    """
    Generates multiple-choice quizzes strictly derived from the retrieved ISL knowledge base.
    Each question includes:
    - Question text
    - 4 multiple-choice options (A, B, C, D)
    - Zero-based index of the correct answer
    - Detailed pedagogical explanation
    """
    result = ai_assistant_service.generate_quiz(req)
    return result


@router.get(
    "/history",
    response_model=AIHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get AI Learning Interaction History",
    response_description="Returns user's past questions and AI responses persisted in the database"
)
def get_ai_history(
    limit: int = Query(20, ge=1, le=100, description="Number of interactions to return"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Retrieves chronological AI question-and-answer interactions.
    If authenticated, returns interactions for the current user.
    """
    # Signed-out callers (or callers with an invalid/expired token) must never see other people's conversations:
    # with no user the service used to return the newest AI chats of ALL users.
    if current_user is None:
        return AIHistoryResponse(total=0, history=[])
    return ai_assistant_service.get_history(db=db, user_id=current_user.id, limit=limit)
