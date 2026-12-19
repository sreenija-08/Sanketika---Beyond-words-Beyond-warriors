from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, Field


class LandmarkPoint(BaseModel):
    """Single 3D coordinate point from MediaPipe hand tracking."""
    x: float = Field(..., description="Normalized X coordinate [0.0, 1.0]")
    y: float = Field(..., description="Normalized Y coordinate [0.0, 1.0]")
    z: float = Field(0.0, description="Normalized relative depth coordinate Z")
    visibility: Optional[float] = Field(1.0, description="Landmark detection visibility confidence")


class HandLandmarksPayload(BaseModel):
    """Explicit single hand detection payload preserving handedness."""
    handedness: str = Field(..., description="'Left' or 'Right'")
    landmarks: List[Any] = Field(..., description="21 3D hand landmark coordinates")
    score: Optional[float] = Field(1.0, description="Handedness detection confidence")


class PredictSignRequest(BaseModel):
    """
    Request payload supporting single-hand and two-hand MediaPipe landmarks:
    - `landmarks`: 21 dicts [{'x','y','z'}], nested [[hand1], [hand2]], or flat 63/126/128 floats
    - `left_hand` / `right_hand`: Explicit 21-point arrays per hand
    - `hands`: List of {'handedness': 'Left'|'Right', 'landmarks': [...]}
    """
    landmarks: Optional[List[Any]] = Field(
        None,
        description="MediaPipe hand landmark coordinates (single-hand 21 keypoints or two-hand nested/flat)",
    )
    left_hand: Optional[List[Any]] = Field(None, description="Explicit 21 landmarks for the Left hand")
    right_hand: Optional[List[Any]] = Field(None, description="Explicit 21 landmarks for the Right hand")
    hands: Optional[List[Dict[str, Any]]] = Field(None, description="List of detected hands with handedness labels")
    aspect: Optional[float] = Field(
        None, gt=0.2, lt=5.0,
        description="Image width/height the normalised landmarks came from (video.videoWidth / videoHeight). Used by the alphabet/digit recogniser to undo the x/y stretch; 4:3 is assumed when absent.",
    )


class PredictSignSuccessResponse(BaseModel):
    """Success response when confidence >= 0.70."""
    sign: str = Field(..., example="Hello", description="Recognized Indian Sign Language sign name")
    confidence: float = Field(..., example=0.92, description="Prediction confidence score (0.0 - 1.0)")
    left_hand_detected: bool = Field(False, description="Whether Left hand was detected")
    right_hand_detected: bool = Field(False, description="Whether Right hand was detected")
    num_hands: int = Field(0, description="Number of hands used in prediction (1 or 2)")
    handedness_mode: str = Field("single_hand", description="'no_hand', 'left_only', 'right_only', 'two_hands', or 'single_hand'")
    engine_mode: str = Field("heuristic_geometric", description="Classification engine used")


class LowConfidenceResponse(BaseModel):
    """Response returned when no hand is detected or confidence is below threshold (< 0.70)."""
    message: str = Field("Low confidence. Please retry.", description="Clear status or retry prompt")
    status: str = Field("low_confidence", description="'no_hand', 'low_confidence', or 'unable_to_recognize'")
    left_hand_detected: bool = Field(False, description="Whether Left hand was detected")
    right_hand_detected: bool = Field(False, description="Whether Right hand was detected")


# Union response type for POST /predict-sign and POST /predict-frame
PredictSignResponse = Union[PredictSignSuccessResponse, LowConfidenceResponse]


class PredictFrameRequest(BaseModel):
    """Request payload containing a base64 encoded camera frame."""
    image_base64: str = Field(
        ...,
        description="Base64 encoded image frame (JPEG/PNG) from camera",
        example="data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ...",
    )
    scenario_context: Optional[str] = Field("general", description="Scenario context (hospital, retail, travel)")


class SequenceFrameInput(BaseModel):
    """Single camera frame landmark snapshot inside a temporal sequence."""
    landmarks: Optional[List[Any]] = None
    left_hand: Optional[List[Any]] = None
    right_hand: Optional[List[Any]] = None
    hands: Optional[List[Dict[str, Any]]] = None
    timestamp_ms: Optional[float] = None


class PredictSequenceRequest(BaseModel):
    """
    Request payload for continuous ISL temporal recognition.
    Supports either streaming one frame at a time (`session_id` rolling buffer)
    or evaluating a full pre-recorded frame list (`frames`).
    """
    session_id: str = Field("default", description="Client session ID for rolling temporal buffer")
    landmarks: Optional[List[Any]] = None
    left_hand: Optional[List[Any]] = None
    right_hand: Optional[List[Any]] = None
    hands: Optional[List[Dict[str, Any]]] = None
    timestamp_ms: Optional[float] = None
    frames: Optional[List[SequenceFrameInput]] = Field(None, description="Optional batch sequence of frames")
    reset: bool = Field(False, description="Reset rolling buffer and accumulated sentence before processing")
    engine: Optional[Literal["auto", "model", "builtin", "sentence"]] = Field(
        None,
        description="Streaming engine for this session: 'model' = trained sequence model only (never guesses a built-in sign), 'builtin' = the original rule-based built-in "
                    "signs (Hello, Namaste, Help, ...), 'auto'/omitted = server default (SEQUENCE_GEOMETRIC_FALLBACK).",
    )
    aspect: Optional[float] = Field(None, ge=0.2, le=5.0, description="Camera image width/height (x and y of landmarks are fractions of width/height). "
                                                                       "Used by the motion-aware word model; default 4/3.")
    teach_label: Optional[str] = Field(None, max_length=64, description="Teach mode: save the next finished sign as a personal sample of this word "
                                                                         "(no word is emitted). Must be a word of the loaded word model.")


