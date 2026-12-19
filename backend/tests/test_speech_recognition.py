"""
Unit and Integration Tests for Sanketika Speech Recognition Service (OpenAI Whisper)
"""
import base64
import io
import os
import sys
from typing import Tuple
import wave
import pytest

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.conversation import ConversationHistory
from app.models.user import User
from app.schemas.speech import SpeechToTextResponse
from app.services.speech_service import speech_service
from app.utils.audio_processor import audio_processor

client = TestClient(app)


def generate_test_wav_bytes(duration_sec: float = 1.0, sample_rate: int = 16000, tone_hz: float = 440.0) -> bytes:
    """Generates a valid PCM 16-bit mono WAV byte stream for testing."""
    import math
    import struct

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)        # Mono
        wf.setsampwidth(2)        # 16-bit
        wf.setframerate(sample_rate)

        num_samples = int(duration_sec * sample_rate)
        data = bytearray()
        for i in range(num_samples):
            # 440Hz sine wave tone
            value = int(10000 * math.sin(2 * math.pi * tone_hz * i / sample_rate))
            data.extend(struct.pack("<h", value))

        wf.writeframes(data)

    buf.seek(0)
    return buf.read()


def generate_silent_wav_bytes(duration_sec: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generates a completely silent PCM WAV byte stream."""
    import struct

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        num_samples = int(duration_sec * sample_rate)
        data = bytearray()
        for _ in range(num_samples):
            data.extend(struct.pack("<h", 0))

        wf.writeframes(data)

    buf.seek(0)
    return buf.read()


def generate_spoken_audio_bytes(text: str = "Hello doctor, I need help and water.") -> Tuple[bytes, str]:
    """Generates real playable speech audio via SpeechService TTS for Whisper testing."""
    from app.schemas.speech import TextToSpeechRequest

    tts = speech_service.synthesize_speech(TextToSpeechRequest(text=text, language="en-IN"))
    import base64
    return base64.b64decode(tts.audio_base64), f".{tts.format}"


@pytest.fixture(scope="module")
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    yield db
    db.close()


# =====================================================================
# UNIT TESTS
# =====================================================================

def test_audio_format_detection():
    """Test format detection from magic bytes."""
    wav_bytes = generate_test_wav_bytes(0.1)
    assert audio_processor.detect_format(wav_bytes, "recording.bin") == ".wav"
    assert audio_processor.detect_format(b"ID3" + b"\x00" * 20, "audio") == ".mp3"
    assert audio_processor.detect_format(b"\x1a\x45\xdf\xa3" + b"\x00" * 20, "audio") == ".webm"


def test_silent_audio_detection():
    """Test that zero-energy audio is recognized as silent."""
    silent_bytes = generate_silent_wav_bytes(0.5)
    temp_silent = audio_processor.save_temp_audio(silent_bytes, suffix=".wav")
    try:
        assert audio_processor.is_silent_audio(temp_silent) is True
    finally:
        audio_processor.cleanup_temp_file(temp_silent)

    audio_bytes = generate_test_wav_bytes(0.5, tone_hz=440.0)
    temp_audio = audio_processor.save_temp_audio(audio_bytes, suffix=".wav")
    try:
        assert audio_processor.is_silent_audio(temp_audio) is False
    finally:
        audio_processor.cleanup_temp_file(temp_audio)


def test_transcribe_and_save_to_database(setup_db):
    """Test that real Whisper speech transcription creates a ConversationHistory record in DB (no mock)."""
    db = setup_db
    audio_bytes, ext = generate_spoken_audio_bytes("Hello doctor, I need help and water.")

    res = speech_service.transcribe_and_save(
        db=db,
        file_bytes=audio_bytes,
        filename=f"test_doctor_query{ext}",
        user_id=None,
        language_hint="en"
    )

    assert isinstance(res, SpeechToTextResponse)
    assert res.is_mock is False
    assert res.engine_mode == "whisper_model"
    assert "doctor" in res.transcript.lower() or "help" in res.transcript.lower()
    assert res.conversation_id is not None
    assert res.confidence >= 0.50

    # Verify database record
    db_record = db.query(ConversationHistory).filter(ConversationHistory.id == res.conversation_id).first()
    assert db_record is not None
    assert db_record.sender_type == "hearing_user"
    assert db_record.source_type == "speech"
    assert db_record.message == res.transcript
    assert db_record.timestamp is not None


def test_silent_audio_transcription(setup_db):
    """Test that completely silent audio returns a friendly prompt instead of hallucinating."""
    db = setup_db
    silent_bytes = generate_silent_wav_bytes(0.5)

    res = speech_service.transcribe_and_save(
        db=db,
        file_bytes=silent_bytes,
        filename="silence.wav",
        user_id=None
    )

    assert "No speech detected" in res.transcript


def test_engine_mode_reporting():
    """Verify that engine mode explicitly reports whether real Whisper or mock is active."""
    status = speech_service.get_status()
    assert status.engine_mode in ["whisper_model", "mock"]
    assert status.streaming_supported is False  # Batch upload audio supported, streaming is future
    assert len(status.supported_audio_formats) > 0


# =====================================================================
# API INTEGRATION TESTS
# =====================================================================

def test_api_speech_to_text_success():
    """Test POST /speech-to-text with real spoken audio file (no mock fallback)."""
    audio_bytes, ext = generate_spoken_audio_bytes("Please call the doctor immediately.")
    mime = "audio/mpeg" if ext == ".mp3" else "audio/wav"
    files = {
        "audio_file": (f"counter_dialog{ext}", audio_bytes, mime)
    }
    data = {
        "language": "en"
    }

    res = client.post("/speech-to-text", files=files, data=data)
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["is_mock"] is False
    assert res_data["engine_mode"] == "whisper_model"
    assert "doctor" in res_data["transcript"].lower()
    assert res_data["conversation_id"] is not None
    assert "confidence" in res_data


def test_api_speech_to_text_corrupt_audio_no_mock():
    """Verify corrupt audio fails cleanly instead of returning fabricated mock transcripts."""
    files = {
        "audio_file": ("corrupt.mp3", b"not_valid_audio_bytes_at_all", "audio/mpeg")
    }
    res = client.post("/speech-to-text", files=files)
    assert res.status_code in (422, 500, 503)


def test_api_speech_to_text_empty_file():
    """Test POST /speech-to-text with 0-byte file rejects with 422."""
    files = {
        "audio_file": ("empty.wav", b"", "audio/wav")
    }
    res = client.post("/speech-to-text", files=files)
    assert res.status_code == 422 or res.status_code == 400


def test_api_speech_status():
    """Test GET /speech/status endpoint verifies FFmpeg and Whisper availability."""
    res = client.get("/speech/status")
    assert res.status_code == 200
    data = res.json()
    assert data["engine_mode"] == "whisper_model"
    assert data["whisper_available"] is True
    assert data["whisper_model_loaded"] is True
    assert data["ffmpeg_available"] is True
    assert data["streaming_supported"] is False


def test_api_speech_synthesis():
    """Test POST /speech/synthesize returns distinct real playable audio for different texts."""
    res1 = client.post("/speech/synthesize", json={
        "text": "Hello, how may I assist you today?",
        "language": "en-IN",
        "gender": "FEMALE"
    })
    res2 = client.post("/speech/synthesize", json={
        "text": "I need drinking water please.",
        "language": "en-IN",
        "gender": "MALE"
    })
    assert res1.status_code == 200
    assert res2.status_code == 200
    d1, d2 = res1.json(), res2.json()
    assert d1["format"] in ("mp3", "wav")
    assert d2["format"] in ("mp3", "wav")
    assert len(base64.b64decode(d1["audio_base64"])) > 2000
    assert len(base64.b64decode(d2["audio_base64"])) > 2000
    assert d1["audio_base64"] != d2["audio_base64"]
    assert d1["duration_seconds"] > 0.5
    assert d2["duration_seconds"] > 0.5
