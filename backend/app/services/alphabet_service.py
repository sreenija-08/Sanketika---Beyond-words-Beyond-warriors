"""ISL alphabet + digit (A-Z, 1-10) recogniser, trained on ISLAN landmarks (see scripts/train_islan_alphabet.py and models/isl_alphabet_model_metrics.json).

It is a separate, additive engine: the existing word/phrase engines (geometric, INCLUDE GRU) are not changed. Landmarks are rotated upright (app/utils/orientation.py) and turned
into the same 128-D two-hand feature as everywhere else before the stored scikit-learn model scores them. Held-out-signer accuracy of the shipped model is in its metrics file;
`confidence` is the model's probability (Platt-scaled SVM), and answers below `threshold` are reported as low confidence instead of being guessed.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.config import settings
from app.core.logging import logger
from app.utils.landmark_extractor import landmark_extractor
from app.utils.orientation import LIVE_ASPECT, upright_hands

try:
    import joblib
except Exception:   # pragma: no cover
    joblib = None


class AlphabetService:
    def __init__(self, model_path: str, threshold: float):
        self.model_path = model_path
        self.threshold = float(threshold)
        self.model = None
        self.classes: List[str] = []
        self.load_warning: Optional[str] = None
        self.metrics: Dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        backend_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        resolved = next((c for c in (os.path.abspath(self.model_path), os.path.join(backend_root, self.model_path)) if os.path.exists(c)), None)
        if resolved is None or joblib is None:
            self.load_warning = f"No alphabet model found at '{self.model_path}'."
            return
        try:
            bundle = joblib.load(resolved)
            if not (isinstance(bundle, dict) and "model" in bundle and bundle.get("classes")):
                raise ValueError("bundle lacks model/classes")
            if int(bundle.get("feature_dim", 0)) != settings.TWO_HAND_FEATURE_DIM:
                raise ValueError(f"feature_dim {bundle.get('feature_dim')} != {settings.TWO_HAND_FEATURE_DIM}")
            if not str(bundle.get("preprocessing_version", "")).endswith("+upright"):
                raise ValueError("bundle was not trained with orientation normalisation")
            self.model, self.classes, self.metrics = bundle["model"], [str(c) for c in bundle["classes"]], bundle.get("metrics") or {}
            self.load_warning = None
            logger.info(f"AlphabetService: loaded {len(self.classes)}-class model from {resolved}")
        except Exception as exc:
            self.model, self.classes = None, []
            self.load_warning = f"Failed to load alphabet model: {exc}"
            logger.warning(f"AlphabetService: {self.load_warning}")

    def is_ready(self) -> bool:
        return self.model is not None

    def predict(self, left_hand, right_hand, aspect: float = LIVE_ASPECT, top_k: int = 3) -> Dict[str, Any]:
        if left_hand is None and right_hand is None:
            return {"status": "no_hand", "message": "No hand detected. Hold your hand clearly in front of the camera."}
        if not self.is_ready():
            return {"status": "model_unavailable", "message": self.load_warning or "Alphabet model not loaded."}
        l, r = upright_hands(left_hand, right_hand, aspect)
        feats = np.asarray(landmark_extractor.normalize_two_hands(l, r, include_presence_mask=True), dtype=np.float32).reshape(1, -1)
        proba = self.model.predict_proba(feats)[0]
        order = np.argsort(proba)[::-1][:top_k]
        cls = [str(c) for c in self.model.classes_]
        names = self.classes if len(self.classes) == len(cls) and all(str(c).isdigit() for c in cls) else cls
        top = [{"sign": names[int(i)], "confidence": round(float(proba[i]), 4)} for i in order]
        best = top[0]
        status = "recognized" if best["confidence"] >= self.threshold else "low_confidence"
        return {"status": status, "sign": best["sign"], "confidence": best["confidence"], "top": top, "threshold": self.threshold,
                "left_hand_detected": left_hand is not None, "right_hand_detected": right_hand is not None,
                "message": None if status == "recognized" else "Low confidence. Hold the sign steady and retry."}


alphabet_service = AlphabetService(settings.ALPHABET_MODEL_PATH, settings.ALPHABET_CONFIDENCE_THRESHOLD)
