"""Teach mode + motion-aware (v2) word model in the live service. Real checkpoints; Teach data and personal models go to a temp folder (conftest)."""
import os
import sys
import time

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.schemas.sign_recognition import PredictSequenceRequest
from app.services.sequence_service import sequence_service
from app.services.sign_service import sign_service

MODEL = os.path.join(os.path.dirname(__file__), "..", "models", "isl_pytorch_gru.pt")
needs_model = pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")


def _shape(k, shift=0.0):
    return [{"x": 0.4 + shift + 0.01 * i + 0.01 * k, "y": 0.5 + (0.02 + 0.012 * (k % 4)) * (i % 5), "z": 0.0} for i in range(21)]


def _sign(sid, teach=None, n=12):
    out = []
    for k in range(n):
        out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=_shape(k), right_hand=_shape(k + 2, 0.3), reset=(k == 0),
                                                                            engine="model", aspect=16 / 9, teach_label=teach)))
    for _ in range(settings.SEQUENCE_SEGMENT_END_NO_HAND_FRAMES):
        out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, engine="model", teach_label=teach)))
    return out


@needs_model
def test_teach_label_saves_a_sample_and_emits_no_word():
    from app.services.personalize_service import personalize_service
    word = sign_service.pytorch_classifier.classes[0]
    last = _sign("teach-1", teach=word)[-1]
    assert last.status == "teach_saved" and last.teach_saved == {"word": word, "samples": 1}
    assert last.sign is None and last.gloss_sequence == [] and len(last.candidates) == 3
    assert personalize_service.summary()["samples"] == {word: 1}
    assert personalize_service.delete_word(word) == 1 and personalize_service.summary()["samples"] == {}


@needs_model
def test_teach_label_outside_vocabulary_is_refused():
    last = _sign("teach-2", teach="NotAWord")[-1]
    assert last.status == "low_confidence" and "not a word" in last.message


@needs_model
def test_recognised_word_reports_three_candidates_and_is_captured(tmp_path):
    last = _sign("cand-1")[-1]
    assert len(last.candidates) == 3 and all(c["word"] in sign_service.pytorch_classifier.classes for c in last.candidates)
    cap = settings.SEQUENCE_LIVE_CAPTURE_DIR
    files = os.listdir(cap)
    assert len(files) == 1
    z = np.load(os.path.join(cap, files[0]))
    assert z["landmarks"].shape[1:] == (2, 21, 3) and abs(float(z["aspect"]) - 16 / 9) < 1e-4 and list(z["top"]) == [c["word"] for c in last.candidates]


@needs_model
def test_motion_feature_checkpoint_is_used_live(tmp_path):
    import torch
    from app.ml.motion_features import FEATURE_VERSION, V2_INPUT_DIM
    from app.ml.temporal_model import ISLTemporalGRU
    clf = sign_service.pytorch_classifier
    original = clf.loaded_path
    net = ISLTemporalGRU(num_classes=3, input_dim=V2_INPUT_DIM)
    p = tmp_path / "v2.pt"
    torch.save({"model_state_dict": net.state_dict(), "classes": ["A", "B", "C"], "input_dim": V2_INPUT_DIM, "hidden_dim": 128, "num_layers": 2,
                "arch": "gru", "features": FEATURE_VERSION}, p)
    try:
        assert clf.reload(str(p)) and clf.feature_version == FEATURE_VERSION and clf.input_dim == V2_INPUT_DIM
        last = _sign("v2-live")[-1]
        assert last.candidates and {c["word"] for c in last.candidates} <= {"A", "B", "C"}
    finally:
        assert clf.reload(original)
    assert len(clf.classes) == 314


@needs_model
def test_teach_training_round_trip(monkeypatch):
    """Short real training run (few steps, no INCLUDE replay): personal model saved, loaded, held-out sample reported, reset restores the base model."""
    from app.services.personalize_service import personalize_service
    monkeypatch.setattr(settings, "TEACH_TRAIN_STEPS", 3)
    monkeypatch.setattr(settings, "TEACH_REPLAY_LANDMARKS", "does/not/exist.npz")
    monkeypatch.setattr(personalize_service, "_replay_cache", None)
    clf = sign_service.pytorch_classifier
    base = clf.loaded_path
    word = clf.classes[5]
    for k in range(3):
        _sign(f"teach-train-{k}", teach=word)
    assert personalize_service.summary()["samples"] == {word: 3}
    personalize_service.start_training()
    for _ in range(600):
        if personalize_service.job.get("state") != "running":
            break
        time.sleep(0.1)
    s = personalize_service.summary()
    assert s["job"]["state"] == "done", s["job"]
    assert s["using_personal_model"] and s["personal_model"]["samples_used"] == 2 and s["personal_model"]["held_out"] == 1
    personalize_service.reset_model()
    assert clf.loaded_path == base and not personalize_service.summary()["using_personal_model"]
    personalize_service.delete_word(word)


@needs_model
def test_still_class_is_never_emitted_as_a_word(monkeypatch):
    clf = sign_service.pytorch_classifier
    monkeypatch.setattr(clf, "predict_top_k", lambda seq, k=3: [("Still", 0.9), ("Hello", 0.05), ("Come", 0.03)])
    last = _sign("still-1")[-1]
    assert last.status == "low_confidence" and "still" in last.message.lower()
    assert last.sign is None and last.gloss_sequence == [] and all(c["word"] != "Still" for c in last.candidates)
