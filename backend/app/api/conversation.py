from typing import List, Optional
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_user, get_db
from app.models.conversation import SessionStatus
from app.models.user import User
from app.schemas.conversation import MessageCreate, MessageResponse, SessionCreate, SessionResponse
from app.services.conversation_service import conversation_service

router = APIRouter(prefix="/conversation", tags=["Two-Way Conversation Hub"])


@router.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_conversation_session(
    req: SessionCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Initializes a new shared two-way conversation session between Deaf and Hearing users."""
    user_id = current_user.id if current_user else None
    session = conversation_service.create_session(db, req, user_id=user_id)
    return session


@router.get("/sessions/{session_uuid}", response_model=SessionResponse)
def get_session_details(
    session_uuid: str,
    db: Session = Depends(get_db)
):
    """Retrieves conversation session metadata and full chronological transcript."""
    session = conversation_service.get_session_by_uuid(db, session_uuid)
    return session


@router.post("/sessions/{session_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def post_conversation_message(
    session_id: int,
    req: MessageCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user)
):
    """Appends an incoming message (sign recognition result or spoken audio transcript) to the session."""
    user_id = current_user.id if current_user else None
    message = conversation_service.add_message(db, session_id, req, user_id=user_id)
    return message


@router.get("/sessions/{session_id}/messages", response_model=List[MessageResponse])
def get_session_messages(
    session_id: int,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Retrieves paginated conversation history for an active session."""
    messages = conversation_service.get_session_messages(db, session_id, limit=limit)
    return messages


@router.patch("/sessions/{session_uuid}/end", response_model=SessionResponse)
def end_conversation_session(
    session_uuid: str,
    db: Session = Depends(get_db)
):
    """Marks an active conversation session as concluded."""
    session = conversation_service.get_session_by_uuid(db, session_uuid)
    session.status = SessionStatus.ENDED
    db.commit()
    db.refresh(session)
    return session
