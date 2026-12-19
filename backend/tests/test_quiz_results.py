"""Integration test: quiz results are saved per signed-in user and read back (Academy -> /api/v1/quizzes/results)."""
import os
import sys
import time

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.quiz import QuizResult  # noqa: F401  (ensures the table is registered)
from app.models.user import User

client = TestClient(app)


def _register_and_login(email: str, pw: str) -> dict:
    r = client.post("/api/auth/register", json={"name": "Quiz Test User", "email": email, "password": pw, "password_confirmation": pw})
    assert r.status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_quiz_result_requires_auth_validates_and_round_trips():
    Base.metadata.create_all(bind=engine)
    email = f"quiz_test_{int(time.time() * 1000)}@sanketika.ai"
    try:
        # anonymous users cannot save or read results
        assert client.post("/api/v1/quizzes/results", json={"quiz_score": 2, "total_questions": 3}).status_code in (401, 403)
        assert client.get("/api/v1/quizzes/results/me").status_code in (401, 403)

        headers = _register_and_login(email, "QuizPass#2026")

        # invalid payloads are rejected
        assert client.post("/api/v1/quizzes/results", json={"quiz_score": -1, "total_questions": 3}, headers=headers).status_code == 422
        assert client.post("/api/v1/quizzes/results", json={"quiz_score": 1, "total_questions": 0}, headers=headers).status_code == 422

        # valid results are stored and returned newest information for the same user only
        for score in (2, 3):
            r = client.post("/api/v1/quizzes/results", json={"quiz_score": score, "total_questions": 3}, headers=headers)
            assert r.status_code == 201
            assert r.json()["quiz_score"] == score and r.json()["total_questions"] == 3
        mine = client.get("/api/v1/quizzes/results/me?limit=5", headers=headers)
        assert mine.status_code == 200
        assert sorted(x["quiz_score"] for x in mine.json()) == [2.0, 3.0]
        assert len({x["user_id"] for x in mine.json()}) == 1

        # a second user does not see the first user's results
        other = _register_and_login(email.replace("quiz_test_", "quiz_other_"), "QuizPass#2026")
        assert client.get("/api/v1/quizzes/results/me", headers=other).json() == []
    finally:
        db = SessionLocal()
        try:
            for u in db.query(User).filter(User.email.in_([email, email.replace("quiz_test_", "quiz_other_")])).all():
                db.query(QuizResult).filter(QuizResult.user_id == u.id).delete()
                db.delete(u)
            db.commit()
        finally:
            db.close()
