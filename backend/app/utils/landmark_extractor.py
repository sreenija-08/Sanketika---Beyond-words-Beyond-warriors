import base64
from dataclasses import dataclass, field
import math
import os
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.logging import logger

# Ensure Keras/TensorFlow imported transitively by MediaPipe Tasks does not fail
# if ~/.keras is inaccessible in restricted environments.
if "KERAS_HOME" not in os.environ:
    _default_keras_json = os.path.join(os.path.expanduser("~"), ".keras", "keras.json")
    try:
        if os.path.exists(_default_keras_json):
            with open(_default_keras_json, "r", encoding="utf-8"):
                pass
    except PermissionError:
        _backend_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        _cache_dir = os.path.join(_backend_root, ".keras_cache")
        os.makedirs(_cache_dir, exist_ok=True)
        os.environ["KERAS_HOME"] = _cache_dir

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    np = None
    NUMPY_AVAILABLE = False
    logger.warning("numpy is not installed. Numerical landmark preprocessing is degraded.")

try:
    import cv2
    OPENCV_AVAILABLE = True
except ImportError:
    cv2 = None
    OPENCV_AVAILABLE = False
    logger.warning("OpenCV (cv2) is not installed. Server-side frame decoding is disabled.")

# Detect MediaPipe Tasks API (mediapipe >= 0.10.30 / 1.x) or legacy solutions API
MEDIAPIPE_AVAILABLE = False
MEDIAPIPE_BACKEND = "none"
mp = None
mp_hands = None
_mp_tasks_vision = None
_mp_tasks_base_options = None

try:
    import mediapipe as mp  # type: ignore

    if hasattr(mp, "solutions") and hasattr(mp.solutions, "hands"):
        mp_hands = mp.solutions.hands
        MEDIAPIPE_AVAILABLE = True
        MEDIAPIPE_BACKEND = "legacy_solutions"
    else:
        from mediapipe.tasks.python import BaseOptions as _BaseOptions
        from mediapipe.tasks.python import vision as _vision

        if hasattr(_vision, "HandLandmarker"):
            _mp_tasks_base_options = _BaseOptions
            _mp_tasks_vision = _vision
            MEDIAPIPE_AVAILABLE = True
            MEDIAPIPE_BACKEND = "tasks_hand_landmarker"
except Exception as exc:
    MEDIAPIPE_AVAILABLE = False
    MEDIAPIPE_BACKEND = "none"
    logger.warning(f"MediaPipe is unavailable ({exc}). Server-side image landmark extraction disabled.")


@dataclass
class HandExtractionResult:
    """Structured two-hand MediaPipe extraction output."""
    detected: bool = False
    left_hand: Optional[List[Dict[str, float]]] = None
    right_hand: Optional[List[Dict[str, float]]] = None
    left_present: bool = False
    right_present: bool = False
    handedness_scores: Dict[str, float] = field(default_factory=dict)
    raw_hands: List[Dict[str, Any]] = field(default_factory=list)
    error_reason: Optional[str] = None

    @property
    def num_hands(self) -> int:
        return int(self.left_present) + int(self.right_present)

    def to_ordered_list(self) -> List[List[Dict[str, float]]]:
        ordered: List[List[Dict[str, float]]] = []
        if self.left_hand:
            ordered.append(self.left_hand)
        if self.right_hand:
            ordered.append(self.right_hand)
        return ordered


