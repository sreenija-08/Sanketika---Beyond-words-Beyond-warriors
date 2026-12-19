"""
Comprehensive Unit, Architecture, Continuous Sequence & API Integration Tests
for Sanketika Two-Hand & Continuous ISL Recognition Platform.
"""
import os
import sys
import tempfile
import joblib
import numpy as np
import pytest
import torch
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.ml.temporal_model import (
    ISLContinuousCTCModel,
    ISLTemporalGRU,
    TEMPORAL_INPUT_DIM,
    compute_temporal_feature_sequence,
    ctc_greedy_decode,
)
from app.schemas.sign_recognition import (
    LowConfidenceResponse,
    PredictFrameRequest,
    PredictSequenceRequest,
    PredictSignRequest,
    PredictSignSuccessResponse,
    SequenceFrameInput,
)
from app.services.isl_sentence_decoder import isl_sentence_decoder
from app.services.sequence_service import sequence_service
from app.services.sign_service import ISL_VOCABULARY, SklearnSignClassifier, sign_service
from app.utils.landmark_extractor import landmark_extractor


@pytest.fixture(autouse=True)
def _rule_based_streaming_engine(monkeypatch):
    """These tests exercise the streaming/sentence logic with the rule-based geometric engine, i.e. the app with NO trained sequence model loaded.
    (The installed INCLUDE word model has its own tests in test_sequence_model_integration.py.)"""
    from app.services.sign_service import sign_service as _sign_service
    monkeypatch.setattr(_sign_service.pytorch_classifier, "model", None)
    yield


client = TestClient(app)


# =====================================================================
# REALISTIC LANDMARK FIXTURES (ONE-HAND & TWO-HAND)
# =====================================================================

def make_open_palm_right(shift_x: float = 0.0, shift_y: float = 0.0):
    """Wide spread open palm ('Hello') on right side."""
    pts = [
        {"x": 0.62, "y": 0.80, "z": 0.00},
        {"x": 0.56, "y": 0.74, "z": -0.01}, {"x": 0.51, "y": 0.68, "z": -0.02}, {"x": 0.46, "y": 0.63, "z": -0.03}, {"x": 0.42, "y": 0.58, "z": -0.04},
        {"x": 0.58, "y": 0.60, "z": -0.01}, {"x": 0.58, "y": 0.50, "z": -0.02}, {"x": 0.58, "y": 0.42, "z": -0.03}, {"x": 0.58, "y": 0.35, "z": -0.04},
        {"x": 0.62, "y": 0.58, "z": -0.01}, {"x": 0.62, "y": 0.48, "z": -0.02}, {"x": 0.62, "y": 0.40, "z": -0.03}, {"x": 0.62, "y": 0.32, "z": -0.04},
        {"x": 0.66, "y": 0.60, "z": -0.01}, {"x": 0.66, "y": 0.51, "z": -0.02}, {"x": 0.66, "y": 0.43, "z": -0.03}, {"x": 0.66, "y": 0.35, "z": -0.04},
        {"x": 0.70, "y": 0.64, "z": -0.01}, {"x": 0.70, "y": 0.56, "z": -0.02}, {"x": 0.70, "y": 0.48, "z": -0.03}, {"x": 0.70, "y": 0.40, "z": -0.04},
    ]
    return [{"x": p["x"] + shift_x, "y": p["y"] + shift_y, "z": p["z"]} for p in pts]


def mirror_hand_x(pts, pivot: float = 0.5):
    return [{"x": 2 * pivot - p["x"], "y": p["y"], "z": p["z"]} for p in pts]


