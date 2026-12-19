"""
Standalone Verification Script for Sanketika Gemini Flash + RAG AI Learning Assistant
Tests:
1. RAG Knowledge Retrieval over ISLRTC Curriculum
2. Grounded Answer Synthesis (Doctor, Help, Non-Manual Markers)
3. Non-Hallucination & Unavailable Query Gate (Rejection of irrelevant queries)
4. AI Quiz Generation with 4 Options and Explanations
5. Database Persistence in ConversationHistory table
6. Verification of History Retrieval via GET /api/ai-assistant/history
"""

import os
import sys

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.conversation import ConversationHistory
from app.schemas.ai_assistant import (
    AskAIRequest,
    AskAIResponse,
    GenerateQuizRequest,
    GenerateQuizResponse,
)
from app.services.ai_assistant_service import ai_assistant_service
from app.services.rag_knowledge_service import rag_knowledge_engine


def run_tests():
    print("=" * 65)
    print("TESTING SANKETIKA GEMINI FLASH + RAG AI ASSISTANT")
    print("=" * 65)

    # Initialize DB tables
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # -------------------------------------------------------------
        # STEP 1: RAG Semantic Vector Retrieval
        # -------------------------------------------------------------
        print("\n[Step 1] Testing Semantic RAG Retrieval over ISL Knowledge Base...")
        docs, score = rag_knowledge_engine.retrieve("How do I sign DOCTOR in ISL?", top_k=2)
        print(f"✓ Retrieved {len(docs)} documents (Top Similarity Score: {score}):")
        for d in docs:
            print(f"  - [{d['category']}] {d['title']} (Source: {d['source']})")
        assert len(docs) > 0, "Failed to retrieve healthcare ISL content!"
        assert any("healthcare" in d["category"] for d in docs)

        # -------------------------------------------------------------
        # STEP 2: Grounded Answering (Doctor Sign Query)
        # -------------------------------------------------------------
        print("\n[Step 2] Testing Grounded Educational Answer (Query: 'How to sign DOCTOR')...")
        req_doc = AskAIRequest(query="How do I sign DOCTOR in Indian Sign Language?")
        res_doc = ai_assistant_service.ask_ai(req=req_doc, db=db, user_id=None)

        print(f"✓ Answer Generated:")
        print(f"  - Grounded:     {res_doc.grounded}")
        print(f"  - Model Used:   {res_doc.model_used}")
        print(f"  - Sources ({len(res_doc.retrieved_sources)}): {res_doc.retrieved_sources}")
        print(f"  - Attribution:  {res_doc.source_attribution}")
        print(f"  - Conv ID:      {res_doc.conversation_id}")
        print(f"\nAnswer Preview:\n{res_doc.answer[:300]}...\n")

        assert res_doc.grounded is True
        assert len(res_doc.retrieved_sources) > 0
        assert "pulse" in res_doc.answer.lower() or "wrist" in res_doc.answer.lower()

        # -------------------------------------------------------------
        # STEP 3: Grammar & Non-Manual Markers Query
        # -------------------------------------------------------------
        print("[Step 3] Testing ISL Grammar & Non-Manual Markers (NMMs)...")
        req_nmm = AskAIRequest(query="What are Non-Manual Markers in ISL and how do you ask Wh-Questions?")
        res_nmm = ai_assistant_service.ask_ai(req=req_nmm, db=db, user_id=None)

        print(f"✓ Sources: {res_nmm.retrieved_sources}")
        assert res_nmm.grounded is True
        assert "eyebrows" in res_nmm.answer.lower()
        print("✓ Verified Non-Manual Markers explanation contains eyebrow grammar.")

        # -------------------------------------------------------------
        # STEP 4: Strict Non-Hallucination Gate (Irrelevant Query)
        # -------------------------------------------------------------
        print("\n[Step 4] Testing Strict Non-Hallucination Gate on Irrelevant Query...")
        req_irrelevant = AskAIRequest(query="How do you build a nuclear reactor using enriched uranium?")
        res_irrelevant = ai_assistant_service.ask_ai(req=req_irrelevant, db=db, user_id=None)

        print(f"✓ Grounded: {res_irrelevant.grounded} (Expected: False)")
        print(f"✓ Sources:  {res_irrelevant.retrieved_sources} (Expected: Empty [])")
        print(f"✓ Refusal Text Preview: {res_irrelevant.answer[:120]}...")

        assert res_irrelevant.grounded is False
        assert len(res_irrelevant.retrieved_sources) == 0
        assert "I could not find verified Indian Sign Language" in res_irrelevant.answer
        print("✓ Strictly refused to hallucinate answer for non-curriculum query!")

        # -------------------------------------------------------------
        # STEP 5: Grounded Multiple-Choice Quiz Generation
        # -------------------------------------------------------------
        print("\n[Step 5] Testing AI Quiz Generation (Topic: 'emergency')...")
        quiz_req = GenerateQuizRequest(topic="emergency", num_questions=2)
        quiz_res = ai_assistant_service.generate_quiz(quiz_req)

        print(f"✓ Quiz Generated: '{quiz_res.quiz_title}' (Total: {quiz_res.total_questions} questions)")
        for q in quiz_res.questions:
            print(f"\n  [Q{q.id}] {q.question}")
            for idx, opt in enumerate(q.options):
                marker = "✓" if idx == q.correct_option_index else " "
                print(f"    ({chr(65 + idx)}) [{marker}] {opt}")
            print(f"    Explanation: {q.explanation}")
            assert len(q.options) == 4, "Must have exactly 4 options!"
            assert 0 <= q.correct_option_index <= 3

        # -------------------------------------------------------------
        # STEP 6: Database Persistence & History Retrieval
        # -------------------------------------------------------------
        print("\n[Step 6] Verifying Database Persistence in ConversationHistory...")
        history_record = db.query(ConversationHistory).filter(
            ConversationHistory.id == res_doc.conversation_id
        ).first()

        assert history_record is not None
        assert history_record.sender_type == "ai_assistant"
        assert history_record.source_type == "ai_chat"
        print(f"✓ Found DB Record [ID: {history_record.id}]: sender_type={history_record.sender_type}, source_type={history_record.source_type}")

        # Check history retrieval service
        history = ai_assistant_service.get_history(db=db, limit=5)
        print(f"✓ Successfully retrieved {history.total} past interaction records from DB.")
        assert history.total > 0

        print("\n" + "=" * 65)
        print("ALL GEMINI FLASH + RAG AI ASSISTANT TESTS PASSED SUCCESSFULLY!")
        print("=" * 65)

    finally:
        db.close()


if __name__ == "__main__":
    run_tests()
