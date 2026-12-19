from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class ChatTurn(BaseModel):
    """One earlier message of the current Mitra conversation (sent by the frontend for follow-up questions)."""
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=8000)


class AskAIRequest(BaseModel):
    """Input payload for POST /api/ai-assistant/ask-ai."""
    query: str = Field(
        ...,
        min_length=2,
        max_length=4000,
        example="How do I sign DOCTOR in Indian Sign Language?",
        description="Any question: ISL, accessibility, SANKETIKA or general topics (English, Telugu or Hindi)"
    )
    history: List[ChatTurn] = Field(
        default_factory=list,
        max_length=30,
        description="Earlier turns of this conversation, oldest first (only the most recent ones are used)"
    )
    topic_hint: Optional[str] = Field(
        None,
        example="healthcare",
        description="Optional domain topic hint (healthcare, emergency, grammar, alphabets, greetings)"
    )


class AskAIResponse(BaseModel):
    """Output payload for POST /api/ai-assistant/ask-ai."""
    answer: str = Field(..., description="Response strictly grounded in retrieved ISL curriculum knowledge")
    grounded: bool = Field(..., description="True if answer is grounded in retrieved ISL knowledge; False if topic unavailable")
    gemini_active: bool = Field(False, description="True if live Google Gemini model synthesized the answer")
    retrieved_sources: List[str] = Field(..., description="Titles of retrieved verified ISL learning modules")
    source_attribution: str = Field("", description="Sources of the knowledge base entries used for this answer")
    answer_basis: str = Field(
        "not_answered",
        description="'knowledge_base' (Gemini used SANKETIKA knowledge base entries), 'general_knowledge' (Gemini answered from its "
                    "own knowledge), 'knowledge_base_only' (Gemini unavailable: built-in entry shown) or 'not_answered'"
    )
    unverified_content: bool = Field(False, description="True if the answer used sign descriptions that have not been checked against the ISLRTC dictionary")
    model_used: str = Field("isl_curriculum_engine", example="gemini-3.5-flash-lite", description="Model that wrote the answer: a Gemini model name, 'isl_curriculum_engine' (Gemini unavailable or failed) or 'isl_curriculum_guardrail' (topic not in the curriculum)")
    conversation_id: Optional[int] = Field(None, description="Stored record ID in conversation_history table")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class QuizQuestion(BaseModel):
    """Single multiple-choice quiz question grounded in ISL knowledge base."""
    id: int = Field(..., example=1)
    question: str = Field(..., example="How is the sign for 'DOCTOR' executed in Indian Sign Language?")
    options: List[str] = Field(
        ...,
        min_items=4,
        max_items=4,
        example=[
            "Fingertips touching the forehead",
            "Tapping index and middle fingers on pulse area of non-dominant wrist",
            "Two hands crossing in front of chest",
            "Rubbing hands together near chin"
        ],
        description="Four multiple-choice options"
    )
    correct_option_index: int = Field(..., ge=0, le=3, example=1, description="Zero-based index of the correct option (0-3)")
    correct_answer: str = Field(..., example="Tapping index and middle fingers on pulse area of non-dominant wrist")
    explanation: str = Field(..., description="Detailed explanation of the correct sign mechanics")


class GenerateQuizRequest(BaseModel):
    """Input payload for POST /api/ai-assistant/generate-quiz."""
    topic: str = Field(
        "general",
        example="healthcare",
        description="Curriculum topic: 'alphabets', 'numbers', 'greetings', 'healthcare', 'emergency', 'transit', 'shopping', 'grammar', or 'general'"
    )
    num_questions: int = Field(3, ge=1, le=10, example=3, description="Number of questions to generate (1 to 10)")


class GenerateQuizResponse(BaseModel):
    """Output payload for POST /api/ai-assistant/generate-quiz."""
    quiz_title: str = Field(..., example="ISL Healthcare & Medical Vocabulary Quiz")
    topic: str = Field(..., example="healthcare")
    total_questions: int = Field(..., example=3)
    questions: List[QuizQuestion] = Field(..., description="Grounded multiple-choice questions")
    sources_used: List[str] = Field(..., description="Knowledge base modules used to formulate questions")


class AIInteractionHistoryItem(BaseModel):
    """Past AI learning question and answer interaction."""
    id: int
    user_id: Optional[int]
    question: str
    answer: str
    timestamp: datetime


class AIHistoryResponse(BaseModel):
    """Response payload for GET /api/ai-assistant/history."""
    total: int
    history: List[AIInteractionHistoryItem]