def make_thank_you_hand():
    """Flat hand with 4 fingers extended closely together (not spread)."""
    return [
        {"x": 0.55, "y": 0.80, "z": 0.00},
        {"x": 0.51, "y": 0.73, "z": -0.01}, {"x": 0.50, "y": 0.66, "z": -0.02}, {"x": 0.50, "y": 0.61, "z": -0.02}, {"x": 0.51, "y": 0.56, "z": -0.02},
        {"x": 0.52, "y": 0.60, "z": -0.01}, {"x": 0.52, "y": 0.50, "z": -0.02}, {"x": 0.52, "y": 0.42, "z": -0.03}, {"x": 0.52, "y": 0.35, "z": -0.04},
        {"x": 0.55, "y": 0.58, "z": -0.01}, {"x": 0.55, "y": 0.48, "z": -0.02}, {"x": 0.55, "y": 0.40, "z": -0.03}, {"x": 0.55, "y": 0.32, "z": -0.04},
        {"x": 0.58, "y": 0.60, "z": -0.01}, {"x": 0.58, "y": 0.51, "z": -0.02}, {"x": 0.58, "y": 0.43, "z": -0.03}, {"x": 0.58, "y": 0.35, "z": -0.04},
        {"x": 0.61, "y": 0.64, "z": -0.01}, {"x": 0.61, "y": 0.56, "z": -0.02}, {"x": 0.61, "y": 0.48, "z": -0.03}, {"x": 0.61, "y": 0.40, "z": -0.04},
    ]


def make_water_hand():
    """'W' shape: index, middle, ring extended; pinky & thumb curled."""
    pts = make_open_palm_right()
    pts[4] = {"x": 0.57, "y": 0.68, "z": 0.01}
    pts[18] = {"x": 0.68, "y": 0.67, "z": 0.01}
    pts[19] = {"x": 0.68, "y": 0.69, "z": 0.02}
    pts[20] = {"x": 0.68, "y": 0.72, "z": 0.02}
    return pts


def make_curled_fist():
    """Closed fist ('Yes') with thumb tucked."""
    return [
        {"x": 0.55, "y": 0.80, "z": 0.00},
        {"x": 0.50, "y": 0.74, "z": -0.01}, {"x": 0.47, "y": 0.70, "z": -0.02}, {"x": 0.49, "y": 0.68, "z": -0.02}, {"x": 0.51, "y": 0.67, "z": -0.02},
        {"x": 0.52, "y": 0.65, "z": -0.01}, {"x": 0.52, "y": 0.70, "z": 0.01}, {"x": 0.52, "y": 0.73, "z": 0.02}, {"x": 0.52, "y": 0.76, "z": 0.03},
        {"x": 0.55, "y": 0.65, "z": -0.01}, {"x": 0.55, "y": 0.70, "z": 0.01}, {"x": 0.55, "y": 0.73, "z": 0.02}, {"x": 0.55, "y": 0.76, "z": 0.03},
        {"x": 0.58, "y": 0.65, "z": -0.01}, {"x": 0.58, "y": 0.70, "z": 0.01}, {"x": 0.58, "y": 0.73, "z": 0.02}, {"x": 0.58, "y": 0.76, "z": 0.03},
        {"x": 0.61, "y": 0.66, "z": -0.01}, {"x": 0.61, "y": 0.71, "z": 0.01}, {"x": 0.61, "y": 0.74, "z": 0.02}, {"x": 0.61, "y": 0.77, "z": 0.03},
    ]


def make_thumbs_up_fist():
    """Closed fist with thumb extended upward."""
    pts = make_curled_fist()
    pts[2] = {"x": 0.45, "y": 0.67, "z": -0.02}
    pts[3] = {"x": 0.42, "y": 0.56, "z": -0.03}
    pts[4] = {"x": 0.40, "y": 0.45, "z": -0.04}
    return pts


def make_two_hand_namaste():
    right = make_open_palm_right(shift_x=-0.10)
    left = mirror_hand_x(right, pivot=0.50)
    return left, right


def make_two_hand_help():
    base_left = mirror_hand_x(make_open_palm_right(shift_x=-0.05), pivot=0.50)
    base_left = [{"x": p["x"], "y": p["y"] + 0.08, "z": p["z"]} for p in base_left]
    top_right = [{"x": p["x"] - 0.08, "y": p["y"] - 0.05, "z": p["z"]} for p in make_thumbs_up_fist()]
    return base_left, top_right


