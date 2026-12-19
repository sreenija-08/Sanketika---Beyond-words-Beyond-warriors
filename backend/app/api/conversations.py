from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db, get_optional_current_user
from app.models.user import User
from app.schemas.conversation import ConversationCreate, ConversationResponse
from app.services.conversation_service import conversation_service

router = APIRouter(prefix="/conversations", tags=["Conversation History"])


@router.post(
    "/",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a conversation message"
)
def create_conversation_message(
    req: ConversationCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Stores an interaction message in the ConversationHistory table.
    Supports 'deaf_user' or 'hearing_user' sender types with 'sign', 'speech', or 'text' source types.
    """
    user_id = current_user.id if current_user else None
    message = conversation_service.create_message(db, req, user_id=user_id)
    return message


@router.get(
    "/",
    response_model=List[ConversationResponse],
    summary="List conversation history"
)
def list_conversations(
    user_id: Optional[int] = Query(None, description="Filter history by user ID"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """The signed-in user's conversation history. Until 2026-12-18 this endpoint needed no login and returned anyone's history."""
    if user_id is not None and user_id != current_user.id:
        # Reading another user's records is not allowed (fixed 2026-12-18; there is no admin role).
        raise HTTPException(status_code=403, detail="You can only read your own records.")
    return conversation_service.list_history(db, user_id=current_user.id, skip=skip, limit=limit)


@router.get(
    "/me",
    response_model=List[ConversationResponse],
    summary="Get conversation history for authenticated user"
)
def get_my_conversations(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieves messages associated with the authenticated user."""
    return conversation_service.list_history(db, user_id=current_user.id, skip=skip, limit=limit)
