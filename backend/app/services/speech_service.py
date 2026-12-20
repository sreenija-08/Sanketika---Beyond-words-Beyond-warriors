import base64
import os
import subprocess
import tempfile
import threading
import time
from typing import Dict, List, Optional, Tuple
import wave
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ServiceUnavailableException, ValidationException
from app.core.logging import logger
from app.models.conversation import ConversationHistory
from app.schemas.speech import (
    SpeechModelStatusResponse,
    SpeechToTextResponse,
    TextToSpeechRequest,
    TextToSpeechResponse,
)
from app.utils.audio_processor import FFMPEG_AVAILABLE, FFMPEG_PATH, audio_processor

# Safe optional import of OpenAI Whisper
try:
    import whisper
    WHISPER_AVAILABLE = True
except ImportError:
    whisper = None
    WHISPER_AVAILABLE = False
    logger.warning("OpenAI Whisper library not installed. Speech transcription unavailable.")

# Safe optional import of offline Windows/system TTS engine (pyttsx3)
try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    pyttsx3 = None
    PYTTSX3_AVAILABLE = False
    logger.warning("pyttsx3 not installed. Text-to-Speech synthesis unavailable.")

try:
    import pythoncom
except ImportError:
    pythoncom = None

_TTS_LOCK = threading.Lock()
_EXTRA_MODEL_LOCK = threading.Lock()


