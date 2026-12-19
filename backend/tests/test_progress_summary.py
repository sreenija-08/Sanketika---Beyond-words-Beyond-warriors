"""Integration test: GET /api/v1/progress/summary is read-only, per-user, and computed only from stored data (quizzes, practice attempts, lesson progress)."""
import os
import sys
import time

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.progress import LearningProgress
from app.models.lesson import Lesson
from app.models.practice import PracticeAttempt
from app.models.quiz import QuizResult
from app.models.user import User

client = TestClient(app)


def _login(email, pw="SummaryPass#2026"):
    assert client.post("/api/auth/register", json={"name": "Summary Tester", "email": email, "password": pw, "password_confirmation": pw}).status_code in (200, 201)
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_progress_summary_auth_empty_and_computed_values():
    Base.metadata.create_all(bind=engine)
    email = f"summary_test_{int(time.time() * 1000)}@sanketika.ai"
    other_email = email.replace("summary_test_", "summary_other_")
    lesson_id = None
    try:
        assert client.get("/api/v1/progress/summary").status_code in (401, 403)
        h = _login(email)
        empty = client.get("/api/v1/progress/summary", headers=h).json()
        assert empty["quizzes_taken"] == 0 and empty["best_quiz_percent"] is None and empty["practice_attempts"] == 0 and empty["recent_signs"] == []

        assert client.post("/api/v1/quizzes/results", json={"quiz_score": 2, "total_questions": 4}, headers=h).status_code == 201
        assert client.post("/api/v1/quizzes/results", json={"quiz_score": 3, "total_questions": 4}, headers=h).status_code == 201
        for name in ("Doctor", "Water", "Doctor"):
            assert client.post("/api/v1/practice/attempts", json={"sign_name": name, "confidence_score": 0.9}, headers=h).status_code == 201
        db = SessionLocal()
        try:
            lesson = Lesson(title="Summary test lesson", category="test")
            db.add(lesson); db.commit(); lesson_id = lesson.id
        finally:
            db.close()
        assert client.post(f"/api/v1/progress/lesson/{lesson_id}", json={"completion_percentage": 100.0, "completed": True}, headers=h).status_code in (200, 201)

        s = client.get("/api/v1/progress/summary", headers=h).json()
        assert s["quizzes_taken"] == 2 and s["best_quiz_percent"] == 75.0 and s["last_quiz_percent"] == 75.0
        assert s["practice_attempts"] == 3 and s["distinct_signs_practised"] == 2 and s["recent_signs"] == ["Doctor", "Water"]
        assert s["lessons_started"] == 1 and s["lessons_completed"] == 1

        other = _login(other_email)
        o = client.get("/api/v1/progress/summary", headers=other).json()
        assert o["quizzes_taken"] == 0 and o["practice_attempts"] == 0 and o["lessons_completed"] == 0       # another user's data is never mixed in
    finally:
        db = SessionLocal()
        try:
            for u in db.query(User).filter(User.email.in_([email, other_email])).all():
                for model in (LearningProgress, PracticeAttempt, QuizResult):
                    db.query(model).filter(model.user_id == u.id).delete()
                db.delete(u)
            if lesson_id is not None:
                db.query(Lesson).filter(Lesson.id == lesson_id).delete()
            db.commit()
        finally:
            db.close()
