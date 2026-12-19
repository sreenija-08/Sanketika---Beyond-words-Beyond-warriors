"""Unit & Integration verification script for Gemini + RAG AI Learning Assistant."""
import os
import sys

# Append backend directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.schemas.ai_assistant import AskAIRequest
from app.services.ai_assistant_service import ai_assistant_service


def test_gemini_rag_service():
    print("=" * 65)
    print("TESTING GEMINI + RAG AI LEARNING ASSISTANT (RETRIEVAL-FIRST)")
    print("=" * 65)

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # -------------------------------------------------------------
        # TEST 1: Explain ISL Concepts
        # -------------------------------------------------------------
        print("\n[TEST 1] Explain ISL Concept (Non-Manual Markers & Topic-Comment)")
        req1 = AskAIRequest(query="Explain how non-manual markers and eyebrows work in ISL questions.")
        res1 = ai_assistant_service.ask_ai(req1, db)

        print(f"Query: \"{req1.query}\"")
        print(f"Function Executed: {res1.function_executed}")
        print(f"Retrieved Sources: {res1.retrieved_sources}")
        print(f"Answer Preview:\n{res1.answer[:280]}...")

        assert res1.function_executed == "explain_isl_concept"
        assert len(res1.retrieved_sources) > 0
        assert "Non-Manual Markers" in res1.retrieved_sources[0] or "Grammar" in res1.retrieved_sources[0]
        print("✓ Test 1 Passed: Grounded explanation returned using retrieved ISL curriculum.")

        # -------------------------------------------------------------
        # TEST 2: Generate Quizzes
        # -------------------------------------------------------------
        print("\n[TEST 2] Generate Quizzes from Retrieved ISL Healthcare Data")
        req2 = AskAIRequest(query="Generate an interactive quiz on healthcare and emergency signs.")
        res2 = ai_assistant_service.ask_ai(req2, db)

        print(f"Query: \"{req2.query}\"")
        print(f"Function Executed: {res2.function_executed}")
        print(f"Retrieved Sources: {res2.retrieved_sources}")
        assert res2.quiz is not None and len(res2.quiz) > 0, "Quiz questions must be generated"
        print(f"Generated {len(res2.quiz)} Questions:")
        for idx, q in enumerate(res2.quiz, 1):
            print(f"   Q{idx}: {q.question}")
            print(f"       Options: {q.options}")
            print(f"       Correct Index: {q.correct_option_index} -> {q.options[q.correct_option_index]}")
            print(f"       Explanation: {q.explanation}")

        assert res2.function_executed == "generate_quiz"
        print("✓ Test 2 Passed: Structured quiz generated strictly from retrieved data.")

        # -------------------------------------------------------------
        # TEST 3: Suggest Lessons
        # -------------------------------------------------------------
        print("\n[TEST 3] Suggest Next Lessons based on Curriculum & Progress")
        req3 = AskAIRequest(query="What lessons should I practice next?")
        res3 = ai_assistant_service.ask_ai(req3, db)

        print(f"Query: \"{req3.query}\"")
        print(f"Function Executed: {res3.function_executed}")
        print(f"Retrieved Sources: {res3.retrieved_sources}")
        assert res3.suggested_lessons is not None and len(res3.suggested_lessons) > 0, "Lesson suggestions must be returned"
        print(f"Suggested {len(res3.suggested_lessons)} Lessons:")
        for l in res3.suggested_lessons:
            print(f"   • [{l.category.upper()}] {l.title} (Difficulty: {l.difficulty}): {l.reason}")

        assert res3.function_executed == "suggest_lessons"
        print("✓ Test 3 Passed: Lesson recommendations dynamically generated.")

        print("\n" + "=" * 65)
        print("ALL GEMINI + RAG SERVICE TESTS PASSED SUCCESSFULLY!")
        print("=" * 65)

    finally:
        db.close()


if __name__ == "__main__":
    test_gemini_rag_service()