def make_two_hand_doctor():
    left_arm = mirror_hand_x(make_open_palm_right(), pivot=0.50)
    # Left wrist is at (0.38, 0.80). Right hand holds wrist at (0.60, 0.76) pointing index+middle left onto (0.38, 0.80)
    right_pulse = [
        {"x": 0.60, "y": 0.76, "z": 0.00},   # 0: Wrist
        {"x": 0.56, "y": 0.70, "z": -0.01}, {"x": 0.53, "y": 0.66, "z": -0.02}, {"x": 0.54, "y": 0.68, "z": -0.02}, {"x": 0.56, "y": 0.71, "z": -0.02},
        {"x": 0.50, "y": 0.68, "z": -0.01}, {"x": 0.46, "y": 0.72, "z": -0.02}, {"x": 0.42, "y": 0.76, "z": -0.03}, {"x": 0.39, "y": 0.80, "z": -0.03},  # Index extended to left wrist
        {"x": 0.51, "y": 0.72, "z": -0.01}, {"x": 0.46, "y": 0.75, "z": -0.02}, {"x": 0.42, "y": 0.78, "z": -0.03}, {"x": 0.39, "y": 0.81, "z": -0.03},  # Middle extended to left wrist
        {"x": 0.53, "y": 0.76, "z": -0.01}, {"x": 0.55, "y": 0.75, "z": 0.01}, {"x": 0.57, "y": 0.76, "z": 0.02}, {"x": 0.58, "y": 0.76, "z": 0.03},   # Ring curled toward wrist
        {"x": 0.55, "y": 0.79, "z": -0.01}, {"x": 0.57, "y": 0.78, "z": 0.01}, {"x": 0.58, "y": 0.78, "z": 0.02}, {"x": 0.59, "y": 0.78, "z": 0.03},   # Pinky curled toward wrist
    ]
    return left_arm, right_pulse


def make_two_hand_hospital():
    right_roof = [
        {"x": 0.72, "y": 0.78, "z": 0.00},
        {"x": 0.65, "y": 0.70, "z": -0.01}, {"x": 0.61, "y": 0.63, "z": -0.02}, {"x": 0.57, "y": 0.57, "z": -0.03}, {"x": 0.54, "y": 0.52, "z": -0.03},
        {"x": 0.64, "y": 0.58, "z": -0.01}, {"x": 0.60, "y": 0.49, "z": -0.02}, {"x": 0.56, "y": 0.41, "z": -0.03}, {"x": 0.52, "y": 0.34, "z": -0.04},
        {"x": 0.67, "y": 0.56, "z": -0.01}, {"x": 0.62, "y": 0.47, "z": -0.02}, {"x": 0.57, "y": 0.39, "z": -0.03}, {"x": 0.52, "y": 0.32, "z": -0.04},
        {"x": 0.71, "y": 0.59, "z": -0.01}, {"x": 0.66, "y": 0.50, "z": -0.02}, {"x": 0.61, "y": 0.43, "z": -0.03}, {"x": 0.56, "y": 0.36, "z": -0.04},
        {"x": 0.74, "y": 0.63, "z": -0.01}, {"x": 0.70, "y": 0.55, "z": -0.02}, {"x": 0.66, "y": 0.48, "z": -0.03}, {"x": 0.61, "y": 0.42, "z": -0.04},
    ]
    left_roof = mirror_hand_x(right_roof, pivot=0.50)
    return left_roof, right_roof


def make_unknown_ambiguous_hand():
    """Unsupported posture: pinky + ring extended while index & middle curled (unsupported combination)."""
    pts = make_curled_fist()
    pts[14] = {"x": 0.58, "y": 0.52, "z": -0.02}
    pts[15] = {"x": 0.58, "y": 0.44, "z": -0.03}
    pts[16] = {"x": 0.58, "y": 0.36, "z": -0.04}
    pts[18] = {"x": 0.61, "y": 0.55, "z": -0.02}
    pts[19] = {"x": 0.61, "y": 0.47, "z": -0.03}
    pts[20] = {"x": 0.61, "y": 0.40, "z": -0.04}
    return pts


