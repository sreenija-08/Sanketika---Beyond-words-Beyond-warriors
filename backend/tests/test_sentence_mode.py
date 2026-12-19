"""Live Sentences mode: one decision per whole signed sentence with the sentence model (a small temporary checkpoint, so the test does not depend on training)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

torch = pytest.importorskip("torch")

from app.core.config import settings
from app.ml.motion_features import FEATURE_VERSION, V2_INPUT_DIM
from app.ml.temporal_model import ISLTemporalGRU
from app.schemas.sign_recognition import PredictSequenceRequest
from app.services.sentence_model_service import pretty, sentence_model
from app.services.sequence_service import sequence_service

CLASSES = ["how are you", "i am fine", "what is your name"]


def _shape(k, shift=0.0):
    return [{"x": 0.4 + shift + 0.01 * i + 0.01 * k, "y": 0.5 + (0.02 + 0.012 * (k % 4)) * (i % 5), "z": 0.0} for i in range(21)]


@pytest.fixture
def tmp_sentence_model(tmp_path):
    torch.manual_seed(0)
    net = ISLTemporalGRU(num_classes=len(CLASSES), input_dim=V2_INPUT_DIM)
    p = tmp_path / "sent.pt"
    torch.save({"model_state_dict": net.state_dict(), "classes": CLASSES, "display": {c: c for c in CLASSES}, "input_dim": V2_INPUT_DIM, "hidden_dim": 128,
                "num_layers": 2, "arch": "gru", "features": FEATURE_VERSION, "T": 48}, p)
    old = sentence_model.loaded_path, sentence_model.net
    assert sentence_model.load(str(p))
    yield
    if old[0]:
        sentence_model.load(old[0])
    else:
        sentence_model.net = None


def _sentence(sid, n=20, gap_at=None):
    out = []
    for k in range(n):
        if gap_at is not None and gap_at <= k < gap_at + 3:          # a short hand dropout inside the sentence
            out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, engine="sentence")))
            continue
        out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=_shape(k), right_hand=_shape(k + 2, 0.3), reset=(k == 0),
                                                                            engine="sentence", aspect=16 / 9)))
    for _ in range(settings.SENTENCE_SEGMENT_END_NO_HAND_FRAMES):
        out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, engine="sentence")))
    return out


def test_pretty_sentence():
    assert pretty("how are you") == "How are you?"
    assert pretty("i am fine") == "I am fine."
    assert pretty("im hungry") == "I'm hungry."


def test_whole_sentence_is_decided_once_after_hands_are_lowered(tmp_sentence_model, monkeypatch):
    monkeypatch.setattr(settings, "SENTENCE_CONFIDENCE", 0.0)
    res = _sentence("sent-1")
    assert all(r.status in ("buffering",) for r in res[:-1])
    last = res[-1]
    assert last.status == "sentence_completed" and last.sentence_completed is True
    assert last.completed_sentence in [pretty(c) for c in CLASSES] and last.sign == last.completed_sentence
    assert len(last.candidates) == 3
    assert last.gloss_sequence == []                                     # word-mode sentence buffer untouched


def test_short_hand_gap_does_not_split_the_sentence(tmp_sentence_model, monkeypatch):
    monkeypatch.setattr(settings, "SENTENCE_CONFIDENCE", 0.0)
    res = _sentence("sent-2", gap_at=8)
    assert sum(r.status == "sentence_completed" for r in res) == 1 and res[-1].status == "sentence_completed"


def test_low_confidence_gives_not_sure_with_candidates(tmp_sentence_model, monkeypatch):
    monkeypatch.setattr(settings, "SENTENCE_CONFIDENCE", 1.01)
    last = _sentence("sent-3")[-1]
    assert last.status == "low_confidence" and last.message.startswith("Not sure") and len(last.candidates) == 3
    assert last.sentence_completed is False


def test_sentence_mode_without_model_reports_error():
    old = sentence_model.net
    sentence_model.net = None
    try:
        r = sequence_service.predict_sequence(PredictSequenceRequest(session_id="sent-4", left_hand=_shape(0), engine="sentence", reset=True))
        assert r.status == "error" and "not available" in r.message
    finally:
        sentence_model.net = old


def test_sentence_list_route(tmp_sentence_model):
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/api/sign-recognition/sentences")
    assert r.status_code == 200 and r.json()["loaded"] is True and r.json()["sentences"] == [pretty(c) for c in CLASSES]
