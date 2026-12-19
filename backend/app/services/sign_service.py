from abc import ABC, abstractmethod
import math
import os
import time
from typing import Any, Dict, List, Optional, Tuple

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    np = None
    NUMPY_AVAILABLE = False

from app.core.config import settings
from app.core.logging import logger
from app.schemas.sign_recognition import (
    ExtendedSignPredictResponse,
    LowConfidenceResponse,
    PredictFrameRequest,
    PredictSignRequest,
    PredictSignResponse,
    PredictSignSuccessResponse,
    SignModelStatusResponse,
    SignPredictionDetail,
)
from app.utils.landmark_extractor import (
    MEDIAPIPE_AVAILABLE,
    OPENCV_AVAILABLE,
    landmark_extractor,
)

# Optional Scikit-learn and PyTorch support
try:
    import joblib
    import sklearn  # noqa: F401
    SKLEARN_AVAILABLE = True
except ImportError:
    joblib = None
    SKLEARN_AVAILABLE = False
    logger.info("Scikit-learn is not installed. Static ML classifier unavailable.")

try:
    import torch
    from app.ml.temporal_model import ISLTemporalGRU, ISLTemporalLSTM, TEMPORAL_INPUT_DIM
    PYTORCH_AVAILABLE = True
except ImportError:
    torch = None
    ISLTemporalGRU = None
    ISLTemporalLSTM = None
    TEMPORAL_INPUT_DIM = 254
    PYTORCH_AVAILABLE = False
    logger.info("PyTorch is not installed. Temporal sequence neural classifier unavailable.")


# Supported Indian Sign Language (ISL) Vocabulary with Trilingual Support & Handedness Metadata
ISL_VOCABULARY: Dict[str, Dict[str, str]] = {
    "Hello": {
        "gloss": "HELLO / WAVE",
        "translated": "Hello, greetings.",
        "telugu": "నమస్కారం (Namaskaram)",
        "hindi": "नमस्ते (Namaste)",
        "category": "greetings",
        "handedness": "one_hand",
    },
    "Namaste": {
        "gloss": "NAMASTE / GREETINGS",
        "translated": "Namaste, warm greetings.",
        "telugu": "నమస్కారం (Namaskaram)",
        "hindi": "नमस्ते (Namaste)",
        "category": "greetings",
        "handedness": "two_hand",
    },
    "Thank You": {
        "gloss": "THANK_YOU / DHANYAVAAD",
        "translated": "Thank you very much.",
        "telugu": "ధన్యవాదాలు (Dhanyavadalu)",
        "hindi": "धन्यवाद (Dhanyavaad)",
        "category": "greetings",
        "handedness": "one_hand",
    },
    "Help": {
        "gloss": "HELP / MADAD",
        "translated": "I need help or assistance.",
        "telugu": "సహాయం (Sahayam)",
        "hindi": "मदद (Madad)",
        "category": "emergency",
        "handedness": "two_hand_or_one_hand",
    },
    "Doctor": {
        "gloss": "DOCTOR / CHIKITSAK",
        "translated": "I need to see a doctor immediately.",
        "telugu": "వైద్యుడు (Vaidyudu)",
        "hindi": "चिकित्सक / डॉक्टर (Doctor)",
        "category": "healthcare",
        "handedness": "two_hand_or_one_hand",
    },
    "Hospital": {
        "gloss": "HOSPITAL / AASUPATRI",
        "translated": "I need to go to the hospital.",
        "telugu": "ఆసుపత్రి (Aasupatri)",
        "hindi": "अस्पताल (Aspataal)",
        "category": "healthcare",
        "handedness": "two_hand",
    },
    "Water": {
        "gloss": "WATER / PAANI",
        "translated": "Could I please have drinking water?",
        "telugu": "నీరు (Neeru)",
        "hindi": "पानी (Paani)",
        "category": "daily_life",
        "handedness": "one_hand",
    },
    "Yes": {
        "gloss": "YES / HAAN",
        "translated": "Yes, I agree.",
        "telugu": "అవును (Avunu)",
        "hindi": "हाँ (Haan)",
        "category": "conversation",
        "handedness": "one_hand",
    },
    "No": {
        "gloss": "NO / NAHI",
        "translated": "No, I disagree.",
        "telugu": "కాదు / వద్దు (Kaadu)",
        "hindi": "नहीं (Nahi)",
        "category": "conversation",
        "handedness": "one_hand",
    },
    "Price": {
        "gloss": "PRICE / KEEMAT",
        "translated": "How much does this item cost?",
        "telugu": "వెల / ధర (Dhara)",
        "hindi": "कीमत / मूल्य (Keemat)",
        "category": "shopping",
        "handedness": "one_hand",
    },
    "Book": {
        "gloss": "BOOK / READ",
        "translated": "Book or study material.",
        "telugu": "పుస్తకం (Pustakam)",
        "hindi": "किताब (Kitaab)",
        "category": "education",
        "handedness": "two_hand",
    },
    "Police": {
        "gloss": "POLICE / POLICE_CALL",
        "translated": "Please call the police immediately.",
        "telugu": "పోలీస్ (Police)",
        "hindi": "पुलिस (Police)",
        "category": "emergency",
        "handedness": "one_hand",
    },
}


# =====================================================================
# 1. BASE CLASSIFIER INTERFACE
# =====================================================================

class BaseSignClassifier(ABC):
    """Abstract base class for static one-hand and two-hand ISL classifiers."""

    @abstractmethod
    def predict(
        self,
        normalized_features: Any,
        left_hand: Optional[List[Dict[str, float]]] = None,
        right_hand: Optional[List[Dict[str, float]]] = None,
    ) -> Tuple[str, float, str]:
        """Returns (sign_name, confidence_score, engine_mode_str)."""
        pass

    @abstractmethod
    def is_ready(self) -> bool:
        pass

    @abstractmethod
    def get_engine_name(self) -> str:
        pass


