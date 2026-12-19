"""
Standalone Verification Script for Upgraded Two-Hand & Continuous ISL Sign Recognition.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
from tests.test_sign_recognition import (
    make_curled_fist,
    make_open_palm_right,
    make_thank_you_hand,
    make_two_hand_doctor,
    make_two_hand_help,
    make_two_hand_hospital,
    make_two_hand_namaste,
    make_unknown_ambiguous_hand,
    make_water_hand,
    mirror_hand_x,
)
from app.schemas.sign_recognition import (
    LowConfidenceResponse,
    PredictSequenceRequest,
    PredictSignRequest,
    PredictSignSuccessResponse,
)
from app.services.sequence_service import sequence_service
from app.services.sign_service import sign_service
from app.utils.landmark_extractor import landmark_extractor


def run_tests():
    print("=" * 70)
    print("SANKETIKA UPGRADED TWO-HAND & CONTINUOUS ISL VERIFICATION")
    print("=" * 70)

    # 1. Two-hand normalization shape (128 floats)
    left_n, right_n = make_two_hand_namaste()
    vec_128 = landmark_extractor.normalize_two_hands(left_n, right_n)
    assert vec_128.shape == (128,)
    assert vec_128[126] == 1.0 and vec_128[127] == 1.0
    print("[PASS] 128-D Two-Hand Feature Representation & Presence Mask")

    # 2. Blank frame -> No fake Hello fallback
    blank = np.zeros((240, 320, 3), dtype=np.uint8)
    ext = landmark_extractor.extract_two_hands(blank)
    assert ext.detected is False
    print("[PASS] Blank Image Rejection (No fake Hello landmarks)")

    # 3. Single-hand Left vs Right + multi-class discrimination
    for label, pts in [
        ("Hello", make_open_palm_right()),
        ("Thank You", make_thank_you_hand()),
        ("Water", make_water_hand()),
        ("Yes", make_curled_fist()),
    ]:
        r = sign_service.predict_sign_simple(PredictSignRequest(right_hand=pts))
        assert isinstance(r, PredictSignSuccessResponse) and r.sign == label
    r_left = sign_service.predict_sign_simple(PredictSignRequest(left_hand=mirror_hand_x(make_water_hand())))
    assert isinstance(r_left, PredictSignSuccessResponse) and r_left.sign == "Water" and r_left.left_hand_detected
    print("[PASS] Left-Only, Right-Only & Multi-Class One-Hand Recognition")

    # 4. Two-hand compound ISL signs
    for label, pair in [
        ("Namaste", make_two_hand_namaste()),
        ("Help", make_two_hand_help()),
        ("Doctor", make_two_hand_doctor()),
        ("Hospital", make_two_hand_hospital()),
    ]:
        r = sign_service.predict_sign_simple(PredictSignRequest(left_hand=pair[0], right_hand=pair[1]))
        assert isinstance(r, PredictSignSuccessResponse) and r.sign == label and r.num_hands == 2
    print("[PASS] Two-Hand ISL Recognition (Namaste, Help, Doctor, Hospital)")

    # 5. Unsupported posture rejection
    r_bad = sign_service.predict_sign_simple(PredictSignRequest(landmarks=make_unknown_ambiguous_hand()))
    assert isinstance(r_bad, LowConfidenceResponse)
    print("[PASS] Unsupported Posture Strictly Rejected (< 0.70)")

    # 6. Continuous sequence & ISL grammar decoding
    sid = "script_verify"
    sequence_service.clear_session(sid)
    for _ in range(4):
        sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=left_n, right_hand=right_n))
    for _ in range(2):
        sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid))
    lh, rh = make_two_hand_help()
    for _ in range(4):
        out = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=lh, right_hand=rh))
    assert out.gloss_sequence == ["NAMASTE", "HELP"]
    assert out.sentence == "Namaste, please help me."
    sequence_service.clear_session(sid)
    print("[PASS] Continuous Sequence Smoothing, Deduplication & ISL Sentence Decoding")

    print("\nALL UPGRADED VERIFICATION CHECKS PASSED!")


if __name__ == "__main__":
    run_tests()
