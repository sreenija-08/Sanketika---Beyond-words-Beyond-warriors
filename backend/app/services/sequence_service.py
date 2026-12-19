from collections import Counter, deque
from dataclasses import dataclass, field
import time
from typing import Any, Deque, Dict, List, Optional, Tuple

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    np = None
    NUMPY_AVAILABLE = False

from app.core.config import settings
from app.core.logging import logger
from app.ml.motion_features import FEATURE_VERSION as MOTION_FEATURE_VERSION, clip_features_v2, hands_to_array
from app.ml.temporal_model import TEMPORAL_INPUT_DIM, compute_temporal_feature_sequence
from app.schemas.sign_recognition import (
    ClearSequenceResponse,
    FinalizeSequenceResponse,
    PredictSequenceRequest,
    PredictSequenceResponse,
)
from app.services.isl_sentence_decoder import isl_sentence_decoder
from app.services.sign_service import sign_service
from app.utils.landmark_extractor import landmark_extractor


@dataclass
class SessionSequenceState:
    session_id: str
    capacity: int = 30
    feature_buffer: Deque[Any] = field(default_factory=lambda: deque(maxlen=30))
    frame_predictions: Deque[Tuple[str, float]] = field(default_factory=lambda: deque(maxlen=8))
    gloss_sequence: List[str] = field(default_factory=list)
    last_emitted_gloss: Optional[str] = None
    had_gap_since_emit: bool = True
    no_hand_streak: int = 0
    last_updated_ts: float = field(default_factory=time.time)
    engine: Optional[str] = None            # per-request choice: "model" | "builtin" | "auto"/None (server default)
    segment: List[Any] = field(default_factory=list)   # "segment" decision mode: 128-D frames of the sign in progress (hands up -> hands lowered)
    segment_raw: List[Any] = field(default_factory=list)   # same frames as raw landmarks ((2,21,3), (2,)) for the motion-aware model, Teach mode, captures
    aspect: float = 4.0 / 3.0                              # camera width/height sent by the browser
    teach_label: Optional[str] = None                      # Teach mode: save the next finished sign as a sample of this word