class SpeechService:
    """
    Speech-to-Text (STT) and Text-to-Speech (TTS) Service:
    - Executes real OpenAI Whisper transcription with FFmpeg audio decoding & filtering.
    - Persists real transcripts into ConversationHistory.
    - Never fabricates fake transcripts in normal operation.
    - Synthesizes real playable speech audio via pyttsx3 + FFmpeg MP3 encoding.
    """

    def __init__(self):
        self._extra_models = {}
        self._extra_failures = {}
        self.whisper_model = None
        self.mock_mode: bool = False
        self._load_whisper_model()

    def _load_whisper_model(self):
        """Loads configured Whisper model into memory if library is available."""
        if WHISPER_AVAILABLE and whisper is not None and not self.mock_mode:
            try:
                model_size = settings.WHISPER_MODEL_SIZE
                device = getattr(settings, "WHISPER_DEVICE", "cpu")
                logger.info(f"Loading OpenAI Whisper model [{model_size}] on {device}...")
                self.whisper_model = whisper.load_model(model_size, device=device)
                logger.info(f"Successfully loaded OpenAI Whisper model: [{model_size}]")
            except Exception as e:
                logger.error(f"Could not load Whisper model: {e}")
                self.whisper_model = None
        else:
            self.whisper_model = None

    def set_mock_mode(self, enabled: bool = True):
        """Explicitly toggles mock mode ONLY for isolated offline unit tests."""
        self.mock_mode = enabled
        if enabled:
            self.whisper_model = None
        else:
            self._load_whisper_model()
        logger.info(f"SpeechService mock mode set to: {self.mock_mode}")

    def run_whisper_inference(
        self,
        file_bytes: bytes,
        file_ext: str = ".wav",
        language_hint: Optional[str] = None,
        allowed_languages: Optional[List[str]] = None,
        model_size: Optional[str] = None,
    ) -> Tuple[str, str, float, float, str, bool]:
        """
        Executes speech transcription on audio bytes using OpenAI Whisper + FFmpeg.
        allowed_languages (used only without language_hint): auto-detection picks the most likely of these
        languages instead of any of Whisper's 99 (e.g. ["en", "te", "hi"] for the Universal Translator).
        model_size: use that locally stored Whisper model (see model_for) instead of the main one when available.
        Returns: (transcript, language, confidence, duration_seconds, engine_mode, is_mock)
        Raises ServiceUnavailableException / ValidationException if transcription cannot run.
        """
        start_time = time.time()
        temp_input_path = audio_processor.save_temp_audio(file_bytes, suffix=file_ext)
        processed_path = None
        was_converted = False

        try:
            # 1. Explicit test-only mock mode guard
            if self.mock_mode:
                duration = round(time.time() - start_time, 2)
                return ("Test mock transcription.", language_hint or "en", 0.90, duration, "mock", True)

            # 2. Require loaded Whisper model & FFmpeg binary for real transcription
            if self.whisper_model is None:
                raise ServiceUnavailableException("Whisper speech recognition model is not loaded.")
            if not audio_processor.is_ffmpeg_available():
                raise ServiceUnavailableException("FFmpeg binary is required for Whisper audio transcription.")

            # 3. Preprocess audio & apply background noise filtering via FFmpeg
            processed_path, was_converted = audio_processor.preprocess_and_filter_audio(
                temp_input_path,
                apply_noise_filter=True
            )

            # 4. Check for pure silence / zero-energy WAV audio to avoid Whisper hallucinations
            if audio_processor.is_silent_audio(processed_path):
                duration = round(time.time() - start_time, 2)
                return (
                    "No speech detected. Please speak clearly into the microphone.",
                    language_hint or "en",
                    0.0,
                    duration,
                    "whisper_model",
                    False,
                )

            # 5. Real Whisper inference
            transcribe_kwargs = {"fp16": False}
            if language_hint:
                transcribe_kwargs["language"] = language_hint
            elif allowed_languages:
                transcribe_kwargs["language"] = self._detect_among(
                    processed_path, allowed_languages, self.model_for(model_size)[0] if model_size else None)

            model = self.model_for(model_size)[0] if model_size else self.whisper_model
            result = model.transcribe(processed_path, **transcribe_kwargs)
            transcript = (result.get("text") or "").strip()
            detected_lang = result.get("language", language_hint or "en")

            if not transcript:
                duration = round(time.time() - start_time, 2)
                return (
                    "No speech detected. Please speak clearly into the microphone.",
                    detected_lang,
                    0.0,
                    duration,
                    "whisper_model",
                    False,
                )

            segments = result.get("segments", [])
            if segments and "avg_logprob" in segments[0]:
                avg_logprob = float(segments[0]["avg_logprob"])
                confidence = round(min(max(1.0 + (avg_logprob / 2.0), 0.50), 0.99), 2)
            else:
                confidence = 0.92

            duration = round(time.time() - start_time, 2)
            return transcript, detected_lang, confidence, duration, "whisper_model", False

        except (ServiceUnavailableException, ValidationException):
            raise
        except Exception as e:
            logger.error(f"Error during Whisper speech transcription: {e}", exc_info=True)
            raise ValidationException(f"Could not transcribe uploaded audio: {e}")
        finally:
            audio_processor.cleanup_temp_file(temp_input_path)
            if was_converted and processed_path:
                audio_processor.cleanup_temp_file(processed_path)

    @staticmethod
    def model_dir() -> str:
        return settings.WHISPER_MODEL_DIR or os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "models", "whisper"))

    def model_for(self, size: str):
        """(model, label) for a locally stored Whisper model, loaded once on first use. Falls back to the main model
        (label says so) when the file is missing or cannot be loaded; never downloads anything."""
        if not size or size == settings.WHISPER_MODEL_SIZE:
            return self.whisper_model, settings.WHISPER_MODEL_SIZE
        with _EXTRA_MODEL_LOCK:
            if size in self._extra_models:
                return self._extra_models[size]
            failed_at = self._extra_failures.get(size)
            if failed_at and time.time() - failed_at < 60:
                return self.whisper_model, f"{settings.WHISPER_MODEL_SIZE} ({size} failed to load)"
            path = os.path.join(self.model_dir(), f"{size}.pt")
            if not (os.path.exists(path) and WHISPER_AVAILABLE and not self.mock_mode):
                entry = (self.whisper_model, f"{settings.WHISPER_MODEL_SIZE} ({size} not installed)")
                self._extra_models[size] = entry
                return entry
            try:
                started = time.time()
                model = whisper.load_model(path, device=getattr(settings, "WHISPER_DEVICE", "cpu"))
                logger.info(f"Whisper {size} model loaded from {path} in {time.time() - started:.1f}s.")
            except Exception as e:
                # Often a temporary memory shortage (WinError 1455): not remembered for good, retried after 60 s.
                logger.error(f"Could not load Whisper {size} model ({type(e).__name__}: {e}); using {settings.WHISPER_MODEL_SIZE} for now.")
                self._extra_failures[size] = time.time()
                return self.whisper_model, f"{settings.WHISPER_MODEL_SIZE} ({size} failed to load)"
            self._extra_failures.pop(size, None)
            self._extra_models[size] = (model, size)
            return self._extra_models[size]

    def model_installed(self, size: str) -> bool:
        return size == settings.WHISPER_MODEL_SIZE or os.path.exists(os.path.join(self.model_dir(), f"{size}.pt"))

    def _language_probs(self, audio_path: str, allowed: List[str], model=None) -> Dict[str, float]:
        """Whisper's own language identification, restricted to the allowed languages."""
        model = model or self.whisper_model
        audio = whisper.pad_or_trim(whisper.load_audio(audio_path))
        n_mels = getattr(getattr(model, "dims", None), "n_mels", 80)
        mel = whisper.log_mel_spectrogram(audio, n_mels=n_mels).to(model.device)
        _, probs = model.detect_language(mel)
        out = {c: round(float(probs.get(c, 0.0)), 3) for c in allowed}
        logger.info("Whisper language detection among %s: %s", allowed, out)
        return out

    def _detect_among(self, audio_path: str, allowed: List[str], model=None) -> str:
        probs = self._language_probs(audio_path, allowed, model)
        return max(allowed, key=lambda code: probs.get(code, 0.0))

    def detect_spoken_language(self, file_bytes: bytes, file_ext: str, allowed: List[str],
                               model_size: Optional[str] = None) -> Tuple[Optional[str], float]:
        """(most likely of the allowed languages, its probability) without transcribing. (None, 0.0) for silence.
        Raises ServiceUnavailableException when Whisper or FFmpeg is not available."""
        if self.mock_mode or self.whisper_model is None or not audio_processor.is_ffmpeg_available():
            raise ServiceUnavailableException("Speech recognition is not available on the server.")
        src = audio_processor.save_temp_audio(file_bytes, suffix=file_ext)
        processed = None
        try:
            processed, converted = audio_processor.preprocess_and_filter_audio(src, apply_noise_filter=True)
            if not converted:
                raise ValidationException("The recording could not be read. Record again.")
            if audio_processor.is_silent_audio(processed):
                return None, 0.0
            model = self.model_for(model_size)[0] if model_size else None
            probs = self._language_probs(processed, allowed, model)
            best = max(allowed, key=lambda code: probs.get(code, 0.0))
            return best, probs.get(best, 0.0)
        finally:
            audio_processor.cleanup_temp_file(src)
            if processed and processed != src:
                audio_processor.cleanup_temp_file(processed)

    @staticmethod
    def to_wav_16k(file_bytes: bytes, file_ext: str) -> Optional[bytes]:
        """The recording as 16 kHz mono WAV (full speech band, no filtering), or None if FFmpeg cannot read it."""
        src = audio_processor.save_temp_audio(file_bytes, suffix=file_ext)
        out = None
        try:
            out, converted = audio_processor.preprocess_and_filter_audio(src, apply_noise_filter=False)
            if not converted:
                return None
            with open(out, "rb") as f:
                return f.read()
        finally:
            audio_processor.cleanup_temp_file(src)
            if out and out != src:
                audio_processor.cleanup_temp_file(out)

    def transcribe_and_save(
        self,
        db: Session,
        file_bytes: bytes,
        filename: str = "audio_input.wav",
        user_id: Optional[int] = None,
        language_hint: Optional[str] = None
    ) -> SpeechToTextResponse:
        """
        Transcribes speech via Whisper and stores the real transcript in ConversationHistory.
        """
        file_ext = audio_processor.detect_format(file_bytes, filename)

        transcript, lang, confidence, duration, engine_mode, is_mock = self.run_whisper_inference(
            file_bytes=file_bytes,
            file_ext=file_ext,
            language_hint=language_hint
        )

        history_record = ConversationHistory(
            user_id=user_id,
            sender_type="hearing_user",
            message=transcript,
            source_type="speech"
        )
        db.add(history_record)
        db.commit()
        db.refresh(history_record)

        logger.info(
            f"Saved speech transcript to ConversationHistory [ID: {history_record.id}, "
            f"User: {user_id or 'anonymous'}, Engine: {engine_mode}, Mock: {is_mock}]"
        )

        return SpeechToTextResponse(
            transcript=transcript,
            language=lang,
            confidence=confidence,
            duration_seconds=duration,
            conversation_id=history_record.id,
            engine_mode=engine_mode,
            is_mock=is_mock
        )

    def synthesize_speech(self, req: TextToSpeechRequest) -> TextToSpeechResponse:
        """
        Synthesizes text into real playable speech audio using pyttsx3 (SAPI5)
        and FFmpeg MP3 encoding (or WAV fallback if MP3 encoding unavailable).
        """
        text = req.text.strip()
        if not text:
            raise ValidationException("Text cannot be empty for speech synthesis.")
        if not PYTTSX3_AVAILABLE or pyttsx3 is None:
            raise ServiceUnavailableException("Text-to-Speech engine (pyttsx3) is not installed.")

        tmp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav").name
        tmp_mp3 = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3").name

        try:
            with _TTS_LOCK:
                com_initialized = False
                if pythoncom is not None:
                    try:
                        pythoncom.CoInitialize()
                        com_initialized = True
                    except Exception:
                        com_initialized = False
                try:
                    engine = pyttsx3.init()
                    base_rate = int(engine.getProperty("rate") or 180)
                    engine.setProperty("rate", max(80, min(360, int(base_rate * req.speaking_rate))))

                    voices = engine.getProperty("voices") or []
                    desired_gender = (req.gender or "FEMALE").upper()
                    if voices:
                        selected_voice = voices[0].id
                        for v in voices:
                            v_name = (getattr(v, "name", "") or "").lower()
                            if desired_gender == "FEMALE" and any(k in v_name for k in ("zira", "female", "hazel", "heera")):
                                selected_voice = v.id
                                break
                            if desired_gender == "MALE" and any(k in v_name for k in ("david", "male", "mark", "ravi")):
                                selected_voice = v.id
                                break
                        engine.setProperty("voice", selected_voice)

                    engine.save_to_file(text, tmp_wav)
                    engine.runAndWait()
                    engine.stop()
                finally:
                    if com_initialized and pythoncom is not None:
                        try:
                            pythoncom.CoUninitialize()
                        except Exception:
                            pass

            if not os.path.exists(tmp_wav) or os.path.getsize(tmp_wav) <= 44:
                raise ServiceUnavailableException("TTS engine failed to generate speech audio.")

            with wave.open(tmp_wav, "rb") as wf:
                rate = wf.getframerate() or 22050
                n_frames = wf.getnframes()
                duration_sec = round(n_frames / float(rate), 2)

            # Encode real speech WAV to playable MP3 via FFmpeg
            if FFMPEG_PATH and os.path.exists(FFMPEG_PATH):
                try:
                    subprocess.run(
                        [FFMPEG_PATH, "-y", "-i", tmp_wav, "-codec:a", "libmp3lame", "-b:a", "128k", tmp_mp3],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=20,
                        check=True,
                    )
                    if os.path.exists(tmp_mp3) and os.path.getsize(tmp_mp3) > 100:
                        with open(tmp_mp3, "rb") as fh:
                            audio_b64 = base64.b64encode(fh.read()).decode("utf-8")
                        return TextToSpeechResponse(
                            audio_base64=audio_b64,
                            audio_url=None,
                            format="mp3",
                            duration_seconds=duration_sec,
                        )
                except Exception as enc_err:
                    logger.warning(f"FFmpeg MP3 conversion failed ({enc_err}); returning playable WAV.")

            with open(tmp_wav, "rb") as fh:
                audio_b64 = base64.b64encode(fh.read()).decode("utf-8")
            return TextToSpeechResponse(
                audio_base64=audio_b64,
                audio_url=None,
                format="wav",
                duration_seconds=duration_sec,
            )

        except (ValidationException, ServiceUnavailableException):
            raise
        except Exception as e:
            logger.error(f"Text-to-Speech synthesis failed: {e}", exc_info=True)
            raise ServiceUnavailableException(f"Text-to-Speech synthesis error: {e}")
        finally:
            audio_processor.cleanup_temp_file(tmp_wav)
            audio_processor.cleanup_temp_file(tmp_mp3)

    def get_status(self) -> SpeechModelStatusResponse:
        """Returns the operational status of the Speech Recognition Engine."""
        is_model_loaded = self.whisper_model is not None and not self.mock_mode
        engine_mode = "whisper_model" if is_model_loaded else "unavailable"

        return SpeechModelStatusResponse(
            engine_mode=engine_mode,
            whisper_available=WHISPER_AVAILABLE,
            whisper_model_loaded=is_model_loaded,
            whisper_model_size=settings.WHISPER_MODEL_SIZE,
            ffmpeg_available=audio_processor.is_ffmpeg_available(),
            supported_audio_formats=audio_processor.SUPPORTED_FORMATS,
            streaming_supported=False,
            noise_filtering_enabled=True
        )


speech_service = SpeechService()
