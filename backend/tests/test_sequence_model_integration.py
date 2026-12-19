"""The trained INCLUDE word model (models/isl_pytorch_gru.pt) is loaded by the app and used by the live sequence service. Streaming policy under test:
default = model-only ("Sign not recognized" instead of guessing); hybrid geometric fallback is opt-in (SEQUENCE_GEOMETRIC_FALLBACK) and only an explicit
per-request engine="builtin" brings back the original rule-based built-in signs. Uses the real checkpoint; geometric answers are stubbed where noted (no data files, no network)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import settings
from app.schemas.sign_recognition import PredictSequenceRequest
from app.services.sequence_service import sequence_service
from app.services.sign_service import sign_service

MODEL = os.path.join(os.path.dirname(__file__), "..", "models", "isl_pytorch_gru.pt")


def _hand(shift=0.0):
    return [{"x": 0.5 + 0.01 * i + shift, "y": 0.5 + 0.02 * (i % 5), "z": 0.0} for i in range(21)]


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_trained_model_is_loaded_and_reports_its_vocabulary():
    assert sign_service.pytorch_classifier.is_ready()
    status = sign_service.get_status()
    assert status.sequence_model_loaded is True and status.sequence_engine_mode == "pytorch_gru"
    # 2026-12-16: the deployed checkpoint is the full-INCLUDE word model (2026-12-17: 314 words = INCLUDE 262 + ISL60 52 incl. "Still"; 17-word colour/season model kept as isl_pytorch_gru.17words_backup.pt)
    assert {"Red", "Winter", "Yellow", "Hello", "Doctor", "Water"} & set(status.sequence_vocabulary) >= {"Red", "Winter", "Yellow"}
    assert len(status.sequence_vocabulary) == 314
    assert "Hello" in status.supported_vocabulary                      # built-in vocabulary is still advertised for snapshot / preset use


def _stub(monkeypatch, geo=("Hello", 0.93, "heuristic_geometric"), model=("Uncertain", 0.2, "pytorch_gru")):
    """Model unsure + a stubbed geometric answer. Returns a counter of geometric calls."""
    calls = {"geo": 0}

    def fake_geo(l, r):
        calls["geo"] += 1
        return geo

    monkeypatch.setattr(sign_service, "classify_two_hands", fake_geo)
    monkeypatch.setattr(sign_service.pytorch_classifier, "predict_sequence", lambda seq: model)
    return calls


def _run(sid, engine=None, frames=14):
    out = []
    for k in range(frames):
        out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=_hand(), right_hand=_hand(0.3), reset=(k == 0), engine=engine)))
    return out


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_default_is_model_only_and_says_sign_not_recognized(monkeypatch):
    assert settings.SEQUENCE_GEOMETRIC_FALLBACK is False
    monkeypatch.setattr(settings, "SEQUENCE_MODEL_DECISION", "rolling")     # the old rolling-vote path (kept for rollback)
    calls = _stub(monkeypatch)                                         # geometric engine would confidently say "Hello" (0.93)
    res = _run("model-only-default")
    assert all(r.sign is None for r in res) and all(r.gloss_sequence == [] for r in res)
    assert res[-1].status == "low_confidence" and "not recognized" in res[-1].message.lower()
    assert calls["geo"] == 0                                           # the geometric engine is never consulted, so it cannot guess


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_hybrid_confident_fallback_is_allowed_through(monkeypatch):
    monkeypatch.setattr(settings, "SEQUENCE_GEOMETRIC_FALLBACK", True)
    _stub(monkeypatch, geo=("Hello", 0.93, "heuristic_geometric"))
    res = _run("hybrid-confident")
    assert any(r.sign == "Hello" for r in res)


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_hybrid_uncertain_fallback_does_not_guess(monkeypatch):
    monkeypatch.setattr(settings, "SEQUENCE_GEOMETRIC_FALLBACK", True)
    _stub(monkeypatch, geo=("Uncertain", 0.0, "heuristic_geometric"))
    res = _run("hybrid-uncertain")
    assert all(r.sign is None for r in res)
    assert res[-1].status == "low_confidence"


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_engine_model_overrides_hybrid_setting(monkeypatch):
    monkeypatch.setattr(settings, "SEQUENCE_GEOMETRIC_FALLBACK", True)  # server default says hybrid ...
    monkeypatch.setattr(settings, "SEQUENCE_MODEL_DECISION", "rolling")
    calls = _stub(monkeypatch)
    res = _run("model-forced", engine="model")                         # ... but this request demands model-only (e.g. a colour/season demo)
    assert all(r.sign is None for r in res) and calls["geo"] == 0


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_real_model_answers_only_from_its_own_vocabulary():
    vocab = set(sign_service.pytorch_classifier.classes)
    res = _run("real-model", engine="model")
    assert all(r.sign is None or r.sign in vocab for r in res)


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_builtin_signs_still_stream_with_engine_builtin_while_model_is_loaded():
    """Real geometric engine, real loaded model: engine="builtin" restores the original built-in streaming (Namaste, Help) and the model is not consulted. A built-in word needs the hand held still for SEQUENCE_BUILTIN_HOLD_FRAMES (8) frames."""
    sys.path.insert(0, os.path.dirname(__file__))
    from test_sign_recognition import make_two_hand_help, make_two_hand_namaste
    assert sign_service.pytorch_classifier.is_ready()
    sid = "builtin-streaming"
    sequence_service.clear_session(sid)
    left, right = make_two_hand_namaste()
    for _ in range(10):
        res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=left, right_hand=right, engine="builtin"))
    assert res.status == "recognized" and res.sign == "Namaste" and res.sequence_mode == "temporal_smoothed_static"
    for _ in range(2):
        sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, engine="builtin"))
    left, right = make_two_hand_help()
    for _ in range(10):
        res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=left, right_hand=right, engine="builtin"))
    assert res.gloss_sequence == ["NAMASTE", "HELP"]
    assert res.sequence_model_loaded is True                           # truthful: the model exists, this session just chose not to use it


def test_snapshot_path_keeps_builtin_signs():
    """The single-frame (snapshot/preset) path is the geometric engine and must keep recognising built-in signs while the sequence model is loaded."""
    sys.path.insert(0, os.path.dirname(__file__))
    from test_sign_recognition import make_two_hand_namaste
    left, right = make_two_hand_namaste()
    sign, conf, _ = sign_service.classify_two_hands(left, right)
    assert sign == "Namaste" and conf >= settings.SIGN_CONFIDENCE_THRESHOLD


# ---------------- 2026-12-17: "segment" decision (default): one decision per sign, when the hands are lowered ----------------

def _shape(k, shift=0.0):
    # Hand SHAPE changes frame to frame (finger spread), so it is real movement after the app's wrist/size normalisation (plain translation is not).
    return [{"x": 0.5 + shift + 0.01 * i, "y": 0.5 + (0.02 + 0.012 * (k % 4)) * (i % 5), "z": 0.0} for i in range(21)]


def _moving(k):
    return _shape(k), _shape(k + 2, 0.3)


def _sign_then_lower(sid, n=12, engine="model", still=False):
    out = []
    for k in range(n):
        l, r = (_hand(), _hand(0.3)) if still else _moving(k)
        out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=l, right_hand=r, reset=(k == 0), engine=engine)))
    for _ in range(settings.SEQUENCE_SEGMENT_END_NO_HAND_FRAMES):
        out.append(sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, engine=engine)))
    return out


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_segment_is_default_and_waits_until_hands_are_lowered(monkeypatch):
    assert settings.SEQUENCE_MODEL_DECISION == "segment"
    calls = _stub(monkeypatch)
    monkeypatch.setattr(sign_service.pytorch_classifier, "predict_top_k", lambda seq, k=3: [("Cat", 0.91), ("Dog", 0.05), ("Fish", 0.01)])
    res = _sign_then_lower("seg-confident")
    assert all(r.status == "buffering" and r.sign is None for r in res[:12])          # nothing is guessed while signing
    assert all(r.status == "buffering" for r in res[12:-1])                            # hands down, not yet long enough: still finishing
    last = res[-1]
    assert last.status == "recognized" and last.sign == "Cat" and last.new_token_emitted and last.gloss_sequence == ["CAT"]
    assert calls["geo"] == 0


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_segment_unsure_says_not_sure_with_closest_guesses(monkeypatch):
    monkeypatch.setattr(sign_service.pytorch_classifier, "predict_top_k", lambda seq, k=3: [("Cat", 0.31), ("Dog", 0.22), ("Fish", 0.1)])
    last = _sign_then_lower("seg-unsure")[-1]
    assert last.status == "low_confidence" and last.sign is None and last.gloss_sequence == []
    assert "not sure" in last.message.lower() and "Cat 31%" in last.message


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_segment_still_hands_and_too_short_signs_give_no_word(monkeypatch):
    monkeypatch.setattr(sign_service.pytorch_classifier, "predict_top_k", lambda seq, k=3: [("Cat", 0.99)])
    still = _sign_then_lower("seg-still", still=True)[-1]
    assert still.sign is None and still.gloss_sequence == [] and "did not move" in still.message
    short = _sign_then_lower("seg-short", n=settings.SEQUENCE_SEGMENT_MIN_FRAMES - 1)[-1]
    assert short.sign is None and short.gloss_sequence == [] and "too short" in short.message.lower()


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_segment_long_signing_is_decided_at_max_length(monkeypatch):
    monkeypatch.setattr(sign_service.pytorch_classifier, "predict_top_k", lambda seq, k=3: [("Cat", 0.9)])
    sid = "seg-long"; res = None
    for k in range(settings.SEQUENCE_SEGMENT_MAX_FRAMES):
        l, r = _moving(k)
        res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=l, right_hand=r, reset=(k == 0), engine="model"))
    assert res.status == "recognized" and res.gloss_sequence == ["CAT"]


@pytest.mark.skipif(not os.path.exists(MODEL), reason="trained checkpoint not present")
def test_segment_real_model_answers_only_from_its_vocabulary_and_completes_sentence_after_pause():
    vocab = set(sign_service.pytorch_classifier.classes)
    res = _sign_then_lower("seg-real")
    assert all(r.sign is None or r.sign in vocab for r in res)
    for _ in range(sequence_service.pause_complete_threshold + 2):                       # long pause: sentence completion still works if a word was added
        r = sequence_service.predict_sequence(PredictSequenceRequest(session_id="seg-real", engine="model"))
    assert r.status in ("no_hand", "sentence_completed")
