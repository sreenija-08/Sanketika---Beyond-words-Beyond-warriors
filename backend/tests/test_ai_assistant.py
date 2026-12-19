"""
Unit and Integration Tests for Sanketika Gemini Flash + RAG AI Learning Assistant
"""
import os
import sys
import pytest

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.conversation import ConversationHistory
from app.schemas.ai_assistant import (
    AskAIRequest,
    AskAIResponse,
    GenerateQuizRequest,
    GenerateQuizResponse,
)
from app.services.ai_assistant_service import ai_assistant_service
from app.services.rag_knowledge_service import rag_knowledge_engine

client = TestClient(app)


@pytest.fixture(scope="module")
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    yield db
    db.close()


# =====================================================================
# UNIT TESTS
# =====================================================================

def test_rag_retrieval_medical():
    """Test semantic retrieval for medical/healthcare queries."""
    docs, score = rag_knowledge_engine.retrieve("How do I sign DOCTOR or HOSPITAL?", top_k=2)
    assert len(docs) > 0
    assert score > 0.20
    assert any("healthcare" in d["category"] for d in docs)
    assert any("DOCTOR" in d["content"] for d in docs)


def test_rag_retrieval_grammar_nmm():
    """Test retrieval for grammar and facial expressions (NMMs)."""
    docs, score = rag_knowledge_engine.retrieve("What facial expressions are used for Wh-questions?", top_k=2)
    assert len(docs) > 0
    assert any("grammar" in d["category"] for d in docs)
    assert any("eyebrows" in d["content"].lower() for d in docs)


def test_rag_retrieval_irrelevant_query():
    """Test that unrelated non-ISL queries return empty results (similarity < threshold)."""
    docs, score = rag_knowledge_engine.retrieve("What is quantum computing and blockchain cryptocurrency?", top_k=2)
    assert len(docs) == 0, "Irrelevant query should not match ISL curriculum!"


def test_ask_ai_grounded_response(setup_db):
    """Test that valid ISL queries return grounded response with attributed sources."""
    db = setup_db
    req = AskAIRequest(query="How is the sign for DOCTOR executed in Indian Sign Language?")
    res = ai_assistant_service.ask_ai(req=req, db=db, user_id=None)

    assert isinstance(res, AskAIResponse)
    assert res.grounded is True
    assert len(res.retrieved_sources) > 0
    # The old DOCTOR description matched the ASL sign and was removed (2026-12-18); the entry now says so.
    assert "DOCTOR: no checked ISL description" in res.answer
    assert "pulse" not in res.answer.lower()
    assert res.conversation_id is not None


def test_ask_ai_unavailable_topic_refusal(setup_db):
    """Test that queries outside the ISL knowledge base are strictly rejected with unavailable notice."""
    db = setup_db
    req = AskAIRequest(query="Explain how to trade derivatives on the New York Stock Exchange.")
    res = ai_assistant_service.ask_ai(req=req, db=db, user_id=None)

    assert isinstance(res, AskAIResponse)
    assert res.grounded is False
    assert len(res.retrieved_sources) == 0
    # No Gemini in tests (conftest blanks the key) and no knowledge base entry: Mitra says it cannot answer.
    assert "the built-in knowledge base has no entry on this question" in res.answer
    assert res.model_used == "isl_curriculum_guardrail" and res.answer_basis == "not_answered"
    assert "ISLRTC" not in res.source_attribution  # no source is claimed for a refusal


def test_generate_quiz_healthcare():
    """Test generating grounded multiple-choice quiz questions for healthcare topic."""
    req = GenerateQuizRequest(topic="healthcare", num_questions=2)
    quiz_res = ai_assistant_service.generate_quiz(req)

    assert isinstance(quiz_res, GenerateQuizResponse)
    assert quiz_res.total_questions >= 1
    for q in quiz_res.questions:
        assert len(q.options) == 4, "Every question must have exactly 4 options"
        assert 0 <= q.correct_option_index <= 3
        assert len(q.explanation) > 0


def test_generate_quiz_alphabets():
    """Test generating quiz questions for ISL fingerspelling & alphabets."""
    req = GenerateQuizRequest(topic="alphabets", num_questions=1)
    quiz_res = ai_assistant_service.generate_quiz(req)

    assert quiz_res.total_questions >= 1
    assert any("two-handed" in q.question.lower() or "alphabet" in q.question.lower() or "vowel" in q.question.lower() for q in quiz_res.questions)


def test_database_persistence_conversation_history(setup_db):
    """Test that ask_ai persists both user query and AI assistant answer in conversation_history."""
    db = setup_db
    req = AskAIRequest(query="Explain topic-comment structure in ISL grammar.")
    res = ai_assistant_service.ask_ai(req=req, db=db, user_id=None)

    # Check that AI assistant record exists in DB
    ai_record = db.query(ConversationHistory).filter(ConversationHistory.id == res.conversation_id).first()
    assert ai_record is not None
    assert ai_record.sender_type == "ai_assistant"
    assert ai_record.source_type == "ai_chat"
    assert len(ai_record.message) > 0


# =====================================================================
# API INTEGRATION TESTS
# =====================================================================

def test_api_ask_ai_endpoint():
    """Test POST /api/ai-assistant/ask-ai endpoint."""
    payload = {
        "query": "How do you sign HELP in an emergency?"
    }
    res = client.post("/api/ai-assistant/ask-ai", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "answer" in data
    assert data["grounded"] is True
    assert len(data["retrieved_sources"]) > 0
    assert "source_attribution" in data


def test_api_generate_quiz_endpoint():
    """Test POST /api/ai-assistant/generate-quiz endpoint."""
    payload = {
        "topic": "emergency",
        "num_questions": 2
    }
    res = client.post("/api/ai-assistant/generate-quiz", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "questions" in data
    assert len(data["questions"]) >= 1
    assert len(data["questions"][0]["options"]) == 4


def test_api_history_endpoint():
    """Test GET /api/ai-assistant/history endpoint."""
    res = client.get("/api/ai-assistant/history?limit=10")
    assert res.status_code == 200
    data = res.json()
    assert "total" in data
    assert "history" in data
