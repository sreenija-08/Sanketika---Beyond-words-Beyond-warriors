"""Integration test: practice attempts are saved per signed-in user and read back newest first (Live Hub -> /api/v1/practice/attempts)."""
import os
import sys
import time

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.practice import PracticeAttempt
from app.models.user import User

client = TestClient(app)


def _login(email, pw):
    assert client.post("/api/auth/register", json={"name": "Practice Tester", "email": email, "password": pw, "password_confirmation": pw}).status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_practice_attempts_auth_validation_and_isolation():
    Base.metadata.create_all(bind=engine)
    email = f"practice_test_{int(time.time() * 1000)}@sanketika.ai"
    try:
        assert client.post("/api/v1/practice/attempts", json={"sign_name": "Doctor", "confidence_score": 0.9}).status_code in (401, 403)
        h = _login(email, "PracticePass#2026")
        assert client.post("/api/v1/practice/attempts", json={"sign_name": "Doctor", "confidence_score": 1.5}, headers=h).status_code == 422
        assert client.post("/api/v1/practice/attempts", json={"sign_name": "x" * 101, "confidence_score": 0.5}, headers=h).status_code == 422
        for name, c in (("Doctor", 0.81), ("Water", 0.93)):
            r = client.post("/api/v1/practice/attempts", json={"sign_name": name, "confidence_score": c}, headers=h)
            assert r.status_code == 201 and r.json()["sign_name"] == name
        mine = client.get("/api/v1/practice/attempts/me?limit=10", headers=h).json()
        assert [a["sign_name"] for a in mine][0] == "Water" and len(mine) == 2          # newest first
        other = _login(email.replace("practice_test_", "practice_other_"), "PracticePass#2026")
        assert client.get("/api/v1/practice/attempts/me", headers=other).json() == []
    finally:
        db = SessionLocal()
        try:
            for u in db.query(User).filter(User.email.in_([email, email.replace("practice_test_", "practice_other_")])).all():
                db.query(PracticeAttempt).filter(PracticeAttempt.user_id == u.id).delete()
                db.delete(u)
            db.commit()
        finally:
            db.close()