def make_collinear_ambiguous_landmarks():
    return [{"x": 0.50 + 0.005 * i, "y": 0.60 + 0.005 * i, "z": 0.0} for i in range(21)]


# =====================================================================
# PHASE 1 & PHASE 2 TESTS: NO FAKE HELLO FALLBACK + TWO-HAND FEATURES
# =====================================================================

def test_landmark_normalization_shape():
    """Single-hand normalization returns 63 floats with wrist at origin."""
    lms = make_open_palm_right()
    features = landmark_extractor.normalize_landmarks(lms)
    assert features.shape == (63,)
    assert features[0] == 0.0 and features[1] == 0.0 and features[2] == 0.0


def test_two_hand_normalization_shape_and_presence_mask():
    """Two-hand canonical normalizer produces 128 floats: [Left 63 | Right 63 | Mask 2]."""
    left, right = make_two_hand_namaste()

    vec_none = landmark_extractor.normalize_two_hands(None, None)
    assert vec_none.shape == (128,)
    assert np.all(vec_none == 0.0)

    vec_left = landmark_extractor.normalize_two_hands(left, None)
    assert vec_left.shape == (128,)
    assert vec_left[126] == 1.0 and vec_left[127] == 0.0
    assert np.all(vec_left[63:126] == 0.0)

    vec_right = landmark_extractor.normalize_two_hands(None, right)
    assert vec_right.shape == (128,)
    assert vec_right[126] == 0.0 and vec_right[127] == 1.0
    assert np.all(vec_right[:63] == 0.0)

    vec_both = landmark_extractor.normalize_two_hands(left, right)
    assert vec_both.shape == (128,)
    assert vec_both[126] == 1.0 and vec_both[127] == 1.0
    assert np.any(vec_both[:63] != 0.0) and np.any(vec_both[63:126] != 0.0)


def test_no_hand_detected_on_blank_image_never_fakes_hello():
    """Blank camera frame must report detected=False and must NEVER fabricate Hello."""
    blank_bgr = np.zeros((240, 320, 3), dtype=np.uint8)
    extraction = landmark_extractor.extract_two_hands(blank_bgr)
    assert extraction.detected is False
    assert extraction.left_present is False
    assert extraction.right_present is False

    import cv2, base64
    ok, buf = cv2.imencode(".jpg", blank_bgr)
    assert ok
    b64 = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")
    res = sign_service.predict_frame(PredictFrameRequest(image_base64=b64))
    assert isinstance(res, LowConfidenceResponse)
    assert res.left_hand_detected is False and res.right_hand_detected is False


def test_extended_prediction_no_longer_defaults_to_hello():
    """Empty landmarks on predict_extended must report success=False, NOT Hello."""
    ext = sign_service.predict_extended(PredictSignRequest(landmarks=[]))
    assert ext.success is False
    assert ext.top_prediction.sign_name != "Hello"
    assert ext.top_prediction.confidence == 0.0


# =====================================================================
# ONE-HAND & TWO-HAND MULTI-CLASS RECOGNITION TESTS
# =====================================================================

def test_left_hand_only_and_right_hand_only():
    """Both left_only and right_only hands work identically across supported signs."""
    right_w = make_water_hand()
    left_w = mirror_hand_x(right_w, pivot=0.50)

    res_r = sign_service.predict_sign_simple(PredictSignRequest(right_hand=right_w))
    assert isinstance(res_r, PredictSignSuccessResponse)
    assert res_r.sign == "Water"
    assert res_r.right_hand_detected is True and res_r.left_hand_detected is False
    assert res_r.handedness_mode == "right_only"

    res_l = sign_service.predict_sign_simple(PredictSignRequest(left_hand=left_w))
    assert isinstance(res_l, PredictSignSuccessResponse)
    assert res_l.sign == "Water"
    assert res_l.left_hand_detected is True and res_l.right_hand_detected is False
    assert res_l.handedness_mode == "left_only"


