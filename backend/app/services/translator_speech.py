"""Speech input for the Universal Translator: one recording -> text, with the time of every stage.

Why this module exists (measured on this machine, see PROJECT_PROGRESS.md):
  * The old path started FFmpeg three times per recording (convert, then Whisper's own load_audio, twice for
    Hindi/English) and, for Telugu, uploaded a 196 KB WAV to Gemini (3.9 s median) where 16 KB of Ogg/Opus takes 1.3 s.
  * Whisper's decoding has no limit on output length: one Hindi clip looped ("प्रदा प्रदा ...") for 70 s on a 3 s
    recording. The decode is now capped to what the recording's length can hold. (Fewer temperature retries and a
    Devanagari prompt were also measured: they made other Hindi clips loop, so Whisper's own fallback is kept.)
  * Telugu/English/Hindi language identification loaded the 1.4 GB "small" model; the "base" model the Hub already
    keeps in memory identified all test recordings just as well in about a quarter of the time.

The recording is decoded ONCE by one FFmpeg process that writes two outputs: a band-filtered 16 kHz WAV for Whisper
and an unfiltered 16 kHz Ogg/Opus for Gemini. The Hub's own speech route is not touched.
"""
import io
import math
import os
import subprocess
import tempfile
import threading
import time
import wave
import zlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.core.config import settings
from app.core.logging import logger
from app.utils.audio_processor import FFMPEG_PATH, audio_processor

MIN_SECONDS = 0.4
MAX_SECONDS = 90.0
# Silence is judged by whether the level moves like speech, not by loudness: a quiet laptop microphone gave real speech
# a peak of 0.011 (FLEURS hi clip), which an absolute 0.02 threshold refused. Speech has loud syllables over a quiet
# floor; silence and steady hiss do not.
SILENCE_PEAK = 0.003         # of full scale, after band filtering: below this nothing was recorded at all
SPEECH_DYNAMICS = 3.0        # loud frames (95th percentile) must be this many times the quiet floor (10th percentile)
FFMPEG_TIMEOUT = 20
SAMPLE_RATE = 16000

_WHISPER_LOCK = threading.Lock()      # Whisper is CPU bound: two decodes at once only make both slower


class SpeechInputError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@dataclass
class Recording:
    samples: np.ndarray                  # float32, 16 kHz mono, band filtered (for Whisper)
    seconds: float
    ogg: Optional[bytes]                 # 16 kHz mono Opus in Ogg, unfiltered (for Gemini); None if FFmpeg lacks libopus
    wav: bytes                           # the same speech as plain WAV (Gemini fallback when ogg is None)
    convert_ms: int = 0
    timings: Dict[str, int] = field(default_factory=dict)


def _ms(since: float) -> int:
    return int(round((time.perf_counter() - since) * 1000))


