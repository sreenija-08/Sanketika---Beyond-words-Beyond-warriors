from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from app.database.base import Base


class TranslationEntry(Base):
    """One translated turn of the Universal Translator, owned by the signed-in user. No audio is stored."""

    __tablename__ = "translation_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    conversation_id = Column(String(64), nullable=True, index=True)   # groups the turns of one conversation
    mode = Column(String(20), nullable=False)          # text | speech | conversation
    speaker = Column(String(1), nullable=True)         # A or B in two-person conversation mode
    input_type = Column(String(10), nullable=False)    # text | speech
    source_lang = Column(String(5), nullable=False)
    target_lang = Column(String(5), nullable=False)
    detected = Column(Boolean, nullable=False, default=False)
    source_text = Column(Text, nullable=False)
    translated_text = Column(Text, nullable=False)
    engine = Column(String(20), nullable=False)        # google | gemini | none
    engine_detail = Column(String(120), nullable=True)
    speech_confidence = Column(Integer, nullable=True)  # Whisper confidence 0-100 for speech input
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