def test_different_one_hand_supported_signs():
    """Verifies multi-class discrimination without Hello bias."""
    cases = [
        (make_open_palm_right(), "Hello"),
        (make_thank_you_hand(), "Thank You"),
        (make_water_hand(), "Water"),
        (make_curled_fist(), "Yes"),
        (make_thumbs_up_fist(), "Help"),
    ]
    for pts, expected in cases:
        res = sign_service.predict_sign_simple(PredictSignRequest(right_hand=pts))
        assert isinstance(res, PredictSignSuccessResponse), f"Expected {expected}, got {res}"
        assert res.sign == expected, f"Expected {expected}, got {res.sign}"
        assert res.confidence >= 0.70


def test_both_hands_isl_signs():
    """Verifies true two-hand ISL recognition for Namaste, Help, Doctor, Hospital."""
    left_n, right_n = make_two_hand_namaste()
    res_n = sign_service.predict_sign_simple(PredictSignRequest(left_hand=left_n, right_hand=right_n))
    assert isinstance(res_n, PredictSignSuccessResponse)
    assert res_n.sign == "Namaste"
    assert res_n.num_hands == 2 and res_n.left_hand_detected and res_n.right_hand_detected

    left_h, right_h = make_two_hand_help()
    res_h = sign_service.predict_sign_simple(PredictSignRequest(left_hand=left_h, right_hand=right_h))
    assert isinstance(res_h, PredictSignSuccessResponse)
    assert res_h.sign == "Help" and res_h.num_hands == 2

    left_d, right_d = make_two_hand_doctor()
    res_d = sign_service.predict_sign_simple(PredictSignRequest(left_hand=left_d, right_hand=right_d))
    assert isinstance(res_d, PredictSignSuccessResponse)
    assert res_d.sign == "Doctor" and res_d.num_hands == 2

    left_hp, right_hp = make_two_hand_hospital()
    res_hp = sign_service.predict_sign_simple(PredictSignRequest(left_hand=left_hp, right_hand=right_hp))
    assert isinstance(res_hp, PredictSignSuccessResponse)
    assert res_hp.sign == "Hospital" and res_hp.num_hands == 2


def test_unknown_and_low_confidence_rejection():
    """Unsupported postures and collinear noise are strictly rejected (< 0.70)."""
    for bad in (make_unknown_ambiguous_hand(), make_collinear_ambiguous_landmarks(), []):
        res = sign_service.predict_sign_simple(PredictSignRequest(landmarks=bad))
        assert isinstance(res, LowConfidenceResponse)
        assert res.message == "Low confidence. Please retry."


# =====================================================================
# PHASE 3 & PHASE 4 TESTS: MODEL SHAPE COMPATIBILITY & CONTINUOUS SEQUENCES
# =====================================================================

