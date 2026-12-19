from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.conversation import ConversationHistory
from app.schemas.conversation import ConversationCreate


class ConversationService:
    """CRUD service for Conversation History."""

    @staticmethod
    def create_message(
        db: Session,
        req: ConversationCreate,
        user_id: Optional[int] = None
    ) -> ConversationHistory:
        msg = ConversationHistory(
            user_id=user_id,
            sender_type=req.sender_type.lower().strip(),
            message=req.message.strip(),
            source_type=req.source_type.lower().strip()
        )
        db.add(msg)
        db.commit()
        db.refresh(msg)
        return msg

    @staticmethod
    def list_history(
        db: Session,
        user_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[ConversationHistory]:
        query = db.query(ConversationHistory)
        if user_id:
            query = query.filter(ConversationHistory.user_id == user_id)
        return query.order_by(ConversationHistory.timestamp.asc()).offset(skip).limit(limit).all()


conversation_service = ConversationService()
