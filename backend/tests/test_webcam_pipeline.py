"""Regression tests for the 2026-12-16 physical-webcam failure ("Sequence service error", false "Brown").

Root cause: every recognition request did a Supabase user lookup (and opened a DB session); when the database host was unreachable the request died
with a 500 after 2-40 s. Recognition must NOT depend on the database. Also: mode separation, the model rejection gates and the built-in hold-still gate.
(Isolated SQLite from conftest; no Gemini, no Supabase.)
"""
import os
import random
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api import sign_recognition as sr
from app.core.config import settings
from app.core.security import create_access_token
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.practice import PracticeAttempt
from app.models.user import User
from app.services.sequence_service import sequence_service
from app.services.sign_service import sign_service
from test_sign_recognition import make_open_palm_right

client = TestClient(app)
COLOURS = {"Black", "Blue", "Brown", "Colour", "Ex. Monsoon", "Fall", "Green", "Grey", "Orange", "Pink", "Red", "Season", "Spring", "Summer", "White", "Winter", "Yellow"}
BUILTIN = {"Hello", "Namaste", "Thank You", "Help", "Doctor", "Hospital", "Water", "Yes", "No", "Price", "Book", "Police"}


def _jitter(hand, sigma, rnd):
    return [{"x": p["x"] + rnd.gauss(0, sigma), "y": p["y"] + rnd.gauss(0, sigma), "z": p["z"] + rnd.gauss(0, sigma)} for p in hand]


def _token():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        u = User(name="Webcam Tester", email=f"cam{random.randint(0, 10**9)}@example.test", password_hash="x")
        db.add(u); db.commit(); db.refresh(u)
        return u.id, create_access_token(str(u.id))
    finally:
        db.close()


def _seq(sid, left=None, right=None, engine_name="model", reset=False, token=None):
    h = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post("/api/predict-sequence", json={"session_id": sid, "left_hand": left, "right_hand": right, "engine": engine_name, "reset": reset}, headers=h)


def test_recognition_works_when_the_database_is_unreachable(monkeypatch):
    """The webcam bug: DB down must not turn recognition into a 500."""
    uid, tok = _token()

    def boom(*a, **k):
        raise RuntimeError("database unreachable (simulated)")

    monkeypatch.setattr(sr, "SessionLocal", boom)
    hand = make_open_palm_right()
    h = {"Authorization": f"Bearer {tok}"}
    for path, body in (("/api/predict-sign", {"right_hand": hand}), ("/api/predict-alphabet", {"right_hand": hand}), ("/api/predict-sequence", {"session_id": "dbdown", "right_hand": hand, "engine": "builtin"})):
        r = client.post(path, json=body, headers=h)
        assert r.status_code == 200, (path, r.status_code, r.text)


def test_attempt_is_still_saved_in_the_background_when_database_is_up():
    uid, tok = _token()
    db = SessionLocal()
    before = db.query(PracticeAttempt).filter_by(user_id=uid).count()
    r = client.post("/api/predict-sign", json={"right_hand": make_open_palm_right()}, headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200 and r.json().get("sign") == "Hello", r.text
    after = db.query(PracticeAttempt).filter_by(user_id=uid).count()
    db.close()
    assert after == before + 1


def test_aspect_is_validated_and_accepted():
    hand = make_open_palm_right()
    assert client.post("/api/predict-alphabet", json={"right_hand": hand, "aspect": 16 / 9}).status_code == 200
    assert client.post("/api/predict-alphabet", json={"right_hand": hand, "aspect": 0}).status_code == 422


def test_letter_digit_mode_never_returns_colour_season_or_builtin_words():
    rnd = random.Random(1)
    for k in range(25):
        hand = _jitter(make_open_palm_right(), 0.02, rnd)
        res = client.post("/api/predict-alphabet", json={"right_hand": hand}).json()
        assert res.get("sign") not in COLOURS | BUILTIN, res
        assert res["status"] in ("recognized", "low_confidence", "no_hand", "model_unavailable")


@pytest.mark.skipif(not sign_service.pytorch_classifier.is_ready(), reason="trained colour/season model not present")
def test_model_mode_rejects_a_hand_that_is_simply_held_up():
    """A static hand (any pose) must not produce a colour/season word: those are gestures with movement and mostly two hands."""
    rnd = random.Random(2)
    palm = make_open_palm_right()
    words = []
    for k in range(60):
        r = _seq("held-1", right=_jitter(palm, 0.002, rnd), reset=(k == 0)).json()
        if r.get("new_token_emitted"):
            words.append(r["sign"])
    assert words == []


def test_model_gate_logic_one_hand_window_is_rejected_but_two_hand_motion_passes():
    from app.services.sequence_service import ContinuousSequenceService as S
    import numpy as np
    one = []  # 20 frames, right hand only, still
    for k in range(20):
        v = np.zeros(128); v[127] = 1.0
        one.append(v)
    n, both, motion = S.window_stats(one, 15)
    assert n == 15 and both == 0.0 and motion == 0.0
    two = []
    for k in range(20):
        v = np.full(128, 0.001 * k); v[126] = 1.0; v[127] = 1.0
        two.append(v)
    n, both, motion = S.window_stats(two, 15)
    assert n == 15 and both == 1.0 and motion > 0


def test_builtin_hello_requires_a_held_hand_not_a_moving_one():
    rnd = random.Random(3)
    palm = make_open_palm_right()
    held = [r for k in range(30) for r in [_seq("bi-held", right=_jitter(palm, 0.001, rnd), engine_name="builtin", reset=(k == 0)).json()] if r.get("new_token_emitted")]
    assert held and held[0]["sign"] == "Hello"
    sweeping = [r for k in range(30) for r in [_seq("bi-move", right=_jitter(palm, 0.05, rnd), engine_name="builtin", reset=(k == 0)).json()] if r.get("new_token_emitted")]
    assert sweeping == []


def test_missing_hand_does_not_crash_or_invent_a_sign():
    rnd = random.Random(4)
    palm = make_open_palm_right()
    for k in range(40):
        right = None if 10 <= k < 14 else _jitter(palm, 0.002, rnd)   # right hand drops out for 4 frames
        r = _seq("gap", right=right, reset=(k == 0))
        assert r.status_code == 200
        body = r.json()
        if body.get("status") == "no_hand":
            assert body.get("sign") in (None, "")