def test_model_input_dimension_safety_and_bundle_loading():
    """
    1. Legacy 63-feature model is safely rejected (never passed 128 features).
    2. Properly bundled 128-feature two-hand model loads and predicts accurately with LabelEncoder.
    3. Temporal PyTorch BiGRU accepts (Batch, T, 254) spatio-temporal sequences.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        # 1. Incompatible 63-D model check
        legacy_path = os.path.join(tmpdir, "legacy_63.joblib")
        clf_63 = RandomForestClassifier(n_estimators=5, random_state=42)
        clf_63.fit(np.random.randn(10, 63), np.array([0, 1] * 5))
        joblib.dump(clf_63, legacy_path)

        bad_wrapper = SklearnSignClassifier(legacy_path, expected_dim=128)
        assert bad_wrapper.is_ready() is False
        assert "Incompatible model" in (bad_wrapper.load_warning or "")

        # 2. Compatible 128-D two-hand bundle check
        good_path = os.path.join(tmpdir, "two_hand_128.joblib")
        rng = np.random.default_rng(7)
        X_toy = np.vstack([
            rng.normal(0.0, 0.05, size=(12, 128)) + np.array([1.0] * 128),
            rng.normal(0.0, 0.05, size=(12, 128)) - np.array([1.0] * 128),
        ]).astype(np.float32)
        y_labels = np.array(["Namaste"] * 12 + ["Hospital"] * 12)
        le = LabelEncoder()
        y_enc = le.fit_transform(y_labels)
        clf_128 = RandomForestClassifier(n_estimators=10, random_state=42).fit(X_toy, y_enc)
        joblib.dump(
            {"model": clf_128, "label_encoder": le, "classes": list(le.classes_), "feature_dim": 128},
            good_path,
        )

        good_wrapper = SklearnSignClassifier(good_path, expected_dim=128)
        assert good_wrapper.is_ready() is True
        sign, conf, mode = good_wrapper.predict(X_toy[0])
        assert sign == "Namaste" and conf >= 0.70 and mode == "sklearn_random_forest"

    # 3. PyTorch BiGRU & Continuous CTC BiGRU variable-length shape tests
    for seq_len in (12, 25):
        spatial_seq = np.zeros((seq_len, 128), dtype=np.float32)
        spatial_seq[:, 126] = 1.0
        temporal_seq = compute_temporal_feature_sequence(spatial_seq)
        assert temporal_seq.shape == (seq_len, TEMPORAL_INPUT_DIM)

        gru = ISLTemporalGRU(num_classes=5, input_dim=TEMPORAL_INPUT_DIM)
        out = gru(torch.from_numpy(temporal_seq).unsqueeze(0))
        assert out.shape == (1, 5)

        ctc_net = ISLContinuousCTCModel(num_classes=5, input_dim=TEMPORAL_INPUT_DIM)
        ctc_logits = ctc_net(torch.from_numpy(temporal_seq).unsqueeze(0))
        assert ctc_logits.shape == (1, seq_len, 6)  # +1 for CTC <blank>
        decoded = ctc_greedy_decode(ctc_logits, ["HELLO", "NAMASTE", "DOCTOR", "HELP", "WATER"])
        assert isinstance(decoded, list) and len(decoded) == 1


def test_continuous_sequence_deduplication_and_sentence_decoding():
    """
    Tests rolling buffer smoothing, anti-repetition on identical frames,
    boundary reset via no-hand gap, and ISL Topic-Comment sentence construction.
    """
    sid = "pytest_seq_1"
    sequence_service.clear_session(sid)

    left_n, right_n = make_two_hand_namaste()
    # Feed 6 identical Namaste frames -> should emit NAMASTE exactly once
    for _ in range(6):
        res = sequence_service.predict_sequence(
            PredictSequenceRequest(session_id=sid, left_hand=left_n, right_hand=right_n)
        )
    assert res.status == "recognized"
    assert res.sign == "Namaste"
    assert res.gloss_sequence == ["NAMASTE"]

    # Brief no-hand pause -> detects no_hand & enables next sign boundary
    for _ in range(2):
        gap = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid))
    assert gap.status == "no_hand"

    # Feed 4 stable Help (two-hand) frames -> should decode ["NAMASTE", "HELP"]
    left_h, right_h = make_two_hand_help()
    for _ in range(4):
        res2 = sequence_service.predict_sequence(
            PredictSequenceRequest(session_id=sid, left_hand=left_h, right_hand=right_h)
        )
    assert res2.status == "recognized"
    assert res2.gloss_sequence == ["NAMASTE", "HELP"]
    assert res2.grammar_matched is True
    assert res2.sentence == "Namaste, please help me."

    # Unsupported combination does NOT fabricate fake grammar translation
    raw_dec = isl_sentence_decoder.decode(["WATER", "UNCERTAIN", "BOOK"])
    assert raw_dec.gloss_sequence == ["WATER", "BOOK"]
    assert raw_dec.grammar_matched is False
    assert raw_dec.sentence == "ISL Gloss: Water · Book."

    # Long pause (>= SEQUENCE_SENTENCE_PAUSE_FRAMES frames) auto-completes accumulated sentence for Conversation Stream
    pause_res = None
    for _ in range(sequence_service.pause_complete_threshold):
        pause_res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid))
    assert pause_res is not None
    assert pause_res.sentence_completed is True
    assert pause_res.completed_sentence == "Namaste, please help me."
    assert pause_res.completed_gloss_sequence == ["NAMASTE", "HELP"]
    assert pause_res.gloss_sequence == []
    sequence_service.clear_session(sid)


def test_mock_vs_real_engine_separation():
    status = sign_service.get_status()
    assert status.engine_mode in ["heuristic_geometric", "sklearn_random_forest"]
    assert status.supports_two_hands is True
    assert status.feature_dim == 128

    sign_service.set_engine_mode("mock")
    assert sign_service.get_status().engine_mode == "mock"
    sign_service.set_engine_mode("heuristic_geometric")
    assert sign_service.get_status().engine_mode == "heuristic_geometric"


# =====================================================================
# API INTEGRATION TESTS VIA FASTAPI TESTCLIENT
# =====================================================================

def test_api_predict_sign_two_hand_and_low_confidence():
    left_n, right_n = make_two_hand_namaste()
    res = client.post("/api/predict-sign", json={"left_hand": left_n, "right_hand": right_n})
    assert res.status_code == 200
    data = res.json()
    assert data["sign"] == "Namaste"
    assert data["left_hand_detected"] is True
    assert data["right_hand_detected"] is True
    assert data["num_hands"] == 2

    res_bad = client.post("/api/predict-sign", json={"landmarks": make_unknown_ambiguous_hand()})
    assert res_bad.status_code == 200
    assert res_bad.json()["message"] == "Low confidence. Please retry."


def test_api_predict_sequence_and_clear():
    sid = "pytest_api_seq"
    client.post(f"/api/sign-recognition/session/{sid}/clear")

    left_d, right_d = make_two_hand_doctor()
    frames = [
        {"left_hand": left_d, "right_hand": right_d},
        {"left_hand": left_d, "right_hand": right_d},
        {"left_hand": left_d, "right_hand": right_d},
        {},
        {},
        {"right_hand": make_thumbs_up_fist()},
        {"right_hand": make_thumbs_up_fist()},
        {"right_hand": make_thumbs_up_fist()},
    ]
    res = client.post("/api/predict-sequence", json={"session_id": sid, "frames": frames})
    assert res.status_code == 200
    data = res.json()
    assert data["gloss_sequence"] == ["DOCTOR", "HELP"]
    assert data["sentence"] == "Please call a doctor for help."
    assert data["grammar_matched"] is True

    fin = client.post(f"/api/sign-recognition/session/{sid}/finalize")
    assert fin.status_code == 200
    fdata = fin.json()
    assert fdata["finalized"] is True
    assert fdata["sentence"] == "Please call a doctor for help."

    clr = client.post(f"/api/sign-recognition/session/{sid}/clear")
    assert clr.status_code == 200 and clr.json()["cleared"] is True


def test_api_status_and_vocabulary_endpoints():
    res = client.get("/api/sign-recognition/status")
    assert res.status_code == 200
    data = res.json()
    assert data["confidence_threshold"] == 0.70
    assert data["supports_two_hands"] is True
    assert data["feature_dim"] == 128

    vocab_res = client.get("/api/sign-recognition/vocabulary")
    assert vocab_res.status_code == 200
    vdata = vocab_res.json()
    assert vdata["count"] == len(ISL_VOCABULARY)
    assert "Namaste" in vdata["vocabulary"]
    assert "Hospital" in vdata["vocabulary"]