# =====================================================================
# 2. SCIKIT-LEARN CLASSIFIER (Two-Hand 128-D Bundle with Strict Dim Guard)
# =====================================================================

class SklearnSignClassifier(BaseSignClassifier):
    """
    Inference wrapper for trained Scikit-learn models (.joblib).
    Requires a compatible 128-feature (126 landmarks + 2 presence mask) bundle
    with saved label encoder / classes list.
    Never forces 128 features into a legacy 63-feature model.
    """

    def __init__(self, model_path: str, expected_dim: int = 128):
        self.model_path = model_path
        self.expected_dim = expected_dim
        self.model = None
        self.label_encoder = None
        self.classes: Optional[List[str]] = None
        self.model_feature_dim: Optional[int] = None
        self.load_warning: Optional[str] = None
        self._load()

    @staticmethod
    def _resolve_model_path(model_path: str) -> Optional[str]:
        backend_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        candidates = [
            os.path.abspath(model_path),
            os.path.join(backend_root, model_path),
            os.path.join(backend_root, "models", os.path.basename(model_path)),
            os.path.join(os.getcwd(), model_path),
            os.path.join(os.getcwd(), "backend", model_path),
        ]
        for candidate in candidates:
            if os.path.exists(candidate):
                return candidate
        return None

    def _load(self):
        if not SKLEARN_AVAILABLE or joblib is None:
            self.load_warning = "scikit-learn or joblib not installed."
            return

        resolved = self._resolve_model_path(self.model_path)
        if not resolved:
            self.load_warning = (
                f"No trained two-hand static model found at '{self.model_path}'. "
                "Collect real ISL data via scripts/collect_isl_dataset.py and train via scripts/train_isl_model.py."
            )
            logger.info(f"SklearnSignClassifier: {self.load_warning}")
            return

        try:
            loaded = joblib.load(resolved)
            if isinstance(loaded, dict) and "model" in loaded:
                estimator = loaded["model"]
                feature_dim = int(loaded.get("feature_dim") or getattr(estimator, "n_features_in_", 0))
                classes = loaded.get("classes")
                label_encoder = loaded.get("label_encoder")
            else:
                estimator = loaded
                feature_dim = int(getattr(estimator, "n_features_in_", 0))
                classes = None
                label_encoder = None

            if feature_dim != self.expected_dim:
                self.load_warning = (
                    f"Incompatible model at '{resolved}': expected {self.expected_dim} two-hand features, "
                    f"but artifact expects {feature_dim} features (and/or lacks a two-hand label encoder). "
                    "Ignoring legacy/incompatible model to prevent dimension mismatch."
                )
                logger.warning(f"SklearnSignClassifier: {self.load_warning}")
                self.model = None
                return

            if label_encoder is None and not classes:
                self.load_warning = (
                    f"Model at '{resolved}' lacks saved label_encoder/classes metadata. Ignoring unsafe model."
                )
                logger.warning(f"SklearnSignClassifier: {self.load_warning}")
                self.model = None
                return

            self.model = estimator
            self.model_feature_dim = feature_dim
            self.label_encoder = label_encoder
            self.classes = list(classes) if classes else list(label_encoder.classes_)
            self.load_warning = None
            logger.info(
                f"SklearnSignClassifier: Loaded {feature_dim}-D two-hand model from {resolved} "
                f"with {len(self.classes)} classes."
            )
        except Exception as exc:
            self.load_warning = f"Failed to load sklearn model from {resolved}: {exc}"
            logger.warning(f"SklearnSignClassifier: {self.load_warning}")
            self.model = None

    def is_ready(self) -> bool:
        return self.model is not None and self.model_feature_dim == self.expected_dim

    def get_engine_name(self) -> str:
        return "sklearn_random_forest"

    def predict(
        self,
        normalized_features: Any,
        left_hand: Optional[List[Dict[str, float]]] = None,
        right_hand: Optional[List[Dict[str, float]]] = None,
    ) -> Tuple[str, float, str]:
        if not self.is_ready() or np is None:
            return "Uncertain", 0.0, self.get_engine_name()

        arr = np.asarray(normalized_features, dtype=np.float32).reshape(1, -1)
        if arr.shape[1] != self.model_feature_dim:
            logger.error(
                f"Feature dimension mismatch in SklearnSignClassifier: got {arr.shape[1]}, expected {self.model_feature_dim}"
            )
            return "Uncertain", 0.0, self.get_engine_name()

        if hasattr(self.model, "predict_proba"):
            probs = self.model.predict_proba(arr)[0]
            top_idx = int(np.argmax(probs))
            confidence = float(probs[top_idx])
            if self.label_encoder is not None:
                model_cls = self.model.classes_[top_idx] if hasattr(self.model, "classes_") else top_idx
                sign_name = str(self.label_encoder.inverse_transform([model_cls])[0])
            elif self.classes and top_idx < len(self.classes):
                sign_name = str(self.classes[top_idx])
            else:
                sign_name = "Uncertain"
        else:
            pred = self.model.predict(arr)[0]
            if self.label_encoder is not None:
                sign_name = str(self.label_encoder.inverse_transform([pred])[0])
            elif self.classes and isinstance(pred, (int, np.integer)) and int(pred) < len(self.classes):
                sign_name = str(self.classes[int(pred)])
            else:
                sign_name = str(pred)
            confidence = 0.85

        return sign_name, confidence, self.get_engine_name()


# =====================================================================
# 3. PYTORCH TEMPORAL SEQUENCE CLASSIFIER (BiGRU / BiLSTM)
# =====================================================================