def prepare(data: bytes, ext: str) -> Recording:
    """Decode the upload once. Raises SpeechInputError for unreadable, too short or silent recordings."""
    if not FFMPEG_PATH:
        raise SpeechInputError(503, "speech_unavailable", "Audio conversion (FFmpeg) is not available on the server.")
    started = time.perf_counter()
    src = audio_processor.save_temp_audio(data, suffix=ext or ".webm")
    wav_path = tempfile.NamedTemporaryFile(delete=False, suffix=".wav").name
    ogg_path = tempfile.NamedTemporaryFile(delete=False, suffix=".ogg").name
    try:
        base = [FFMPEG_PATH, "-y", "-loglevel", "error", "-t", str(int(MAX_SECONDS)), "-i", src, "-vn"]
        wav_out = ["-ac", "1", "-ar", str(SAMPLE_RATE), "-af", "highpass=f=200,lowpass=f=3500,volume=1.2", "-f", "wav", wav_path]
        ogg_out = ["-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "libopus", "-b:a", "24k", "-f", "ogg", ogg_path]
        ogg_ok = True
        try:
            r = subprocess.run(base + wav_out + ["-vn"] + ogg_out, capture_output=True, stdin=subprocess.DEVNULL, timeout=FFMPEG_TIMEOUT)
            if r.returncode != 0 and os.path.getsize(wav_path) == 0:
                ogg_ok = False
                r = subprocess.run(base + wav_out, capture_output=True, stdin=subprocess.DEVNULL, timeout=FFMPEG_TIMEOUT)
            elif r.returncode != 0:
                ogg_ok = False
        except subprocess.TimeoutExpired:
            raise SpeechInputError(422, "unreadable_audio", "The recording took too long to process. Record a shorter message.")
        except OSError as e:
            logger.error(f"FFmpeg could not be started: {type(e).__name__}: {e}")
            raise SpeechInputError(503, "speech_unavailable", "Audio conversion could not be started on the server.")
        if r.returncode != 0 or not os.path.exists(wav_path) or os.path.getsize(wav_path) < 100:
            raise SpeechInputError(422, "unreadable_audio", "The recording could not be read. Record again.")
        try:
            with wave.open(wav_path, "rb") as w:
                frames = w.readframes(w.getnframes())
        except (wave.Error, EOFError):
            raise SpeechInputError(422, "unreadable_audio", "The recording could not be read. Record again.")
        samples = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
        seconds = len(samples) / SAMPLE_RATE
        if seconds < MIN_SECONDS:
            raise SpeechInputError(422, "too_short", "The recording was too short. Press Speak and talk for a little longer.")
        if not has_speech_energy(samples):
            raise SpeechInputError(422, "no_speech", "No speech was detected. Speak clearly into the microphone and try again.")
        ogg = None
        if ogg_ok and os.path.exists(ogg_path) and os.path.getsize(ogg_path) > 100:
            with open(ogg_path, "rb") as f:
                ogg = f.read()
        with open(wav_path, "rb") as f:
            wav = f.read()
        rec = Recording(samples=samples, seconds=round(seconds, 2), ogg=ogg, wav=wav)
        rec.convert_ms = _ms(started)
        return rec
    finally:
        for p in (src, wav_path, ogg_path):
            audio_processor.cleanup_temp_file(p)


def has_speech_energy(samples: np.ndarray) -> bool:
    """False for digital silence, a near-silent recording or steady noise (hiss, hum, fan)."""
    if not len(samples) or float(np.max(np.abs(samples))) < SILENCE_PEAK:
        return False
    frame = 400                                                       # 25 ms
    frames = samples[: len(samples) // frame * frame].reshape(-1, frame)
    if len(frames) < 4:
        return True
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    floor, loud = float(np.percentile(rms, 10)), float(np.percentile(rms, 95))
    return loud >= SPEECH_DYNAMICS * max(floor, 1e-5)


# ------------------------------------------------------------------ Whisper


def _whisper_available() -> bool:
    from app.services.speech_service import speech_service
    return speech_service.whisper_model is not None and not speech_service.mock_mode


def identify_language(rec: Recording, allowed: List[str]) -> Tuple[str, float, int]:
    """(language, probability, ms) using the always-loaded base model. Raises SpeechInputError if Whisper is down."""
    import whisper
    from app.services.speech_service import speech_service
    if not _whisper_available():
        raise SpeechInputError(503, "speech_unavailable", "Speech recognition is not available on the server right now.")
    started = time.perf_counter()
    model = speech_service.whisper_model
    with _WHISPER_LOCK:
        mel = whisper.log_mel_spectrogram(whisper.pad_or_trim(rec.samples), n_mels=getattr(model.dims, "n_mels", 80)).to(model.device)
        _, probs = model.detect_language(mel)
    best = max(allowed, key=lambda c: probs.get(c, 0.0))
    logger.info("Translator language id among %s: %s", allowed, {c: round(float(probs.get(c, 0.0)), 2) for c in allowed})
    return best, float(probs.get(best, 0.0)), _ms(started)


def looks_degenerate(text: str) -> bool:
    """Whisper's failure mode: the same few syllables again and again, or a prompt echoed back."""
    t = (text or "").strip()
    if len(t) < 12:
        return False
    if len(t.encode("utf-8")) / max(1, len(zlib.compress(t.encode("utf-8")))) > 2.4:
        return True
    words = t.split()
    for n in (1, 2, 3):
        run = 1
        for i in range(n, len(words) - n + 1, n):
            run = run + 1 if words[i:i + n] == words[i - n:i] else 1
            if run >= 4:
                return True
    return False


def transcribe_whisper(rec: Recording, lang: str, model_size: Optional[str]) -> Tuple[str, Optional[int], str, int]:
    """(transcript, confidence percent, model label, ms). The decode is bounded in length and in retries."""
    from app.services.speech_service import speech_service
    if not _whisper_available():
        raise SpeechInputError(503, "speech_unavailable", "Speech recognition is not available on the server right now.")
    model, label = speech_service.model_for(model_size) if model_size else (speech_service.whisper_model, settings.WHISPER_MODEL_SIZE)
    # Speech is at most ~14 tokens a second in Devanagari; allow headroom but never the 224-token default for a 3 s clip.
    sample_len = int(min(224, max(32, math.ceil(rec.seconds * 14) + 16)))
    started = time.perf_counter()
    with _WHISPER_LOCK:
        result = model.transcribe(rec.samples, language=lang, fp16=False, condition_on_previous_text=False,
                                  sample_len=sample_len, verbose=None)
    text = (result.get("text") or "").strip()
    segs = result.get("segments") or []
    logprobs = [float(s["avg_logprob"]) for s in segs if "avg_logprob" in s]
    conf = int(round(min(max(1.0 + (float(np.mean(logprobs)) / 2.0), 0.50), 0.99) * 100)) if logprobs else None
    return text, conf, label, _ms(started)


# ------------------------------------------------------------------ warm-up

_warm_lock = threading.Lock()
_warm_started = False


def warm_up_async() -> bool:
    """Once per process, in the background: run the language-id model and the Telugu/Hindi voices through a tiny job and
    open the Gemini connection, so the first real request does not pay for lazy loading, first-run kernels and connection
    setup. Costs about 0.3 GB. Returns True if it started now."""
    global _warm_started
    if not settings.TRANSLATOR_WARMUP:
        return False
    with _warm_lock:
        if _warm_started:
            return False
        _warm_started = True

    def work():
        t = time.perf_counter()
        try:
            import whisper
            from app.services.speech_service import speech_service
            if _whisper_available():
                m = speech_service.whisper_model
                with _WHISPER_LOCK:
                    m.detect_language(whisper.log_mel_spectrogram(whisper.pad_or_trim(np.zeros(SAMPLE_RATE, np.float32)),
                                                                  n_mels=getattr(m.dims, "n_mels", 80)).to(m.device))
        except Exception as e:
            logger.warning(f"Translator warm-up (language id) skipped: {type(e).__name__}")
        try:
            # The first Gemini request of a process spends seconds opening the connection (19.8 s measured, then 1-2 s).
            # count_tokens opens it without generating anything (no generation quota is used).
            from app.services import translation_service as ts
            from app.services.ai_assistant_service import ai_assistant_service
            if ts.gemini_speech_languages() and ai_assistant_service.is_gemini_active():
                ai_assistant_service.gemini_model.count_tokens("నమస్కారం", request_options={"timeout": 15})
        except Exception as e:
            logger.warning(f"Translator warm-up (Gemini connection) skipped: {type(e).__name__}")
        try:
            from app.services.tts_service import translator_voices
            for lang, phrase in (("te", "నమస్కారం మీరు ఎలా ఉన్నారు"), ("hi", "नमस्ते आप कैसे हैं")):
                if translator_voices.installed(lang):
                    translator_voices.synthesize(phrase, lang)
        except Exception as e:
            logger.warning(f"Translator warm-up (voices) skipped: {type(e).__name__}")
        logger.info(f"Translator warm-up finished in {time.perf_counter() - t:.1f}s.")

    threading.Thread(target=work, name="translator-warmup", daemon=True).start()
    return True