class ContinuousSequenceService:
    """
    Manages rolling temporal buffers per session, motion boundary detection,
    temporal smoothing, pause-based sentence boundary completion, and ISL decoding.
    """

    def __init__(
        self,
        buffer_capacity: int = settings.TEMPORAL_SEQUENCE_LENGTH,
        stability_window: int = 3,
        transition_motion_threshold: float = 0.14,
        no_hand_gap_reset_frames: int = 2,
        pause_complete_threshold: Optional[int] = None,
    ):
        self.buffer_capacity = buffer_capacity
        self.stability_window = stability_window
        self.transition_motion_threshold = transition_motion_threshold
        self.no_hand_gap_reset_frames = no_hand_gap_reset_frames
        self.pause_complete_threshold = pause_complete_threshold if pause_complete_threshold is not None else settings.SEQUENCE_SENTENCE_PAUSE_FRAMES
        self.sessions: Dict[str, SessionSequenceState] = {}

    def _get_or_create_session(self, session_id: str) -> SessionSequenceState:
        if session_id not in self.sessions:
            self.sessions[session_id] = SessionSequenceState(
                session_id=session_id,
                capacity=self.buffer_capacity,
                feature_buffer=deque(maxlen=self.buffer_capacity),
                frame_predictions=deque(maxlen=8),
            )
        state = self.sessions[session_id]
        state.last_updated_ts = time.time()
        return state

    def clear_session(self, session_id: str) -> ClearSequenceResponse:
        if session_id in self.sessions:
            del self.sessions[session_id]
        return ClearSequenceResponse(
            session_id=session_id,
            cleared=True,
            message="Cleared rolling sequence buffer and accumulated ISL sentence.",
        )

    def finalize_session(self, session_id: str) -> FinalizeSequenceResponse:
        state = self._get_or_create_session(session_id)
        decoded = isl_sentence_decoder.decode(state.gloss_sequence, allow_gemini_polish=True)
        has_content = len(decoded.gloss_sequence) > 0
        # Reset active sentence buffer cleanly for next utterance
        state.feature_buffer.clear()
        state.frame_predictions.clear()
        state.gloss_sequence = []
        state.last_emitted_gloss = None
        state.had_gap_since_emit = True
        state.no_hand_streak = 0
        state.segment = []
        state.segment_raw = []

        return FinalizeSequenceResponse(
            session_id=session_id,
            finalized=has_content,
            gloss_sequence=decoded.gloss_sequence,
            sentence=decoded.sentence,
            telugu_sentence=decoded.telugu_sentence,
            hindi_sentence=decoded.hindi_sentence,
            grammar_matched=decoded.grammar_matched,
            message=(
                f"Finalized ISL sentence: {decoded.sentence}"
                if has_content
                else "No recognized signs to finalize."
            ),
        )

    @staticmethod
    def _compute_motion_energy(prev_feat: Any, curr_feat: Any) -> float:
        if prev_feat is None or curr_feat is None or np is None:
            return 0.0
        p = np.asarray(prev_feat, dtype=np.float32)
        c = np.asarray(curr_feat, dtype=np.float32)
        if p.shape[0] < 128 or c.shape[0] < 128:
            return 0.0

        energies: List[float] = []
        if p[126] > 0.5 and c[126] > 0.5:
            energies.append(float(np.mean(np.abs(c[:63] - p[:63]))))
        if p[127] > 0.5 and c[127] > 0.5:
            energies.append(float(np.mean(np.abs(c[63:126] - p[63:126]))))

        if not energies:
            return 0.0
        return round(float(max(energies)), 4)

    @staticmethod
    def window_stats(buffer: Any, window: int) -> Tuple[int, float, float]:
        """(frames, share of frames with BOTH hands, mean frame-to-frame motion) over the newest `window` buffered frames. Real data only."""
        frames = list(buffer)[-window:]
        if np is None or len(frames) == 0:
            return len(frames), 0.0, 0.0
        both = sum(1 for f in frames if f[126] > 0.5 and f[127] > 0.5) / len(frames)
        motions = [ContinuousSequenceService._compute_motion_energy(frames[k - 1], frames[k]) for k in range(1, len(frames))]
        return len(frames), float(both), (float(np.mean(motions)) if motions else 0.0)

    def _window_supports_model_word(self, state: "SessionSequenceState") -> bool:
        """Rejection gates for the trained word model (see config.SEQUENCE_MODEL_MIN_*). False = answer "Sign not recognized" instead of guessing."""
        min_win, min_both, min_motion = (
            settings.SEQUENCE_MODEL_MIN_WINDOW,
            settings.SEQUENCE_MODEL_MIN_BOTH_RATIO,
            settings.SEQUENCE_MODEL_MIN_MOTION,
        )
        if not (min_win or min_both or min_motion):
            return True
        n, both, motion = self.window_stats(state.feature_buffer, max(min_win, 15))
        if n < min_win:
            return False
        if min_both and both < min_both:
            return False
        if min_motion and motion < min_motion:
            return False
        return True

    def _segment_response(self, state: "SessionSequenceState", status: str, message: str, seq_model_loaded: bool, seq_mode: str, *, sign: Optional[str] = None,
                          confidence: Optional[float] = None, new_token: bool = False, left: bool = False, right: bool = False, motion: float = 0.0,
                          candidates: Optional[List[Dict[str, Any]]] = None, teach_saved: Optional[Dict[str, Any]] = None) -> PredictSequenceResponse:
        decoded = isl_sentence_decoder.decode(state.gloss_sequence)
        return PredictSequenceResponse(
            session_id=state.session_id, status=status, message=message, sign=sign,
            confidence=(round(float(confidence), 2) if confidence is not None else None), new_token_emitted=new_token,
            left_hand_detected=left, right_hand_detected=right, num_hands=int(left) + int(right), motion_energy=motion,
            buffer_fill=len(state.segment), buffer_capacity=settings.SEQUENCE_SEGMENT_MAX_FRAMES,
            stability_count=0, stability_required=1, pause_frames=state.no_hand_streak, pause_complete_threshold=self.pause_complete_threshold,
            gloss_sequence=decoded.gloss_sequence, sentence=decoded.sentence, telugu_sentence=decoded.telugu_sentence, hindi_sentence=decoded.hindi_sentence,
            grammar_matched=decoded.grammar_matched, sequence_model_loaded=seq_model_loaded, sequence_mode=seq_mode, engine_mode=seq_mode,
            candidates=candidates or [], teach_saved=teach_saved,
        )

    @staticmethod
    def _resample_frames(seq: Any, n: int) -> Any:
        """Same as training (scripts/train_include_landmarks.py::resample): n evenly spaced frames of the whole sign."""
        idx = np.linspace(0, len(seq) - 1, n).round().astype(int)
        return seq[idx].astype(np.float32)

    def _capture(self, state: "SessionSequenceState", lm: Any, pr: Any, top: List[Tuple[str, float]], outcome: str, model_path: Optional[str] = None) -> None:
        """Diagnosis: keep every decided live sign as hand landmarks only (no video), with what the model answered."""
        if not settings.SEQUENCE_LIVE_CAPTURE_DIR:
            return
        try:
            from pathlib import Path
            d = Path(settings.SEQUENCE_LIVE_CAPTURE_DIR)
            if not d.is_absolute():
                d = Path(__file__).resolve().parents[2] / d
            d.mkdir(parents=True, exist_ok=True)
            ts = time.strftime("%Y%m%dT%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
            np.savez_compressed(d / f"{ts}.npz", landmarks=lm.astype(np.float32), present=pr.astype(np.uint8), aspect=np.float32(state.aspect),
                                top=np.asarray([w for w, _ in top]), top_p=np.asarray([c for _, c in top], np.float32), outcome=np.asarray(outcome),
                                teach_label=np.asarray(state.teach_label or ""), mode=np.asarray(state.engine or ""),
                                model=np.asarray(str(model_path or sign_service.pytorch_classifier.loaded_path)))
        except Exception as e:  # noqa: BLE001
            logger.warning(f"live capture not saved: {e}")

    def _finish_segment(self, state: "SessionSequenceState", seq_model_loaded: bool, seq_mode: str, left: bool, right: bool) -> PredictSequenceResponse:
        """Decide once on the whole sign just finished, then start a new one."""
        seg, raw = list(state.segment), list(state.segment_raw)
        state.segment, state.segment_raw = [], []
        while seg and seg[-1][126] < 0.5 and seg[-1][127] < 0.5:      # drop the "hands lowered" frames at the end
            seg.pop()
            raw.pop()
        hand_frames = sum(1 for f in seg if f[126] > 0.5 or f[127] > 0.5)
        if state.engine == "sentence":
            return self._finish_sentence(state, seg, raw, hand_frames, seq_model_loaded, seq_mode, left, right)
        if hand_frames < settings.SEQUENCE_SEGMENT_MIN_FRAMES:
            return self._segment_response(state, "low_confidence", ("Not saved: " if state.teach_label else "") + "Sign too short - sign the whole word, then lower your hands.",
                                          seq_model_loaded, seq_mode, left=left, right=right)
        _, _, motion = self.window_stats(seg, len(seg))
        if settings.SEQUENCE_MODEL_MIN_MOTION and motion < settings.SEQUENCE_MODEL_MIN_MOTION:
            msg = ("Not saved: the hand did not move. Do the sign WITH its movement, then drop your hands." if state.teach_label
                   else "Hands did not move - not a word sign.")
            return self._segment_response(state, "low_confidence", msg, seq_model_loaded, seq_mode, left=left, right=right)
        clf = sign_service.pytorch_classifier
        lm = np.stack([r[0] for r in raw]).astype(np.float32)
        pr = np.stack([r[1] for r in raw]).astype(np.float32)
        if clf.feature_version == MOTION_FEATURE_VERSION:
            seq_input = clip_features_v2(lm, pr, state.aspect, settings.TEMPORAL_SEQUENCE_LENGTH)[:, : clf.input_dim]
        else:
            spatial = self._resample_frames(np.stack(seg).astype(np.float32), settings.TEMPORAL_SEQUENCE_LENGTH)
            seq_input = compute_temporal_feature_sequence(spatial) if clf.input_dim == TEMPORAL_INPUT_DIM else spatial
        top = clf.predict_top_k(seq_input, 3)
        if not top:
            return self._segment_response(state, "low_confidence", "Word model unavailable.", seq_model_loaded, seq_mode, left=left, right=right)
        cands = [{"word": w, "probability": round(float(c), 3)} for w, c in top]
        closest = ", ".join(f"{w} {round(100 * c)}%" for w, c in top)
        if state.teach_label:                                            # Teach mode: store the sign as the user's sample, emit nothing
            from app.services.personalize_service import personalize_service
            word = state.teach_label
            if word not in clf.classes:
                return self._segment_response(state, "low_confidence", f"'{word}' is not a word of the model.", seq_model_loaded, seq_mode, candidates=cands)
            n = personalize_service.save_sample(word, lm, pr, state.aspect)
            self._capture(state, lm, pr, top, "teach_saved")
            return self._segment_response(state, "teach_saved", f"Saved sample {n} of '{word}'. (Model thought: {closest})", seq_model_loaded, seq_mode,
                                          candidates=cands, teach_saved={"word": word, "samples": n})
        word, conf = top[0]
        if word == "Still":                                              # "hands held still" class (ISL60 data): not a sign, never a word
            self._capture(state, lm, pr, top, "still")
            return self._segment_response(state, "low_confidence", "No sign - hands were held still.", seq_model_loaded, seq_mode, confidence=conf, left=left, right=right,
                                          candidates=[c for c in cands if c["word"] != "Still"])
        if conf < settings.SEQUENCE_SEGMENT_CONFIDENCE:
            self._capture(state, lm, pr, top, "not_sure")
            return self._segment_response(state, "low_confidence", f"Not sure. Closest: {closest}", seq_model_loaded, seq_mode, confidence=conf, left=left, right=right,
                                          candidates=cands)
        self._capture(state, lm, pr, top, "recognized")
        state.gloss_sequence.append(word.strip().upper())
        state.last_emitted_gloss = word.strip().upper()
        state.had_gap_since_emit = False
        return self._segment_response(state, "recognized", f"Recognized '{word}'", seq_model_loaded, seq_mode, sign=word, confidence=conf, new_token=True,
                                      left=left, right=right, candidates=cands)

    def _finish_sentence(self, state: "SessionSequenceState", seg: List[Any], raw: List[Any], hand_frames: int, seq_model_loaded: bool, seq_mode: str,
                         left: bool, right: bool) -> PredictSequenceResponse:
        """Sentences mode: pick the closest trained sentence for the whole signed sentence; below the threshold answer "Not sure" with the top 3."""
        from app.services.sentence_model_service import sentence_model
        if hand_frames < settings.SENTENCE_SEGMENT_MIN_FRAMES:
            return self._segment_response(state, "low_confidence", "Too short for a sentence - sign the whole sentence, then lower your hands.", seq_model_loaded, seq_mode,
                                          left=left, right=right)
        lm = np.stack([r[0] for r in raw]).astype(np.float32)
        pr = np.stack([r[1] for r in raw]).astype(np.float32)
        top = sentence_model.predict_top_k(lm, pr, state.aspect, 3)
        if not top:
            return self._segment_response(state, "error", "Sentence model unavailable.", seq_model_loaded, seq_mode)
        cands = [{"word": s, "probability": round(float(c), 3)} for s, c in top]
        sentence, conf = top[0]
        if conf < settings.SENTENCE_CONFIDENCE:
            self._capture(state, lm, pr, top, "not_sure", sentence_model.loaded_path)
            closest = " | ".join(f"{s} {round(100 * c)}%" for s, c in top)
            return self._segment_response(state, "low_confidence", f"Not sure. Closest: {closest}", seq_model_loaded, seq_mode, confidence=conf, left=left, right=right,
                                          candidates=cands)
        self._capture(state, lm, pr, top, "recognized", sentence_model.loaded_path)
        res = self._segment_response(state, "sentence_completed", f"Recognized sentence: {sentence}", seq_model_loaded, seq_mode, sign=sentence, confidence=conf,
                                     left=left, right=right, candidates=cands)
        res.sentence_completed = True
        res.completed_sentence = sentence
        res.completed_gloss_sequence = []
        return res

    def _process_segment_frame(self, state: "SessionSequenceState", parsed_left: Any, parsed_right: Any, left: bool, right: bool, num_hands: int,
                               seq_model_loaded: bool, seq_mode: str) -> Optional[PredictSequenceResponse]:
        if np is None:
            return None
        feat = np.asarray(landmark_extractor.normalize_two_hands(parsed_left, parsed_right, include_presence_mask=True), dtype=np.float32)
        raw = hands_to_array(parsed_left if left else None, parsed_right if right else None)
        if num_hands == 0:
            if not state.segment:
                return None
            state.no_hand_streak += 1
            state.segment.append(feat)                                   # a short hand dropout inside a sign is kept (training keeps such frames as zeros)
            state.segment_raw.append(raw)
            end_frames = settings.SENTENCE_SEGMENT_END_NO_HAND_FRAMES if state.engine == "sentence" else settings.SEQUENCE_SEGMENT_END_NO_HAND_FRAMES
            if state.no_hand_streak >= end_frames:
                return self._finish_segment(state, seq_model_loaded, seq_mode, left, right)
            return self._segment_response(state, "buffering", "Hands lowered? Finishing the " + ("sentence..." if state.engine == "sentence" else "sign..."), seq_model_loaded, seq_mode)
        state.no_hand_streak = 0
        motion = self._compute_motion_energy(state.segment[-1] if state.segment else None, feat)
        state.segment.append(feat)
        state.segment_raw.append(raw)
        if len(state.segment) >= (settings.SENTENCE_SEGMENT_MAX_FRAMES if state.engine == "sentence" else settings.SEQUENCE_SEGMENT_MAX_FRAMES):
            return self._finish_segment(state, seq_model_loaded, seq_mode, left, right)
        if state.engine == "sentence":
            return self._segment_response(state, "buffering", "Signing a sentence... lower your hands when the whole sentence is finished.", seq_model_loaded, seq_mode,
                                          left=left, right=right, motion=motion)
        msg = (f"Teaching '{state.teach_label}': sign it, then lower your hands." if state.teach_label else "Signing... lower your hands when the sign is finished.")
        return self._segment_response(state, "buffering", msg, seq_model_loaded, seq_mode, left=left, right=right, motion=motion)

    def _process_single_frame(
        self,
        state: SessionSequenceState,
        landmarks: Any = None,
        left_hand: Any = None,
        right_hand: Any = None,
        hands: Optional[List[Dict[str, Any]]] = None,
    ) -> PredictSequenceResponse:
        parsed_left, parsed_right, _ = sign_service.parse_two_hand_inputs(
            landmarks=landmarks,
            left_hand=left_hand,
            right_hand=right_hand,
            hands=hands,
        )

        left_detected = parsed_left is not None
        right_detected = parsed_right is not None
        num_hands = int(left_detected) + int(right_detected)

        engine_pref = state.engine or "auto"
        # `seq_model_loaded` reports whether the trained model exists; `use_model` is whether THIS session streams with it ("builtin" = original rule-based engine).
        seq_model_loaded = sign_service.pytorch_classifier.is_ready()
        use_model = seq_model_loaded and engine_pref != "builtin"
        allow_geometric_fallback = settings.SEQUENCE_GEOMETRIC_FALLBACK and engine_pref == "auto"
        seq_mode = (
            sign_service.pytorch_classifier.get_engine_name()
            if use_model
            else "temporal_smoothed_static"
        )

        # Sentences mode: one decision per whole sentence with the sentence model (closed set).
        if engine_pref == "sentence":
            from app.services.sentence_model_service import sentence_model
            if not sentence_model.is_ready():
                return self._segment_response(state, "error", "Sentence model is not available on the server.", False, "sentence_gru")
            seg_res = self._process_segment_frame(state, parsed_left, parsed_right, left_detected, right_detected, num_hands, True, "sentence_gru")
            if seg_res is not None:
                return seg_res
            return self._segment_response(state, "no_hand", "Ready - sign a whole sentence, then lower your hands.", True, "sentence_gru")

        # Trained word model, "segment" mode: one decision per sign, on the whole sign (see config.SEQUENCE_MODEL_DECISION).
        if use_model and not allow_geometric_fallback and settings.SEQUENCE_MODEL_DECISION == "segment":
            seg_res = self._process_segment_frame(state, parsed_left, parsed_right, left_detected, right_detected, num_hands, seq_model_loaded, seq_mode)
            if seg_res is not None:
                return seg_res
            # None = no hand and no sign in progress: fall through to Case 1 (pause counting, sentence completion)

        # Case 1: No hands detected -> track short sign-boundary pause vs long end-of-sentence pause
        if num_hands == 0:
            state.no_hand_streak += 1
            state.frame_predictions.clear()
            if state.no_hand_streak >= self.no_hand_gap_reset_frames:
                state.had_gap_since_emit = True
                state.feature_buffer.clear()

            # Long pause after signing >= 1 gloss -> auto-complete sentence for Conversation Stream
            if state.no_hand_streak >= self.pause_complete_threshold and len(state.gloss_sequence) > 0:
                completed_dec = isl_sentence_decoder.decode(state.gloss_sequence, allow_gemini_polish=True)
                state.gloss_sequence = []
                state.last_emitted_gloss = None
                state.had_gap_since_emit = True
                return PredictSequenceResponse(
                    session_id=state.session_id,
                    status="sentence_completed",
                    message=f"Sentence completed after pause: {completed_dec.sentence}",
                    sign=None,
                    confidence=None,
                    new_token_emitted=False,
                    left_hand_detected=False,
                    right_hand_detected=False,
                    num_hands=0,
                    motion_energy=0.0,
                    buffer_fill=0,
                    buffer_capacity=state.capacity,
                    stability_count=0,
                    stability_required=self.stability_window,
                    pause_frames=state.no_hand_streak,
                    pause_complete_threshold=self.pause_complete_threshold,
                    sentence_completed=True,
                    completed_sentence=completed_dec.sentence,
                    completed_sentence_te=completed_dec.telugu_sentence,
                    completed_sentence_hi=completed_dec.hindi_sentence,
                    completed_gloss_sequence=completed_dec.gloss_sequence,
                    gloss_sequence=[],
                    sentence="",
                    telugu_sentence="",
                    hindi_sentence="",
                    grammar_matched=completed_dec.grammar_matched,
                    sequence_model_loaded=seq_model_loaded,
                    sequence_mode=seq_mode,
                    engine_mode=sign_service.active_classifier.get_engine_name(),
                )

            decoded = isl_sentence_decoder.decode(state.gloss_sequence)
            return PredictSequenceResponse(
                session_id=state.session_id,
                status="no_hand",
                message=(
                    f"Pause detected ({state.no_hand_streak}/{self.pause_complete_threshold}) — ready for next sign."
                    if state.gloss_sequence
                    else "No hand detected."
                ),
                sign=None,
                confidence=None,
                new_token_emitted=False,
                left_hand_detected=False,
                right_hand_detected=False,
                num_hands=0,
                motion_energy=0.0,
                buffer_fill=len(state.feature_buffer),
                buffer_capacity=state.capacity,
                stability_count=0,
                stability_required=self.stability_window,
                pause_frames=state.no_hand_streak,
                pause_complete_threshold=self.pause_complete_threshold,
                gloss_sequence=decoded.gloss_sequence,
                sentence=decoded.sentence,
                telugu_sentence=decoded.telugu_sentence,
                hindi_sentence=decoded.hindi_sentence,
                grammar_matched=decoded.grammar_matched,
                sequence_model_loaded=seq_model_loaded,
                sequence_mode=seq_mode,
                engine_mode=sign_service.active_classifier.get_engine_name(),
            )

        state.no_hand_streak = 0
        prev_feat = state.feature_buffer[-1] if state.feature_buffer else None
        curr_feat = landmark_extractor.normalize_two_hands(parsed_left, parsed_right, include_presence_mask=True)
        motion_energy = self._compute_motion_energy(prev_feat, curr_feat)
        state.feature_buffer.append(curr_feat)

        # Case 2: High transitional movement between signs -> clear stability & unlock boundary
        if motion_energy > self.transition_motion_threshold:
            state.frame_predictions.clear()
            state.had_gap_since_emit = True
            decoded = isl_sentence_decoder.decode(state.gloss_sequence)
            return PredictSequenceResponse(
                session_id=state.session_id,
                status="transition",
                message="Transitional movement detected; waiting for stable sign.",
                sign=None,
                confidence=None,
                new_token_emitted=False,
                left_hand_detected=left_detected,
                right_hand_detected=right_detected,
                num_hands=num_hands,
                motion_energy=motion_energy,
                buffer_fill=len(state.feature_buffer),
                buffer_capacity=state.capacity,
                stability_count=0,
                stability_required=self.stability_window,
                pause_frames=0,
                pause_complete_threshold=self.pause_complete_threshold,
                gloss_sequence=decoded.gloss_sequence,
                sentence=decoded.sentence,
                telugu_sentence=decoded.telugu_sentence,
                hindi_sentence=decoded.hindi_sentence,
                grammar_matched=decoded.grammar_matched,
                sequence_model_loaded=seq_model_loaded,
                sequence_mode=seq_mode,
                engine_mode=sign_service.active_classifier.get_engine_name(),
            )

        # Case 3: Predict frame / rolling sequence
        if use_model and len(state.feature_buffer) >= 5 and np is not None:
            spatial_arr = np.stack(list(state.feature_buffer), axis=0)
            if sign_service.pytorch_classifier.input_dim == TEMPORAL_INPUT_DIM:
                seq_input = compute_temporal_feature_sequence(spatial_arr)
            else:
                seq_input = spatial_arr
            raw_sign, raw_conf, engine_used = sign_service.pytorch_classifier.predict_sequence(seq_input)
            if not self._window_supports_model_word(state):
                raw_sign, raw_conf = "Uncertain", 0.0
            # Optional hybrid (SEQUENCE_GEOMETRIC_FALLBACK, off by default): when the trained model is not confident, let the geometric classifier answer so the
            # built-in signs (Hello, Namaste, ...) keep working in streaming mode. Measured: it adds false built-in words on the model's own vocabulary.
            if allow_geometric_fallback and (raw_conf < settings.SIGN_CONFIDENCE_THRESHOLD or raw_sign in ("Uncertain", "Unknown", "NoHand")):
                fb_sign, fb_conf, fb_engine = sign_service.classify_two_hands(parsed_left, parsed_right)
                if fb_conf >= raw_conf:
                    raw_sign, raw_conf, engine_used = fb_sign, fb_conf, fb_engine
        elif use_model and not allow_geometric_fallback:
            # Trained model is the streaming engine: while the buffer is still filling, wait instead of letting the rule-based classifier guess.
            raw_sign, raw_conf, engine_used = "Uncertain", 0.0, seq_mode
        else:
            raw_sign, raw_conf, engine_used = sign_service.classify_two_hands(parsed_left, parsed_right)
            # Built-in words are static hand poses judged by fixed rule scores (not probabilities): only accept one while the hand is being HELD (low motion over the last
            # SEQUENCE_BUILTIN_HOLD_FRAMES frames); a hand sweeping through a pose, or a moving colour/season sign, must not produce a word.
            hold_n, hold_max = settings.SEQUENCE_BUILTIN_HOLD_FRAMES, settings.SEQUENCE_BUILTIN_MAX_MOTION
            if hold_n and engine_pref == "builtin":
                n_f, _, mot = self.window_stats(state.feature_buffer, hold_n)
                if n_f < hold_n or mot > hold_max:
                    raw_sign, raw_conf = "Uncertain", 0.0

        threshold = settings.SIGN_CONFIDENCE_THRESHOLD
        if raw_conf < threshold or raw_sign in ("Uncertain", "Unknown", "NoHand"):
            state.frame_predictions.append(("Uncertain", raw_conf))
            decoded = isl_sentence_decoder.decode(state.gloss_sequence)
            return PredictSequenceResponse(
                session_id=state.session_id,
                status="low_confidence",
                message=(
                    "Sign not recognized. Hold the sign steady and try again."
                    if use_model and not allow_geometric_fallback
                    else "Unable to recognize sign cleanly. Hold gesture steady."
                ),
                sign=None,
                confidence=round(float(raw_conf), 2),
                new_token_emitted=False,
                left_hand_detected=left_detected,
                right_hand_detected=right_detected,
                num_hands=num_hands,
                motion_energy=motion_energy,
                buffer_fill=len(state.feature_buffer),
                buffer_capacity=state.capacity,
                stability_count=0,
                stability_required=self.stability_window,
                pause_frames=0,
                pause_complete_threshold=self.pause_complete_threshold,
                gloss_sequence=decoded.gloss_sequence,
                sentence=decoded.sentence,
                telugu_sentence=decoded.telugu_sentence,
                hindi_sentence=decoded.hindi_sentence,
                grammar_matched=decoded.grammar_matched,
                sequence_model_loaded=seq_model_loaded,
                sequence_mode=seq_mode,
                engine_mode=engine_used,
            )

        state.frame_predictions.append((raw_sign, float(raw_conf)))

        recent = list(state.frame_predictions)[-max(self.stability_window + 2, 5):]
        valid_labels = [lbl for lbl, c in recent if lbl != "Uncertain" and c >= threshold]
        if not valid_labels:
            decoded = isl_sentence_decoder.decode(state.gloss_sequence)
            return PredictSequenceResponse(
                session_id=state.session_id,
                status="buffering",
                message="Buffering temporal frames...",
                sign=raw_sign,
                confidence=round(float(raw_conf), 2),
                new_token_emitted=False,
                left_hand_detected=left_detected,
                right_hand_detected=right_detected,
                num_hands=num_hands,
                motion_energy=motion_energy,
                buffer_fill=len(state.feature_buffer),
                buffer_capacity=state.capacity,
                stability_count=0,
                stability_required=self.stability_window,
                pause_frames=0,
                pause_complete_threshold=self.pause_complete_threshold,
                gloss_sequence=decoded.gloss_sequence,
                sentence=decoded.sentence,
                telugu_sentence=decoded.telugu_sentence,
                hindi_sentence=decoded.hindi_sentence,
                grammar_matched=decoded.grammar_matched,
                sequence_model_loaded=seq_model_loaded,
                sequence_mode=seq_mode,
                engine_mode=engine_used,
            )

        top_sign, count = Counter(valid_labels).most_common(1)[0]
        agreeing_confs = [c for lbl, c in recent if lbl == top_sign]
        mean_conf = sum(agreeing_confs) / len(agreeing_confs)

        if count < self.stability_window:
            decoded = isl_sentence_decoder.decode(state.gloss_sequence)
            return PredictSequenceResponse(
                session_id=state.session_id,
                status="buffering",
                message=f"Stabilizing sign ({count}/{self.stability_window})...",
                sign=top_sign,
                confidence=round(float(mean_conf), 2),
                new_token_emitted=False,
                left_hand_detected=left_detected,
                right_hand_detected=right_detected,
                num_hands=num_hands,
                motion_energy=motion_energy,
                buffer_fill=len(state.feature_buffer),
                buffer_capacity=state.capacity,
                stability_count=count,
                stability_required=self.stability_window,
                pause_frames=0,
                pause_complete_threshold=self.pause_complete_threshold,
                gloss_sequence=decoded.gloss_sequence,
                sentence=decoded.sentence,
                telugu_sentence=decoded.telugu_sentence,
                hindi_sentence=decoded.hindi_sentence,
                grammar_matched=decoded.grammar_matched,
                sequence_model_loaded=seq_model_loaded,
                sequence_mode=seq_mode,
                engine_mode=engine_used,
            )

        top_upper = top_sign.strip().upper()
        new_token_emitted = False
        if state.last_emitted_gloss != top_upper or state.had_gap_since_emit:
            if not state.gloss_sequence or state.gloss_sequence[-1] != top_upper:
                state.gloss_sequence.append(top_upper)
                new_token_emitted = True
            state.last_emitted_gloss = top_upper
            state.had_gap_since_emit = False

        decoded = isl_sentence_decoder.decode(state.gloss_sequence)

        return PredictSequenceResponse(
            session_id=state.session_id,
            status="recognized",
            message=f"Recognized '{top_sign}'",
            sign=top_sign,
            confidence=round(float(mean_conf), 2),
            new_token_emitted=new_token_emitted,
            left_hand_detected=left_detected,
            right_hand_detected=right_detected,
            num_hands=num_hands,
            motion_energy=motion_energy,
            buffer_fill=len(state.feature_buffer),
            buffer_capacity=state.capacity,
            stability_count=min(count, self.stability_window),
            stability_required=self.stability_window,
            pause_frames=0,
            pause_complete_threshold=self.pause_complete_threshold,
            gloss_sequence=decoded.gloss_sequence,
            sentence=decoded.sentence,
            telugu_sentence=decoded.telugu_sentence,
            hindi_sentence=decoded.hindi_sentence,
            grammar_matched=decoded.grammar_matched,
            sequence_model_loaded=seq_model_loaded,
            sequence_mode=seq_mode,
            engine_mode=engine_used,
        )

    def predict_sequence(self, req: PredictSequenceRequest) -> PredictSequenceResponse:
        if req.reset:
            self.clear_session(req.session_id)

        state = self._get_or_create_session(req.session_id)
        state.engine = req.engine
        if req.aspect:
            state.aspect = float(req.aspect)
        state.teach_label = req.teach_label or None

        if req.frames and len(req.frames) > 0:
            last_res: Optional[PredictSequenceResponse] = None
            for frame in req.frames:
                last_res = self._process_single_frame(
                    state,
                    landmarks=frame.landmarks,
                    left_hand=frame.left_hand,
                    right_hand=frame.right_hand,
                    hands=frame.hands,
                )
            assert last_res is not None
            return last_res

        return self._process_single_frame(
            state,
            landmarks=req.landmarks,
            left_hand=req.left_hand,
            right_hand=req.right_hand,
            hands=req.hands,
        )


sequence_service = ContinuousSequenceService()