class PredictSequenceResponse(BaseModel):
    """Continuous ISL temporal prediction and sentence accumulation output."""
    session_id: str
    status: str = Field(..., description="'recognized', 'no_hand', 'buffering', 'transition', 'low_confidence', 'uncertain', or 'sentence_completed'")
    message: str
    sign: Optional[str] = None
    confidence: Optional[float] = None
    new_token_emitted: bool = False
    left_hand_detected: bool = False
    right_hand_detected: bool = False
    num_hands: int = 0
    motion_energy: float = 0.0
    buffer_fill: int = 0
    buffer_capacity: int = 30
    stability_count: int = 0
    stability_required: int = 3
    pause_frames: int = 0
    pause_complete_threshold: int = 8
    sentence_completed: bool = False
    completed_sentence: Optional[str] = None
    completed_sentence_te: Optional[str] = None
    completed_sentence_hi: Optional[str] = None
    completed_gloss_sequence: List[str] = Field(default_factory=list)
    gloss_sequence: List[str] = Field(default_factory=list)
    sentence: str = ""
    telugu_sentence: str = ""
    hindi_sentence: str = ""
    grammar_matched: bool = False
    sequence_model_loaded: bool = False
    sequence_mode: str = "temporal_smoothed_static"
    engine_mode: str = "heuristic_geometric"
    candidates: List[Dict[str, Any]] = Field(default_factory=list, description="Word model: closest words with probability for the sign just decided")
    teach_saved: Optional[Dict[str, Any]] = Field(None, description="Teach mode: {'word', 'samples'} after a personal sample was saved")


class FinalizeSequenceResponse(BaseModel):
    session_id: str
    finalized: bool
    gloss_sequence: List[str] = Field(default_factory=list)
    sentence: str = ""
    telugu_sentence: str = ""
    hindi_sentence: str = ""
    grammar_matched: bool = False
    message: str


class ClearSequenceResponse(BaseModel):
    session_id: str
    cleared: bool
    message: str


class AlphabetPrediction(BaseModel):
    sign: str
    confidence: float


class PredictAlphabetResponse(BaseModel):
    """Result of the ISL alphabet / digit recogniser (status: recognized | low_confidence | no_hand | model_unavailable)."""
    status: str
    sign: Optional[str] = None
    confidence: Optional[float] = None
    top: List[AlphabetPrediction] = Field(default_factory=list, description="Best candidates, most likely first")
    threshold: Optional[float] = None
    left_hand_detected: bool = False
    right_hand_detected: bool = False
    message: Optional[str] = None


class SignModelStatusResponse(BaseModel):
    """Detailed operational status of the Sign Recognition Engine."""
    engine_mode: str = Field(..., example="heuristic_geometric", description="Active static inference engine")
    is_trained_model_loaded: bool = Field(..., description="True if compatible trained static model is loaded")
    model_path: str = Field(..., description="Configured path for static sign model weights")
    feature_dim: int = Field(128, description="Two-hand canonical feature vector dimension (126 landmarks + 2 presence mask)")
    supports_two_hands: bool = Field(True, description="Whether two-hand recognition is enabled")
    sequence_model_loaded: bool = Field(False, description="True if trained PyTorch temporal GRU/LSTM model is loaded")
    sequence_engine_mode: str = Field("temporal_smoothed_static", description="Active continuous sequence engine mode")
    confidence_threshold: float = Field(..., example=0.70, description="Minimum confidence cutoff threshold")
    supported_vocabulary: List[str] = Field(..., description="List of recognized ISL signs")
    sequence_vocabulary: List[str] = Field(default_factory=list, description="Words the loaded trained sequence model can recognise (empty when none is loaded)")
    alphabet_model_loaded: bool = Field(False, description="True if the ISLAN alphabet/digit model is loaded")
    alphabet_vocabulary: List[str] = Field(default_factory=list, description="Letters/digits the alphabet model can recognise")
    mediapipe_available: bool = Field(..., description="Whether mediapipe library is installed")
    opencv_available: bool = Field(..., description="Whether opencv-python library is installed")
    tensorflow_available: bool = Field(False, description="Deprecated TF flag retained for API compatibility")
    hand_landmarker_ready: bool = Field(False, description="True if server-side image landmark extraction is ready")
    warnings: List[str] = Field(default_factory=list, description="Model compatibility or dataset readiness notices")


class SignPredictionDetail(BaseModel):
    sign_name: str
    confidence: float
    isl_gloss: str
    translated_text: str


class ExtendedSignPredictResponse(BaseModel):
    success: bool
    top_prediction: SignPredictionDetail
    engine_mode: str
    left_hand_detected: bool = False
    right_hand_detected: bool = False
    fps: Optional[float] = None
    latency_ms: float