class PyTorchSequenceClassifier:
    """
    Loads trained PyTorch BiGRU or BiLSTM checkpoint for temporal sequences.
    Expects checkpoint dictionary saved by `scripts/train_temporal_isl.py`:
    {
        'model_state_dict': ...,
        'classes': [...],
        'input_dim': 254,
        'hidden_dim': 128,
        'num_layers': 2,
        'arch': 'gru' | 'lstm',
        'metrics': {...}
    }
    """

    def __init__(self, model_path: str):
        self.model_path = model_path
        self.model = None
        self.classes: List[str] = []
        self.input_dim: int = TEMPORAL_INPUT_DIM
        self.arch: str = "gru"
        self.feature_version: str = "v1_shape"     # "v2_shape_motion" = app.ml.motion_features (needs raw landmarks + aspect)
        self.loaded_path: Optional[str] = None
        self.load_warning: Optional[str] = None
        self._load()

    def reload(self, model_path: str) -> bool:
        """Load another checkpoint in place (e.g. the personal model after Teach-mode training). Keeps the old model if the new one fails."""
        old = (self.model_path, self.model, self.classes, self.input_dim, self.arch, self.feature_version, self.loaded_path)
        self.model_path = model_path
        self.model = None
        self._load()
        if not self.is_ready():
            (self.model_path, self.model, self.classes, self.input_dim, self.arch, self.feature_version, self.loaded_path) = old
            return False
        return True

    def _load(self):
        if not PYTORCH_AVAILABLE or torch is None:
            self.load_warning = "PyTorch not installed."
            return

        resolved = SklearnSignClassifier._resolve_model_path(self.model_path)
        if not resolved:
            self.load_warning = (
                f"No trained temporal sequence model found at '{self.model_path}'. "
                "Collect continuous/sequence examples and run scripts/train_temporal_isl.py."
            )
            logger.info(f"PyTorchSequenceClassifier: {self.load_warning}")
            return

        try:
            ckpt = torch.load(resolved, map_location="cpu", weights_only=False)
            if not isinstance(ckpt, dict) or "model_state_dict" not in ckpt or "classes" not in ckpt:
                self.load_warning = f"Sequence checkpoint at '{resolved}' is missing required metadata."
                logger.warning(f"PyTorchSequenceClassifier: {self.load_warning}")
                return

            classes = list(ckpt["classes"])
            input_dim = int(ckpt.get("input_dim", TEMPORAL_INPUT_DIM))
            hidden_dim = int(ckpt.get("hidden_dim", 128))
            num_layers = int(ckpt.get("num_layers", 2))
            arch = ckpt.get("arch", "gru")
            feature_version = str(ckpt.get("features", "v1_shape"))

            if arch == "lstm" and ISLTemporalLSTM is not None:
                net = ISLTemporalLSTM(
                    num_classes=len(classes),
                    input_dim=input_dim,
                    hidden_dim=hidden_dim,
                    num_layers=num_layers,
                )
            elif ISLTemporalGRU is not None:
                net = ISLTemporalGRU(
                    num_classes=len(classes),
                    input_dim=input_dim,
                    hidden_dim=hidden_dim,
                    num_layers=num_layers,
                )
            else:
                return

            net.load_state_dict(ckpt["model_state_dict"])
            net.eval()

            self.model = net
            self.classes = classes
            self.input_dim = input_dim
            self.arch = arch
            self.feature_version = feature_version
            self.loaded_path = str(resolved)
            self.load_warning = None
            logger.info(
                f"PyTorchSequenceClassifier: Loaded {arch.upper()} model ({input_dim}-D) from {resolved} "
                f"with classes {classes}"
            )
        except Exception as exc:
            self.load_warning = f"Could not load PyTorch sequence model from {resolved}: {exc}"
            logger.warning(f"PyTorchSequenceClassifier: {self.load_warning}")
            self.model = None

    def is_ready(self) -> bool:
        return self.model is not None and len(self.classes) > 0

    def get_engine_name(self) -> str:
        return f"pytorch_{self.arch}"

    def predict_sequence(self, seq_features: Any) -> Tuple[str, float, str]:
        if not self.is_ready() or torch is None or np is None:
            return "Uncertain", 0.0, self.get_engine_name()

        arr = np.asarray(seq_features, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[1] != self.input_dim:
            logger.error(
                f"Sequence input dimension mismatch: got {arr.shape}, expected (*, {self.input_dim})"
            )
            return "Uncertain", 0.0, self.get_engine_name()

        with torch.no_grad():
            tensor = torch.from_numpy(arr).unsqueeze(0)  # (1, T, D)
            logits = self.model(tensor)
            probs = torch.softmax(logits, dim=1).squeeze(0).numpy()
            top_idx = int(np.argmax(probs))
            confidence = float(probs[top_idx])
            sign_name = self.classes[top_idx]
        return sign_name, confidence, self.get_engine_name()

    def predict_top_k(self, seq_features: Any, k: int = 3) -> List[Tuple[str, float]]:
        """Top-k (word, probability) for one (T, input_dim) sequence. Empty list if the model is not ready or the input is malformed."""
        if not self.is_ready() or torch is None or np is None:
            return []
        arr = np.asarray(seq_features, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[1] != self.input_dim:
            return []
        with torch.no_grad():
            probs = torch.softmax(self.model(torch.from_numpy(arr).unsqueeze(0)), dim=1).squeeze(0).numpy()
        order = np.argsort(-probs)[:k]
        return [(str(self.classes[i]), float(probs[i])) for i in order]


# =====================================================================
# 4. SCALE-INVARIANT TWO-HAND GEOMETRIC CLASSIFIER (NO HELLO BIAS)
# =====================================================================

class TwoHandGeometricClassifier(BaseSignClassifier):
    """
    Scale-invariant two-hand & one-hand ISL geometric joint classifier.
    All distances are normalized by palm_scale = dist(wrist, middle_mcp),
    making classification invariant to camera distance and hand size.

    Distinctly handles:
    - Two-hand signs: Namaste, Help (two-hand), Doctor (pulse), Hospital (roof), Book
    - One-hand signs: Hello (wide open spread), Thank You (flat closed fingers),
                      Water ('W'), Help (thumbs up), Yes (closed fist),
                      Doctor (pulse fingers together), No (V-split / point), Price (pinch)
    - Returns 'Uncertain' (< 0.70) for any ambiguous/unsupported posture.
    """

    def is_ready(self) -> bool:
        return True

    def get_engine_name(self) -> str:
        return "heuristic_geometric"

    @staticmethod
    def _dist(p1: Dict[str, float], p2: Dict[str, float]) -> float:
        return math.sqrt(
            (float(p1.get("x", 0.0)) - float(p2.get("x", 0.0))) ** 2
            + (float(p1.get("y", 0.0)) - float(p2.get("y", 0.0))) ** 2
            + (float(p1.get("z", 0.0)) - float(p2.get("z", 0.0))) ** 2
        )

    @classmethod
    def _analyze_single_hand(cls, pts: Optional[List[Dict[str, float]]]) -> Optional[Dict[str, Any]]:
        if not pts or len(pts) < 21:
            return None

        non_zero = sum(
            1 for p in pts[:21] if abs(float(p.get("x", 0.0))) > 1e-5 or abs(float(p.get("y", 0.0))) > 1e-5
        )
        if non_zero < 15:
            return None

        wrist = pts[0]
        thumb_tip, thumb_ip, thumb_mcp = pts[4], pts[3], pts[2]
        index_tip, index_pip, index_mcp = pts[8], pts[6], pts[5]
        middle_tip, middle_pip, middle_mcp = pts[12], pts[10], pts[9]
        ring_tip, ring_pip, ring_mcp = pts[16], pts[14], pts[13]
        pinky_tip, pinky_pip, pinky_mcp = pts[20], pts[18], pts[17]

        palm_scale = max(cls._dist(wrist, middle_mcp), 1e-4)
        palm_width = cls._dist(index_mcp, pinky_mcp)
        if palm_width / palm_scale < 0.22:
            return None

        # Reject degenerate/collinear hand shapes where knuckle axis is parallel to wrist-middle axis
        vx1 = float(middle_mcp.get("x", 0.0)) - float(wrist.get("x", 0.0))
        vy1 = float(middle_mcp.get("y", 0.0)) - float(wrist.get("y", 0.0))
        vx2 = float(pinky_mcp.get("x", 0.0)) - float(index_mcp.get("x", 0.0))
        vy2 = float(pinky_mcp.get("y", 0.0)) - float(index_mcp.get("y", 0.0))
        norm_prod = max(math.hypot(vx1, vy1) * math.hypot(vx2, vy2), 1e-6)
        palm_cross_sin = abs(vx1 * vy2 - vy1 * vx2) / norm_prod
        if palm_cross_sin < 0.25:
            return None

        def finger_state(mcp: Dict[str, float], pip: Dict[str, float], tip: Dict[str, float]) -> Tuple[bool, bool]:
            wrist_tip = cls._dist(wrist, tip)
            wrist_pip = max(cls._dist(wrist, pip), 1e-4)
            ratio = wrist_tip / wrist_pip
            mcp_tip = cls._dist(mcp, tip) / palm_scale
            extended = ratio > 1.13 and mcp_tip > 0.55
            curled = ratio < 1.06 or mcp_tip < 0.48
            return extended, curled

        index_ext, index_curled = finger_state(index_mcp, index_pip, index_tip)
        middle_ext, middle_curled = finger_state(middle_mcp, middle_pip, middle_tip)
        ring_ext, ring_curled = finger_state(ring_mcp, ring_pip, ring_tip)
        pinky_ext, pinky_curled = finger_state(pinky_mcp, pinky_pip, pinky_tip)

        # Scale-invariant thumb geometry
        thumb_to_index_mcp = cls._dist(thumb_tip, index_mcp) / palm_scale
        thumb_to_pinky_mcp = cls._dist(thumb_tip, pinky_mcp) / palm_scale
        thumb_ext = thumb_to_index_mcp > 0.55 and thumb_to_pinky_mcp > 0.90
        thumb_up = thumb_ext and (float(thumb_tip.get("y", 0.0)) < float(thumb_mcp.get("y", 0.0)) - 0.12 * palm_scale)
        thumb_index_pinch = (cls._dist(thumb_tip, index_tip) / palm_scale) < 0.42

        spread_ratio = cls._dist(index_tip, pinky_tip) / palm_scale
        index_middle_gap = cls._dist(index_tip, middle_tip) / palm_scale
        upright = float(middle_tip.get("y", 0.0)) < float(wrist.get("y", 0.0))

        palm_center = {
            "x": (float(wrist.get("x", 0.0)) + float(middle_mcp.get("x", 0.0))) * 0.5,
            "y": (float(wrist.get("y", 0.0)) + float(middle_mcp.get("y", 0.0))) * 0.5,
            "z": (float(wrist.get("z", 0.0)) + float(middle_mcp.get("z", 0.0))) * 0.5,
        }

        ext_count = int(index_ext) + int(middle_ext) + int(ring_ext) + int(pinky_ext)
        curled_count = int(index_curled) + int(middle_curled) + int(ring_curled) + int(pinky_curled)

        return {
            "pts": pts,
            "wrist": wrist,
            "palm_center": palm_center,
            "palm_scale": palm_scale,
            "index_ext": index_ext,
            "middle_ext": middle_ext,
            "ring_ext": ring_ext,
            "pinky_ext": pinky_ext,
            "index_curled": index_curled,
            "middle_curled": middle_curled,
            "ring_curled": ring_curled,
            "pinky_curled": pinky_curled,
            "thumb_ext": thumb_ext,
            "thumb_up": thumb_up,
            "thumb_index_pinch": thumb_index_pinch,
            "spread_ratio": spread_ratio,
            "index_middle_gap": index_middle_gap,
            "upright": upright,
            "ext_count": ext_count,
            "curled_count": curled_count,
        }

    def _classify_single_hand_info(self, h: Dict[str, Any]) -> Tuple[str, float]:
        index_ext = h["index_ext"]
        middle_ext = h["middle_ext"]
        ring_ext = h["ring_ext"]
        pinky_ext = h["pinky_ext"]
        ext_count = h["ext_count"]
        curled_count = h["curled_count"]
        thumb_ext = h["thumb_ext"]
        thumb_up = h["thumb_up"]
        spread = h["spread_ratio"]
        im_gap = h["index_middle_gap"]

        # 1. All 4 fingers clearly extended -> distinguish wide open "Hello" vs flat closed-finger "Thank You"
        if index_ext and middle_ext and ring_ext and pinky_ext:
            if spread >= 0.53 and thumb_ext:
                return "Hello", 0.93 if spread >= 0.62 else 0.89
            if spread < 0.53:
                return "Thank You", 0.88
            # Fingers extended wide but thumb folded across palm -> mild ambiguity vs Hello
            return "Hello", 0.84

        # 2. "Water" -> 'W' handshape: Index, Middle, Ring extended; Pinky curled
        if index_ext and middle_ext and ring_ext and h["pinky_curled"]:
            return "Water", 0.91

        # 3. "Help" (1-hand fallback) -> Closed fist with thumb upright
        if curled_count == 4 and thumb_up:
            return "Help", 0.90

        # 4. "Yes" -> Closed fist with thumb tucked
        if curled_count == 4 and not thumb_ext and not h["thumb_index_pinch"]:
            return "Yes", 0.89

        # 5. "Price" -> Thumb-index pinch/rubbing while other 3 fingers curled
        if h["middle_curled"] and h["ring_curled"] and h["pinky_curled"] and h["thumb_index_pinch"]:
            return "Price", 0.86

        # 6. "Doctor" vs "No" -> Index + Middle extended, Ring + Pinky curled
        if index_ext and middle_ext and h["ring_curled"] and h["pinky_curled"]:
            if im_gap < 0.42:
                return "Doctor", 0.88
            return "No", 0.86

        # 7. "No" -> Single index finger extended (pointing/wagging)
        if index_ext and h["middle_curled"] and h["ring_curled"] and h["pinky_curled"] and not thumb_ext:
            return "No", 0.87

        # Anything else (half-bent noise, ambiguous shapes) -> strictly Uncertain
        return "Uncertain", 0.52

    def _classify_two_hands(self, left: Dict[str, Any], right: Dict[str, Any]) -> Tuple[str, float]:
        mean_palm = max(0.5 * (left["palm_scale"] + right["palm_scale"]), 1e-4)
        wrist_dist = self._dist(left["wrist"], right["wrist"]) / mean_palm
        middle_tips_dist = self._dist(left["pts"][12], right["pts"][12]) / mean_palm
        index_tips_dist = self._dist(left["pts"][8], right["pts"][8]) / mean_palm
        pinky_mcp_dist = self._dist(left["pts"][17], right["pts"][17]) / mean_palm
        wrist_y_diff = abs(float(left["wrist"].get("y", 0.0)) - float(right["wrist"].get("y", 0.0))) / mean_palm

        # 1. "Namaste" (Two-Hand Prayer Greeting): both palms open & upright, wrists & fingertips close
        if (
            left["ext_count"] >= 4
            and right["ext_count"] >= 4
            and left["upright"]
            and right["upright"]
            and wrist_dist < 1.5
            and middle_tips_dist < 1.15
            and index_tips_dist < 1.15
        ):
            return "Namaste", 0.94

        # 2. "Hospital" (Two-Hand Roof / Peak): both flat hands angled inward so top fingertips meet while wrists are wide
        if (
            left["ext_count"] >= 4
            and right["ext_count"] >= 4
            and middle_tips_dist < 0.95
            and wrist_dist >= 1.5
        ):
            return "Hospital", 0.91

        # 3. "Help" (ISL Two-Hand Support): one flat open palm + one fist with thumb up positioned near palm
        for base, top in ((left, right), (right, left)):
            if base["ext_count"] >= 4 and top["curled_count"] == 4 and (top["thumb_up"] or top["thumb_ext"]):
                fist_to_palm = self._dist(top["wrist"], base["palm_center"]) / mean_palm
                if fist_to_palm < 2.6:
                    return "Help", 0.93

        # 4. "Doctor" (ISL Two-Hand Pulse Check): index+middle extended of one hand near wrist of other hand
        for dom, non_dom in ((right, left), (left, right)):
            if dom["index_ext"] and dom["middle_ext"] and dom["ring_curled"] and dom["pinky_curled"]:
                pulse_dist = min(
                    self._dist(dom["pts"][8], non_dom["wrist"]),
                    self._dist(dom["pts"][12], non_dom["wrist"]),
                ) / mean_palm
                if pulse_dist < 1.5:
                    return "Doctor", 0.92

        # 5. "Book" (Two-Hand Open Palms Side-by-Side): both open hands horizontal/parallel, pinkies close
        if (
            left["ext_count"] >= 4
            and right["ext_count"] >= 4
            and wrist_y_diff < 0.75
            and pinky_mcp_dist < 1.25
            and 0.8 <= wrist_dist <= 2.8
            and middle_tips_dist >= 0.95
        ):
            return "Book", 0.89

        # If both hands are visible without forming a recognized two-hand compound sign,
        # evaluate whether one hand is active and clear while the other is relaxed/idle
        l_sign, l_conf = self._classify_single_hand_info(left)
        r_sign, r_conf = self._classify_single_hand_info(right)

        if l_sign != "Uncertain" and r_sign == "Uncertain":
            return l_sign, round(l_conf * 0.96, 2)
        if r_sign != "Uncertain" and l_sign == "Uncertain":
            return r_sign, round(r_conf * 0.96, 2)
        if l_sign != "Uncertain" and l_sign == r_sign:
            return l_sign, max(l_conf, r_conf)

        return "Uncertain", 0.54

    def predict(
        self,
        normalized_features: Any,
        left_hand: Optional[List[Dict[str, float]]] = None,
        right_hand: Optional[List[Dict[str, float]]] = None,
    ) -> Tuple[str, float, str]:
        l_info = self._analyze_single_hand(left_hand)
        r_info = self._analyze_single_hand(right_hand)

        if l_info is None and r_info is None:
            return "Uncertain", 0.0, self.get_engine_name()

        if l_info is not None and r_info is not None:
            sign, conf = self._classify_two_hands(l_info, r_info)
            return sign, conf, self.get_engine_name()

        active = l_info if l_info is not None else r_info
        sign, conf = self._classify_single_hand_info(active)
        return sign, conf, self.get_engine_name()


# Alias preserving legacy symbol name
HeuristicSignClassifier = TwoHandGeometricClassifier


# =====================================================================
# 5. MOCK CLASSIFIER (EXPLICIT TESTING MODE ONLY)
# =====================================================================

class MockSignClassifier(BaseSignClassifier):
    def __init__(self, default_sign: str = "Hello", default_confidence: float = 0.92):
        self.default_sign = default_sign
        self.default_confidence = default_confidence

    def is_ready(self) -> bool:
        return True

    def get_engine_name(self) -> str:
        return "mock"

    def predict(
        self,
        normalized_features: Any,
        left_hand: Optional[List[Dict[str, float]]] = None,
        right_hand: Optional[List[Dict[str, float]]] = None,
    ) -> Tuple[str, float, str]:
        if not left_hand and not right_hand:
            return "Uncertain", 0.0, self.get_engine_name()
        return self.default_sign, self.default_confidence, self.get_engine_name()


# =====================================================================
# 6. SIGN RECOGNITION SERVICE (COORDINATOR)
# =====================================================================

class SignRecognitionService:
    """
    Core two-hand ISL sign recognition coordinator:
    - Extracts Left & Right hands (21 3D landmarks each -> 128-D feature vector)
    - Enforces model dimension compatibility (never sends 128-D to a 63-D model)
    - Strictly enforces confidence >= 0.70 and distinguishes No Hand vs Low Confidence
    """

    def __init__(self):
        self.sklearn_classifier = SklearnSignClassifier(
            settings.SIGN_MODEL_PATH, expected_dim=settings.TWO_HAND_FEATURE_DIM
        )
        self.pytorch_classifier = PyTorchSequenceClassifier(settings.PYTORCH_SEQUENCE_MODEL_PATH)
        self.heuristic_classifier = TwoHandGeometricClassifier()
        self.mock_classifier = MockSignClassifier()

        if self.sklearn_classifier.is_ready():
            self.active_classifier: BaseSignClassifier = self.sklearn_classifier
        else:
            self.active_classifier: BaseSignClassifier = self.heuristic_classifier

        logger.info(
            f"SignRecognitionService initialized. Active static engine: {self.active_classifier.get_engine_name()}, "
            f"Sequence model loaded: {self.pytorch_classifier.is_ready()}"
        )

    def set_engine_mode(self, mode: str):
        if mode == "sklearn_random_forest":
            if self.sklearn_classifier.is_ready():
                self.active_classifier = self.sklearn_classifier
            else:
                logger.warning("Cannot switch to sklearn_random_forest: no compatible 128-D model loaded.")
                self.active_classifier = self.heuristic_classifier
        elif mode == "mock":
            self.active_classifier = self.mock_classifier
        else:
            self.active_classifier = self.heuristic_classifier
        logger.info(f"SignRecognitionService engine mode set to: {self.active_classifier.get_engine_name()}")

    @staticmethod
    def _coerce_hand_list(hand_input: Any) -> Optional[List[Dict[str, float]]]:
        if not hand_input or not isinstance(hand_input, list):
            return None

        first = hand_input[0]
        if isinstance(first, dict):
            pts = [
                {
                    "x": float(item.get("x", 0.0)),
                    "y": float(item.get("y", 0.0)),
                    "z": float(item.get("z", 0.0)),
                }
                for item in hand_input[:21]
            ]
            return pts if len(pts) == 21 else None

        if isinstance(first, (int, float)) and len(hand_input) >= 63:
            pts = []
            for i in range(0, 63, 3):
                pts.append(
                    {
                        "x": float(hand_input[i]),
                        "y": float(hand_input[i + 1]),
                        "z": float(hand_input[i + 2]),
                    }
                )
            return pts
        return None

    @classmethod
    def parse_two_hand_inputs(
        cls,
        landmarks: Any = None,
        left_hand: Any = None,
        right_hand: Any = None,
        hands: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[Optional[List[Dict[str, float]]], Optional[List[Dict[str, float]]], str]:
        """
        Parses all supported input shapes into normalized (left_hand, right_hand, handedness_mode).
        Preserves handedness identity cleanly.
        """
        parsed_left = cls._coerce_hand_list(left_hand)
        parsed_right = cls._coerce_hand_list(right_hand)

        if hands and isinstance(hands, list):
            for entry in hands:
                if not isinstance(entry, dict):
                    continue
                lbl = str(entry.get("handedness", "")).strip().lower()
                pts = cls._coerce_hand_list(entry.get("landmarks"))
                if not pts:
                    continue
                if lbl == "left" and parsed_left is None:
                    parsed_left = pts
                elif lbl == "right" and parsed_right is None:
                    parsed_right = pts
                elif parsed_left is None:
                    parsed_left = pts
                elif parsed_right is None:
                    parsed_right = pts

        if parsed_left is None and parsed_right is None and landmarks:
            if isinstance(landmarks, list) and len(landmarks) > 0:
                first = landmarks[0]
                # Nested two-hand array: [[21 points], [21 points]]
                if isinstance(first, list):
                    valid_hands = [cls._coerce_hand_list(h) for h in landmarks[:2]]
                    valid_hands = [h for h in valid_hands if h is not None]
                    if len(valid_hands) == 2:
                        # Order spatially by wrist x if handedness omitted
                        h0, h1 = valid_hands[0], valid_hands[1]
                        if h0[0]["x"] <= h1[0]["x"]:
                            parsed_left, parsed_right = h0, h1
                        else:
                            parsed_left, parsed_right = h1, h0
                    elif len(valid_hands) == 1:
                        parsed_right = valid_hands[0]
                # Flat 126 or 128 numerical feature array
                elif isinstance(first, (int, float)) and len(landmarks) >= 126:
                    l_present = float(landmarks[126]) > 0.5 if len(landmarks) >= 128 else any(abs(v) > 1e-5 for v in landmarks[:63])
                    r_present = float(landmarks[127]) > 0.5 if len(landmarks) >= 128 else any(abs(v) > 1e-5 for v in landmarks[63:126])
                    if l_present:
                        parsed_left = cls._coerce_hand_list(landmarks[:63])
                    if r_present:
                        parsed_right = cls._coerce_hand_list(landmarks[63:126])
                # Single hand: 21 dicts or 63 floats
                else:
                    single = cls._coerce_hand_list(landmarks)
                    if single is not None:
                        parsed_right = single

        # Filter degenerate all-zero hands
        if parsed_left and not landmark_extractor._validate_hand_points(parsed_left):
            parsed_left = None
        if parsed_right and not landmark_extractor._validate_hand_points(parsed_right):
            parsed_right = None

        if parsed_left is not None and parsed_right is not None:
            mode = "two_hands"
        elif parsed_left is not None:
            mode = "left_only"
        elif parsed_right is not None:
            mode = "right_only"
        else:
            mode = "no_hand"

        return parsed_left, parsed_right, mode

    @staticmethod
    def parse_raw_landmarks(raw_input: Any) -> List[Dict[str, float]]:
        """Backward-compatible helper returning first valid hand."""
        l_hand, r_hand, _ = SignRecognitionService.parse_two_hand_inputs(landmarks=raw_input)
        return l_hand or r_hand or []

    def classify_two_hands(
        self,
        left_hand: Optional[List[Dict[str, float]]],
        right_hand: Optional[List[Dict[str, float]]],
    ) -> Tuple[str, float, str]:
        """Runs the active static classifier (128-D sklearn bundle or two-hand geometric classifier)."""
        if left_hand is None and right_hand is None:
            return "NoHand", 0.0, self.active_classifier.get_engine_name()

        features_128 = landmark_extractor.normalize_two_hands(left_hand, right_hand, include_presence_mask=True)
        sign_label, confidence, engine_mode = self.active_classifier.predict(
            features_128, left_hand=left_hand, right_hand=right_hand
        )

        # If trained sklearn model has low confidence, consult two-hand geometric analyzer for safety
        threshold = settings.SIGN_CONFIDENCE_THRESHOLD
        if (confidence < threshold or sign_label in ("Unknown", "Uncertain")) and (
            self.active_classifier is not self.heuristic_classifier
            and self.active_classifier is not self.mock_classifier
        ):
            h_sign, h_conf, h_engine = self.heuristic_classifier.predict(
                features_128, left_hand=left_hand, right_hand=right_hand
            )
            if h_conf >= threshold and h_sign not in ("Unknown", "Uncertain"):
                return h_sign, h_conf, h_engine

        return sign_label, confidence, engine_mode

    def predict_sign_simple(self, request: PredictSignRequest) -> PredictSignResponse:
        left_hand, right_hand, handedness_mode = self.parse_two_hand_inputs(
            landmarks=request.landmarks,
            left_hand=request.left_hand,
            right_hand=request.right_hand,
            hands=request.hands,
        )

        if left_hand is None and right_hand is None:
            return LowConfidenceResponse(
                message="Low confidence. Please retry.",
                status="no_hand",
                left_hand_detected=False,
                right_hand_detected=False,
            )

        sign_label, confidence, engine_mode = self.classify_two_hands(left_hand, right_hand)
        threshold = settings.SIGN_CONFIDENCE_THRESHOLD

        if confidence < threshold or sign_label in ("Unknown", "Uncertain", "NoHand"):
            return LowConfidenceResponse(
                message="Low confidence. Please retry.",
                status="low_confidence",
                left_hand_detected=left_hand is not None,
                right_hand_detected=right_hand is not None,
            )

        sign_name_formatted = sign_label.title() if sign_label.isupper() else sign_label

        return PredictSignSuccessResponse(
            sign=sign_name_formatted,
            confidence=round(float(confidence), 2),
            left_hand_detected=left_hand is not None,
            right_hand_detected=right_hand is not None,
            num_hands=int(left_hand is not None) + int(right_hand is not None),
            handedness_mode=handedness_mode,
            engine_mode=engine_mode,
        )

    def predict_frame(self, request: PredictFrameRequest) -> PredictSignResponse:
        img = landmark_extractor.decode_base64_image(request.image_base64)
        if img is None:
            return LowConfidenceResponse(
                message="Unable to decode camera frame. Please retry.",
                status="unable_to_recognize",
                left_hand_detected=False,
                right_hand_detected=False,
            )

        extraction = landmark_extractor.extract_two_hands(img)
        if not extraction.detected:
            reason = extraction.error_reason or "no_hand_detected"
            msg = (
                "No hand detected in frame. Hold one or both hands inside the zone."
                if reason == "no_hand_detected"
                else f"Unable to extract hand landmarks ({reason})."
            )
            return LowConfidenceResponse(
                message=msg,
                status="no_hand" if reason == "no_hand_detected" else "unable_to_recognize",
                left_hand_detected=False,
                right_hand_detected=False,
            )

        req_two_hand = PredictSignRequest(
            left_hand=extraction.left_hand,
            right_hand=extraction.right_hand,
        )
        return self.predict_sign_simple(req_two_hand)

    def predict_extended(self, request: PredictSignRequest) -> ExtendedSignPredictResponse:
        start_time = time.time()
        left_hand, right_hand, _ = self.parse_two_hand_inputs(
            landmarks=request.landmarks,
            left_hand=request.left_hand,
            right_hand=request.right_hand,
            hands=request.hands,
        )

        if left_hand is None and right_hand is None:
            latency_ms = (time.time() - start_time) * 1000
            return ExtendedSignPredictResponse(
                success=False,
                top_prediction=SignPredictionDetail(
                    sign_name="No hand detected",
                    confidence=0.0,
                    isl_gloss="NO_HAND",
                    translated_text="No hand landmarks detected. Hold your hand clearly in front of the camera.",
                ),
                engine_mode=self.active_classifier.get_engine_name(),
                left_hand_detected=False,
                right_hand_detected=False,
                fps=round(1000.0 / max(latency_ms, 1.0), 1),
                latency_ms=round(latency_ms, 2),
            )

        sign_key, confidence, engine_mode = self.classify_two_hands(left_hand, right_hand)
        threshold = settings.SIGN_CONFIDENCE_THRESHOLD
        success = confidence >= threshold and sign_key not in ("Unknown", "Uncertain", "NoHand")

        if not success:
            latency_ms = (time.time() - start_time) * 1000
            return ExtendedSignPredictResponse(
                success=False,
                top_prediction=SignPredictionDetail(
                    sign_name="Unable to recognize sign",
                    confidence=round(float(confidence), 4),
                    isl_gloss="UNCERTAIN",
                    translated_text="Low confidence or unsupported hand gesture. Please retry.",
                ),
                engine_mode=engine_mode,
                left_hand_detected=left_hand is not None,
                right_hand_detected=right_hand is not None,
                fps=round(1000.0 / max(latency_ms, 1.0), 1),
                latency_ms=round(latency_ms, 2),
            )

        vocab_info = ISL_VOCABULARY.get(
            sign_key,
            {
                "gloss": sign_key.upper(),
                "translated": sign_key,
            },
        )
        latency_ms = (time.time() - start_time) * 1000

        return ExtendedSignPredictResponse(
            success=True,
            top_prediction=SignPredictionDetail(
                sign_name=sign_key,
                confidence=round(float(confidence), 4),
                isl_gloss=vocab_info["gloss"],
                translated_text=vocab_info["translated"],
            ),
            engine_mode=engine_mode,
            left_hand_detected=left_hand is not None,
            right_hand_detected=right_hand is not None,
            fps=round(1000.0 / max(latency_ms, 1.0), 1),
            latency_ms=round(latency_ms, 2),
        )

    def get_status(self) -> SignModelStatusResponse:
        def _alphabet():
            from app.services.alphabet_service import alphabet_service    # imported lazily: alphabet_service imports this module's siblings
            return alphabet_service
        warnings: List[str] = []
        if self.sklearn_classifier.load_warning:
            warnings.append(self.sklearn_classifier.load_warning)
        if self.pytorch_classifier.load_warning:
            warnings.append(self.pytorch_classifier.load_warning)
        if landmark_extractor.init_error:
            warnings.append(landmark_extractor.init_error)

        return SignModelStatusResponse(
            engine_mode=self.active_classifier.get_engine_name(),
            is_trained_model_loaded=self.sklearn_classifier.is_ready(),
            model_path=settings.SIGN_MODEL_PATH,
            feature_dim=settings.TWO_HAND_FEATURE_DIM,
            supports_two_hands=True,
            sequence_model_loaded=self.pytorch_classifier.is_ready(),
            sequence_engine_mode=(
                self.pytorch_classifier.get_engine_name()
                if self.pytorch_classifier.is_ready()
                else "temporal_smoothed_static"
            ),
            confidence_threshold=settings.SIGN_CONFIDENCE_THRESHOLD,
            supported_vocabulary=list(ISL_VOCABULARY.keys()),
            sequence_vocabulary=list(self.pytorch_classifier.classes) if self.pytorch_classifier.is_ready() else [],
            alphabet_model_loaded=_alphabet().is_ready(),
            alphabet_vocabulary=list(_alphabet().classes),
            mediapipe_available=MEDIAPIPE_AVAILABLE,
            opencv_available=OPENCV_AVAILABLE,
            tensorflow_available=False,
            hand_landmarker_ready=landmark_extractor.is_image_extraction_ready,
            warnings=warnings,
        )


sign_service = SignRecognitionService()