def _resolve_model_asset(path_hint: str) -> Optional[str]:
    backend_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates = [
        os.path.abspath(path_hint),
        os.path.join(backend_root, path_hint),
        os.path.join(backend_root, "models", os.path.basename(path_hint)),
        os.path.join(os.getcwd(), path_hint),
        os.path.join(os.getcwd(), "backend", path_hint),
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return None


class LandmarkExtractor:
    """
    Computer Vision utility for decoding camera frames via OpenCV
    and extracting up to 2 hands (21 3D landmarks each) with Left/Right identity
    via MediaPipe.

    NEVER returns fabricated/hardcoded landmarks when detection fails or libraries are missing.
    """

    def __init__(self, static_image_mode: bool = True, max_num_hands: int = 2):
        self.max_num_hands = max_num_hands
        self.static_image_mode = static_image_mode
        self.hands = None
        self.hand_landmarker = None
        self.init_error: Optional[str] = None

        if not MEDIAPIPE_AVAILABLE:
            self.init_error = "mediapipe_unavailable"
            return

        if MEDIAPIPE_BACKEND == "legacy_solutions" and mp_hands is not None:
            try:
                self.hands = mp_hands.Hands(
                    static_image_mode=static_image_mode,
                    max_num_hands=max_num_hands,
                    min_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
            except Exception as exc:
                self.init_error = f"mediapipe_solutions_init_failed: {exc}"
                logger.error(self.init_error)
        elif MEDIAPIPE_BACKEND == "tasks_hand_landmarker" and _mp_tasks_vision is not None:
            asset_path = _resolve_model_asset(settings.HAND_LANDMARKER_MODEL_PATH)
            if not asset_path:
                self.init_error = f"hand_landmarker_task_missing: {settings.HAND_LANDMARKER_MODEL_PATH}"
                logger.warning(
                    f"MediaPipe Tasks model '{settings.HAND_LANDMARKER_MODEL_PATH}' not found. "
                    "Server-side image extraction unavailable until downloaded."
                )
                return
            try:
                options = _mp_tasks_vision.HandLandmarkerOptions(
                    base_options=_mp_tasks_base_options(model_asset_path=asset_path),
                    running_mode=_mp_tasks_vision.RunningMode.IMAGE,
                    num_hands=max_num_hands,
                    min_hand_detection_confidence=0.5,
                    min_hand_presence_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
                self.hand_landmarker = _mp_tasks_vision.HandLandmarker.create_from_options(options)
                logger.info(f"Initialized MediaPipe HandLandmarker (num_hands={max_num_hands}) from {asset_path}")
            except Exception as exc:
                self.init_error = f"hand_landmarker_init_failed: {exc}"
                logger.error(self.init_error)

    @property
    def is_image_extraction_ready(self) -> bool:
        return OPENCV_AVAILABLE and (self.hand_landmarker is not None or self.hands is not None)

    @staticmethod
    def decode_base64_image(base64_str: str) -> Any:
        """Decodes a base64 encoded image string into a BGR OpenCV image array."""
        if not base64_str or not isinstance(base64_str, str):
            logger.warning("decode_base64_image called with empty or non-string payload.")
            return None
        if not OPENCV_AVAILABLE or np is None:
            logger.error("Cannot decode image frame: OpenCV (cv2) or numpy is not installed.")
            return None
        try:
            payload = base64_str.split(",", 1)[1] if "," in base64_str else base64_str
            img_bytes = base64.b64decode(payload, validate=False)
            if not img_bytes:
                logger.warning("Decoded base64 image payload is empty.")
                return None
            nparr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None or img.size == 0:
                logger.warning("cv2.imdecode failed to parse image bytes.")
                return None
            return img
        except Exception as exc:
            logger.error(f"Failed to decode base64 image: {exc}")
            return None

    @staticmethod
    def _assign_handedness_slots(
        detected_entries: List[Tuple[str, float, List[Dict[str, float]]]]
    ) -> Tuple[Optional[List[Dict[str, float]]], Optional[List[Dict[str, float]]], Dict[str, float]]:
        """
        Assigns detected hands cleanly to left_hand and right_hand slots while
        preserving handedness identity and handling edge cases where two hands
        receive identical labels from MediaPipe.
        """
        left_hand: Optional[List[Dict[str, float]]] = None
        right_hand: Optional[List[Dict[str, float]]] = None
        scores: Dict[str, float] = {}

        if not detected_entries:
            return None, None, scores

        # First pass: place distinct labels
        unassigned: List[Tuple[str, float, List[Dict[str, float]]]] = []
        for label, score, points in detected_entries:
            norm_label = (label or "").strip().lower()
            if norm_label == "left" and left_hand is None:
                left_hand = points
                scores["Left"] = round(score, 4)
            elif norm_label == "right" and right_hand is None:
                right_hand = points
                scores["Right"] = round(score, 4)
            else:
                unassigned.append((label, score, points))

        # Second pass: resolve collisions by wrist horizontal position if needed
        for label, score, points in unassigned:
            if left_hand is None and right_hand is None:
                wrist_x = points[0].get("x", 0.5)
                if wrist_x < 0.5:
                    left_hand = points
                    scores["Left"] = round(score, 4)
                else:
                    right_hand = points
                    scores["Right"] = round(score, 4)
            elif left_hand is None:
                left_hand = points
                scores["Left"] = round(score, 4)
                logger.debug(f"Resolved duplicate handedness '{label}' into Left slot.")
            elif right_hand is None:
                right_hand = points
                scores["Right"] = round(score, 4)
                logger.debug(f"Resolved duplicate handedness '{label}' into Right slot.")

        return left_hand, right_hand, scores

    def extract_two_hands(self, image: Any) -> HandExtractionResult:
        """
        Extracts up to 2 hands from a BGR image frame, returning Left and Right
        hand landmarks separately. Never fabricates landmarks on failure.
        """
        if image is None:
            return HandExtractionResult(detected=False, error_reason="invalid_image")

        if not OPENCV_AVAILABLE:
            logger.error("Image extraction skipped: OpenCV is unavailable.")
            return HandExtractionResult(detected=False, error_reason="cv2_unavailable")

        if not MEDIAPIPE_AVAILABLE or (self.hand_landmarker is None and self.hands is None):
            reason = self.init_error or "mediapipe_unavailable"
            logger.error(f"Image extraction skipped: {reason}")
            return HandExtractionResult(detected=False, error_reason=reason)

        try:
            image_rgb = np.ascontiguousarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)) if np is not None else cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            detected_entries: List[Tuple[str, float, List[Dict[str, float]]]] = []

            if self.hand_landmarker is not None and mp is not None:
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=image_rgb)
                result = self.hand_landmarker.detect(mp_image)
                hand_lms_list = result.hand_landmarks or []
                handedness_list = result.handedness or []

                for idx, lm_list in enumerate(hand_lms_list):
                    label = "Right"
                    score = 0.85
                    if idx < len(handedness_list) and handedness_list[idx]:
                        cat = handedness_list[idx][0]
                        label = getattr(cat, "category_name", None) or getattr(cat, "display_name", "Right")
                        score = float(getattr(cat, "score", 0.85))
                    points = [
                        {
                            "x": round(float(lm.x), 5),
                            "y": round(float(lm.y), 5),
                            "z": round(float(lm.z), 5),
                        }
                        for lm in lm_list
                    ]
                    if len(points) == 21:
                        detected_entries.append((label, score, points))

            elif self.hands is not None:
                results = self.hands.process(image_rgb)
                hand_lms_list = results.multi_hand_landmarks or []
                handedness_list = getattr(results, "multi_handedness", None) or []

                for idx, hand_landmarks in enumerate(hand_lms_list):
                    label = "Right"
                    score = 0.85
                    if idx < len(handedness_list) and handedness_list[idx].classification:
                        cls = handedness_list[idx].classification[0]
                        label = getattr(cls, "label", "Right")
                        score = float(getattr(cls, "score", 0.85))
                    points = [
                        {
                            "x": round(float(lm.x), 5),
                            "y": round(float(lm.y), 5),
                            "z": round(float(lm.z), 5),
                        }
                        for lm in hand_landmarks.landmark
                    ]
                    if len(points) == 21:
                        detected_entries.append((label, score, points))

            if not detected_entries:
                return HandExtractionResult(detected=False, error_reason="no_hand_detected")

            left_hand, right_hand, scores = self._assign_handedness_slots(detected_entries)
            raw_hands = [
                {"handedness": lbl, "score": sc, "landmarks": pts}
                for lbl, sc, pts in detected_entries
            ]

            return HandExtractionResult(
                detected=bool(left_hand or right_hand),
                left_hand=left_hand,
                right_hand=right_hand,
                left_present=left_hand is not None,
                right_present=right_hand is not None,
                handedness_scores=scores,
                raw_hands=raw_hands,
                error_reason=None,
            )
        except Exception as exc:
            logger.error(f"Error during MediaPipe two-hand landmark extraction: {exc}")
            return HandExtractionResult(detected=False, error_reason=f"extraction_error: {exc}")

    def extract_from_image(self, image: Any) -> Tuple[List[List[Dict[str, float]]], bool]:
        """
        Backward-compatible wrapper returning (list_of_hands_landmarks, detected_bool).
        Strictly returns ([], False) when no hand is detected or MediaPipe fails.
        """
        res = self.extract_two_hands(image)
        if not res.detected:
            return [], False
        return res.to_ordered_list(), True

    @staticmethod
    def _validate_hand_points(landmarks: Optional[List[Dict[str, float]]]) -> bool:
        if not landmarks or len(landmarks) < 21:
            return False
        non_zero = sum(
            1
            for p in landmarks[:21]
            if isinstance(p, dict) and (abs(float(p.get("x", 0.0))) > 1e-5 or abs(float(p.get("y", 0.0))) > 1e-5)
        )
        return non_zero >= 15

    @staticmethod
    def normalize_landmarks(landmarks: Optional[List[Dict[str, float]]]) -> Any:
        """
        Normalizes 21 3D landmarks of a single hand for translation and scale invariance:
        1. Translates all 21 landmarks relative to wrist (index 0) as origin (0, 0, 0).
        2. Scales by max Euclidean distance from wrist.
        3. Returns 1D float32 array of 63 features (zeros if hand missing/invalid).
        """
        if not landmarks or len(landmarks) < 21:
            return np.zeros(63, dtype=np.float32) if np is not None else [0.0] * 63

        if np is not None:
            coords = np.array(
                [
                    [float(lm.get("x", 0.0)), float(lm.get("y", 0.0)), float(lm.get("z", 0.0))]
                    for lm in landmarks[:21]
                ],
                dtype=np.float32,
            )
            wrist = coords[0]
            relative_coords = coords - wrist
            distances = np.linalg.norm(relative_coords, axis=1)
            max_dist = float(np.max(distances))
            if max_dist > 1e-6:
                relative_coords = relative_coords / max_dist
            return relative_coords.flatten().astype(np.float32)

        pts = landmarks[:21]
        wrist = pts[0]
        wx, wy, wz = float(wrist.get("x", 0.0)), float(wrist.get("y", 0.0)), float(wrist.get("z", 0.0))
        rel = []
        max_dist = 0.0
        for p in pts:
            rx = float(p.get("x", 0.0)) - wx
            ry = float(p.get("y", 0.0)) - wy
            rz = float(p.get("z", 0.0)) - wz
            d = math.sqrt(rx * rx + ry * ry + rz * rz)
            if d > max_dist:
                max_dist = d
            rel.append((rx, ry, rz))

        if max_dist < 1e-6:
            max_dist = 1.0

        flat = []
        for rx, ry, rz in rel:
            flat.extend([rx / max_dist, ry / max_dist, rz / max_dist])
        return flat

    @classmethod
    def normalize_two_hands(
        cls,
        left_hand: Optional[List[Dict[str, float]]],
        right_hand: Optional[List[Dict[str, float]]],
        include_presence_mask: bool = True,
    ) -> Any:
        """
        Builds canonical two-hand feature representation:
        - Indices [0..62]:   Left hand 63 normalized 3D coordinates (zeros if missing)
        - Indices [63..125]: Right hand 63 normalized 3D coordinates (zeros if missing)
        - Indices [126..127] (when include_presence_mask=True): [left_present, right_present] in {0.0, 1.0}

        Total length: 128 features (or 126 when mask excluded).
        """
        left_valid = cls._validate_hand_points(left_hand)
        right_valid = cls._validate_hand_points(right_hand)

        left_feats = cls.normalize_landmarks(left_hand if left_valid else None)
        right_feats = cls.normalize_landmarks(right_hand if right_valid else None)
        mask = [1.0 if left_valid else 0.0, 1.0 if right_valid else 0.0]

        if np is not None:
            parts = [
                np.asarray(left_feats, dtype=np.float32),
                np.asarray(right_feats, dtype=np.float32),
            ]
            if include_presence_mask:
                parts.append(np.asarray(mask, dtype=np.float32))
            return np.concatenate(parts).astype(np.float32)

        combined = list(left_feats) + list(right_feats)
        if include_presence_mask:
            combined.extend(mask)
        return combined


landmark_extractor = LandmarkExtractor()
