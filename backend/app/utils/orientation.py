"""In-plane orientation normalisation for two-hand landmark sets.

Static-image datasets (e.g. ISLAN) contain photos taken with the phone in any orientation, so the same sign appears rotated by 90 degrees or more.
The app's 128-D feature (LandmarkExtractor.normalize_two_hands) is wrist-centred and scale-normalised but NOT rotation-normalised, so a classifier trained on such
photos fails on signers whose photos have a different orientation (measured: held-out accuracy 2% on an upright-photo signer before this step).

`upright_hands` rotates both hands together, in the image plane, so that the mean wrist -> middle-finger-knuckle direction points up. The rotation is computed in
pixel-proportional space (so non-square photos are not sheared) and the result is returned in the same "normalised 4:3 frame" convention as a webcam frame.
Training and live inference must call this with identical settings; classifiers trained with it carry `preprocessing_version` ending in "+upright".
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

Hand = Sequence[Dict[str, float]]
WRIST, MIDDLE_MCP = 0, 9
LIVE_ASPECT = 4.0 / 3.0          # width / height of a webcam frame


def _vec(hand: Hand, aspect: float) -> Optional[Tuple[float, float]]:
    if not hand or len(hand) != 21:
        return None
    dx = (float(hand[MIDDLE_MCP]["x"]) - float(hand[WRIST]["x"])) * aspect
    dy = float(hand[MIDDLE_MCP]["y"]) - float(hand[WRIST]["y"])
    n = math.hypot(dx, dy)
    return (dx / n, dy / n) if n > 1e-9 else None


def upright_angle(left: Optional[Hand], right: Optional[Hand], aspect: float = LIVE_ASPECT) -> float:
    """Rotation (radians, image coordinates with y pointing down) that makes the mean hand direction point up. 0.0 when no usable hand."""
    vs = [v for v in (_vec(left, aspect), _vec(right, aspect)) if v is not None]
    if not vs:
        return 0.0
    sx, sy = sum(v[0] for v in vs), sum(v[1] for v in vs)
    if math.hypot(sx, sy) < 1e-6:         # hands point in opposite directions: no single "up", leave as is
        return 0.0
    return -math.pi / 2.0 - math.atan2(sy, sx)


def _rotate(hand: Optional[Hand], ang: float, aspect: float) -> Optional[List[Dict[str, float]]]:
    if not hand or len(hand) != 21:
        return None
    c, s = math.cos(ang), math.sin(ang)
    out = []
    for p in hand:
        px, py = float(p["x"]) * aspect, float(p["y"])
        rx, ry = c * px - s * py, s * px + c * py
        out.append({"x": rx / LIVE_ASPECT, "y": ry, "z": float(p.get("z", 0.0))})
    return out


def upright_hands(left: Optional[Hand], right: Optional[Hand], aspect: float = LIVE_ASPECT):
    """Returns (left_upright, right_upright). `aspect` is the source frame's width/height (use the real photo size for datasets, 4:3 for the webcam)."""
    ang = upright_angle(left, right, aspect)
    return _rotate(left, ang, aspect), _rotate(right, ang, aspect)
