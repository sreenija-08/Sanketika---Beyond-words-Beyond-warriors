"""Tests for the ISL alphabet/digit engine (ISLAN-trained) and the orientation normalisation it depends on."""
import math
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.alphabet_service import alphabet_service
from app.utils.orientation import LIVE_ASPECT, upright_hands

client = TestClient(app)
ISLAN_NPZ = r"E:\sanketika\data\islan\islan_landmarks.npz"


def synthetic_hand(cx=0.5, cy=0.7, spread=0.05, length=0.06):
    """A plausible upright open hand: wrist at the bottom, five fingers of 4 joints pointing up (normalised image coordinates)."""
    pts = [{"x": cx, "y": cy, "z": 0.0}]
    for f in range(5):
        bx = cx + (f - 2) * spread
        for j in range(4):
            pts.append({"x": bx + (f - 2) * 0.004 * j, "y": cy - 0.08 - j * length, "z": -0.01 * j})
    return pts


def rotate(hand, deg, aspect=LIVE_ASPECT, about=(0.5, 0.5)):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    out = []
    for p in hand:
        x, y = (p["x"] - about[0]) * aspect, p["y"] - about[1]
        out.append({"x": (c * x - s * y) / aspect + about[0], "y": (s * x + c * y) + about[1], "z": p["z"]})
    return out


def test_upright_is_rotation_invariant():
    base = synthetic_hand()
    ref_l, ref_r = upright_hands(None, base)
    assert ref_l is None
    for deg in (35, 90, 180, 270, -120):
        _, got = upright_hands(None, rotate(base, deg))
        a = np.array([[p["x"], p["y"]] for p in ref_r]); b = np.array([[p["x"], p["y"]] for p in got])
        a -= a[0]; b -= b[0]                                     # compare shape relative to the wrist
        assert np.allclose(a, b, atol=1e-6), f"rotation {deg} changed the canonical hand"


def test_upright_handles_empty_and_non_square_photos():
    assert upright_hands(None, None) == (None, None)
    portrait = synthetic_hand()
    l, r = upright_hands(None, portrait, aspect=3456 / 4608)
    assert r is not None and len(r) == 21 and all(math.isfinite(p["x"]) and math.isfinite(p["y"]) for p in r)


def test_status_reports_alphabet_model():
    body = client.get("/api/sign-recognition/status").json()
    assert body["alphabet_model_loaded"] is True
    assert len(body["alphabet_vocabulary"]) == 36
    assert {"A", "Z", "1", "10"} <= set(body["alphabet_vocabulary"])


def test_predict_alphabet_no_hand_and_contract():
    res = client.post("/api/predict-alphabet", json={})
    assert res.status_code == 200 and res.json()["status"] == "no_hand"
    body = client.post("/api/predict-alphabet", json={"right_hand": synthetic_hand()}).json()
    assert body["status"] in ("recognized", "low_confidence")
    assert len(body["top"]) == 3 and body["top"][0]["sign"] == body["sign"]
    assert 0.0 <= body["confidence"] <= 1.0 and body["right_hand_detected"] and not body["left_hand_detected"]
    assert body["top"][0]["confidence"] >= body["top"][1]["confidence"] >= body["top"][2]["confidence"]
    assert (body["status"] == "recognized") == (body["confidence"] >= body["threshold"])


def test_predict_alphabet_is_orientation_invariant_through_the_api():
    base = synthetic_hand()
    ref = client.post("/api/predict-alphabet", json={"right_hand": base}).json()
    for deg in (90, 180, -90):
        got = client.post("/api/predict-alphabet", json={"right_hand": rotate(base, deg)}).json()
        assert got["sign"] == ref["sign"] and abs(got["confidence"] - ref["confidence"]) < 0.02


def test_predict_alphabet_frame_rejects_undecodable_image():
    res = client.post("/api/predict-alphabet-frame", json={"image_base64": "not-an-image"})
    assert res.status_code == 200 and res.json()["status"] in ("unable_to_recognize", "no_hand")


@pytest.mark.skipif(not os.path.exists(ISLAN_NPZ), reason="ISLAN landmark file not available on this machine")
def test_inference_path_reproduces_training_pipeline():
    """The service must compute the same features as the training script. In-sample images are used on purpose: the model was fit on them, so a
    pipeline mismatch (the failure this guards against) would show up as near-chance agreement. This is NOT an accuracy estimate."""
    d = np.load(ISLAN_NPZ)
    idx = np.where(d["present"].any(1))[0][::10][:30]
    hit = 0
    for i in idx:
        lm, pr = d["landmarks"][i], d["present"][i]
        hands = [[{"x": float(q[0]), "y": float(q[1]), "z": float(q[2])} for q in lm[s]] if pr[s] else None for s in (0, 1)]
        h, w = d["img_hw"][i]
        res = alphabet_service.predict(hands[0], hands[1], aspect=float(w) / float(h))
        hit += int(res["sign"] == str(d["label"][i]))
    assert hit / len(idx) >= 0.85, f"only {hit}/{len(idx)} in-sample images reproduced: feature pipeline mismatch"
