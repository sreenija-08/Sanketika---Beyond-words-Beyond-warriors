"""Shape + MOTION features for the word model ("v2"). Shared by training (scripts/train_word_model_v2.py) and the live service, so both compute exactly the same thing.

The v1 features (LandmarkExtractor.normalize_two_hands) keep only each hand's SHAPE: every hand is moved to its wrist and scaled to unit size, so the model
cannot see where a hand is, how it travels, or where the two hands are relative to each other. v2 adds, per frame and per hand (slot order Left, Right):
  p = (wrist - clip centre) / clip hand size      (2 values: where the hand is within the sign, relative to both hands' mean position)
  v = p[t] - p[t-1]                                (2 values: how it moves)
Positions use x scaled by the image aspect (width/height), so the geometry is in square units; dividing by the median hand size makes it independent of
the distance to the camera. Translation-invariant per clip (no body landmarks exist in the data, so absolute body position is not available).

Input to every function: raw landmarks (T, 2, 21, 3) in image coordinates [0..1], present (T, 2) in {0,1}.
"""
from typing import Tuple

import numpy as np

SEQ_LEN = 30
SHAPE_DIM = 128
MOTION_DIM = 8
V2_INPUT_DIM = 2 * (SHAPE_DIM - 2) + 2 + MOTION_DIM   # 254 (v1 temporal) + 8 = 262
FEATURE_VERSION = "v2_shape_motion"


def resample_index(n: int, out: int = SEQ_LEN) -> np.ndarray:
    """Same index rule as scripts/train_include_landmarks.py::resample (n evenly spaced frames, rounded)."""
    return np.linspace(0, max(n - 1, 0), out).round().astype(int)


def shape_features(lm: np.ndarray, present: np.ndarray) -> np.ndarray:
    """Vectorised LandmarkExtractor.normalize_two_hands: (T,2,21,3) -> (T,128). Wrist-relative, divided by the max 3-D wrist distance; zeros if absent."""
    rel = lm - lm[:, :, :1, :]
    d = np.linalg.norm(rel, axis=-1).max(-1)                    # (T,2)
    rel = np.where(d[..., None, None] > 1e-6, rel / np.maximum(d, 1e-6)[..., None, None], rel)
    rel = rel * present[..., None, None]
    T = lm.shape[0]
    return np.concatenate([rel[:, 0].reshape(T, 63), rel[:, 1].reshape(T, 63), present.astype(np.float32)], axis=1).astype(np.float32)


def motion_features(lm: np.ndarray, present: np.ndarray, aspect: float) -> np.ndarray:
    """(T,2,21,3) -> (T,8): per hand [px, py, vx, vy]. Zeros where the hand is absent (velocity needs the hand in both frames)."""
    T = lm.shape[0]
    xy = lm[..., :2].astype(np.float64).copy()
    xy[..., 0] *= float(aspect or 1.0)
    pres = present.astype(bool)
    out = np.zeros((T, 2, 4), np.float32)
    if not pres.any():
        return out.reshape(T, 8)
    wrist = xy[:, :, 0, :]                                       # (T,2,2)
    size = np.linalg.norm(xy - xy[:, :, :1, :], axis=-1).max(-1)  # (T,2)
    S = float(np.median(size[pres])) if pres.any() else 1.0
    S = S if S > 1e-6 else 1.0
    centre = wrist[pres].mean(0)
    p = (wrist - centre) / S
    p = np.clip(p, -6.0, 6.0) * pres[..., None]
    v = np.zeros_like(p)
    both = pres[1:] & pres[:-1]
    v[1:] = (p[1:] - p[:-1]) * both[..., None]
    out[..., :2] = p / 3.0                                       # roughly unit range
    out[..., 2:] = v
    return out.reshape(T, 8).astype(np.float32)


def v1_temporal(shape: np.ndarray) -> np.ndarray:
    """254-D v1 features from 128-D shape frames (same as app.ml.temporal_model.compute_temporal_feature_sequence)."""
    T = shape.shape[0]
    deltas = np.zeros((T, 126), np.float32)
    if T > 1:
        raw = shape[1:, :126] - shape[:-1, :126]
        lb = (shape[1:, 126] > 0.5) & (shape[:-1, 126] > 0.5)
        rb = (shape[1:, 127] > 0.5) & (shape[:-1, 127] > 0.5)
        deltas[1:, :63] = raw[:, :63] * lb[:, None]
        deltas[1:, 63:] = raw[:, 63:] * rb[:, None]
    return np.concatenate([shape, deltas], axis=1).astype(np.float32)


def clip_features_v2(lm: np.ndarray, present: np.ndarray, aspect: float, out_len: int = SEQ_LEN) -> np.ndarray:
    """Whole sign -> (out_len, 262): resample to out_len frames, then v1 shape+shape-velocity (254) + motion (8)."""
    T = lm.shape[0]
    if T == 0:
        return np.zeros((out_len, V2_INPUT_DIM), np.float32)
    idx = resample_index(T, out_len)
    lm_r, pr_r = lm[idx], present[idx]
    return np.concatenate([v1_temporal(shape_features(lm_r, pr_r)), motion_features(lm_r, pr_r, aspect)], axis=1).astype(np.float32)


def hands_to_array(left, right) -> Tuple[np.ndarray, np.ndarray]:
    """Live frame (lists of {x,y,z} or None) -> ((2,21,3), (2,))."""
    lm = np.zeros((2, 21, 3), np.float32); pr = np.zeros(2, np.float32)
    for s, h in enumerate((left, right)):
        if h and len(h) >= 21:
            lm[s] = [[float(p.get("x", 0.0)), float(p.get("y", 0.0)), float(p.get("z", 0.0))] for p in h[:21]]
            pr[s] = 1.0
    return lm, pr


def augment_clip(lm: np.ndarray, pr: np.ndarray, aspect: float, rng) -> Tuple[np.ndarray, np.ndarray, float]:
    """Webcam-like variation of one sign (training only): half frame rate, boundary cuts <=15%, one-hand dropouts, rotation +-8 deg, scale/aspect +-8%, noise."""
    lm = lm.copy(); pr = pr.copy(); T = len(lm)
    if rng.random() < 0.5 and T >= 8:                                  # browser frame rate
        o = int(rng.integers(0, 2)); lm, pr = lm[o::2], pr[o::2]; T = len(lm)
    if T >= 8:                                                          # sign boundary errors
        a = int(rng.integers(0, int(0.15 * T) + 1)); b = int(rng.integers(0, int(0.15 * T) + 1))
        lm, pr = lm[a:T - b], pr[a:T - b]; T = len(lm)
    if T >= 6 and rng.random() < 0.5:                                   # short one-hand dropouts
        k = rng.random(T) < 0.06; s = int(rng.integers(0, 2)); pr[k, s] = 0; lm[k, s] = 0
    ang = np.deg2rad(rng.uniform(-8, 8)); sc = rng.uniform(0.92, 1.08); asp = aspect * rng.uniform(0.92, 1.08)
    xy = lm[..., :2].copy(); xy[..., 0] *= aspect
    c = xy[pr.astype(bool)][:, 0].mean(0) if pr.any() else np.array([0.5 * aspect, 0.5])
    R = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
    xy = (xy - c) @ R.T * sc + c
    xy[..., 0] /= aspect
    lm[..., :2] = xy
    lm += rng.normal(0, 0.002, lm.shape).astype(np.float32)
    lm *= pr[..., None, None]
    return lm, pr, asp
