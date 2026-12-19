"""
Standalone Verification Script for Sanketika Speech Recognition Service (OpenAI Whisper)
Tests:
1. Audio format detection (WAV, MP3, WebM)
2. Audio temporary file lifecycle management
3. Silent audio detection (avoids hallucinated Whisper output)
4. Audio transcription execution
5. Automatic persistence into ConversationHistory table (sender_type='hearing_user', source_type='speech')
6. Verification of stored record via ConversationService
7. Engine mode transparency (Whisper model vs mock mode)
"""

import io
import math
import os
import struct
import sys
import wave

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.models.conversation import ConversationHistory
from app.schemas.speech import SpeechToTextResponse
from app.services.speech_service import speech_service
from app.utils.audio_processor import audio_processor


def generate_pcm_wav(duration_sec: float = 1.0, sample_rate: int = 16000, tone_hz: float = 440.0) -> bytes:
    """Generates standard 16kHz 16-bit mono PCM WAV bytes."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        num_samples = int(duration_sec * sample_rate)
        data = bytearray()
        for i in range(num_samples):
            val = int(8000 * math.sin(2 * math.pi * tone_hz * i / sample_rate))
            data.extend(struct.pack("<h", val))
        wf.writeframes(data)
    buf.seek(0)
    return buf.read()


def generate_silent_pcm_wav(duration_sec: float = 0.5, sample_rate: int = 16000) -> bytes:
    """Generates silent PCM WAV bytes."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        num_samples = int(duration_sec * sample_rate)
        data = bytearray(num_samples * 2)
        wf.writeframes(data)
    buf.seek(0)
    return buf.read()


def run_tests():
    print("=" * 65)
    print("TESTING SANKETIKA SPEECH RECOGNITION SERVICE (WHISPER)")
    print("=" * 65)

    # Initialize DB tables
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        # -------------------------------------------------------------
        # STEP 1: Audio Format Detection
        # -------------------------------------------------------------
        print("\n[Step 1] Testing audio format detection from magic bytes...")
        wav_data = generate_pcm_wav(0.2)
        det_wav = audio_processor.detect_format(wav_data, "mic_input.bin")
        print(f"✓ WAV Magic Header Detection: {det_wav}")
        assert det_wav == ".wav"

        det_mp3 = audio_processor.detect_format(b"ID3" + b"\x00" * 20, "speech")
        print(f"✓ MP3 ID3 Header Detection:   {det_mp3}")
        assert det_mp3 == ".mp3"

        det_webm = audio_processor.detect_format(b"\x1a\x45\xdf\xa3" + b"\x00" * 20, "mic")
        print(f"✓ WebM Header Detection:      {det_webm}")
        assert det_webm == ".webm"

        # -------------------------------------------------------------
        # STEP 2: Silent Audio Gating
        # -------------------------------------------------------------
        print("\n[Step 2] Testing silence detection to prevent hallucinated speech...")
        silent_data = generate_silent_pcm_wav(0.5)
        temp_silent = audio_processor.save_temp_audio(silent_data, suffix=".wav")
        is_silent = audio_processor.is_silent_audio(temp_silent)
        audio_processor.cleanup_temp_file(temp_silent)
        print(f"✓ Silence Check on 0-energy audio: {is_silent} (Expected: True)")
        assert is_silent is True

        # -------------------------------------------------------------
        # STEP 3: Speech Transcription Execution & DB Persistence
        # -------------------------------------------------------------
        print("\n[Step 3] Executing speech transcription & saving to ConversationHistory...")
        speech_data = generate_pcm_wav(duration_sec=1.5, tone_hz=440.0)

        response = speech_service.transcribe_and_save(
            db=db,
            file_bytes=speech_data,
            filename="hospital_triage_query.wav",
            user_id=None,
            language_hint="en"
        )

        print("✓ Speech-to-Text Response:")
        print(f"  - Transcript:      \"{response.transcript}\"")
        print(f"  - Language:        {response.language}")
        print(f"  - Confidence:      {response.confidence}")
        print(f"  - Duration:        {response.duration_seconds}s")
        print(f"  - Conversation ID: {response.conversation_id}")
        print(f"  - Engine Mode:     {response.engine_mode}")
        print(f"  - Is Mock Mode:    {response.is_mock}")

        assert isinstance(response, SpeechToTextResponse)
        assert len(response.transcript) > 0
        assert response.conversation_id is not None

        # -------------------------------------------------------------
        # STEP 4: Database Record Verification
        # -------------------------------------------------------------
        print("\n[Step 4] Verifying record in conversation_history database table...")
        history_record = db.query(ConversationHistory).filter(
            ConversationHistory.id == response.conversation_id
        ).first()

        assert history_record is not None, "ConversationHistory record not found in DB!"
        print(f"✓ Retrieved Database Record [ID: {history_record.id}]:")
        print(f"  - User ID:     {history_record.user_id}")
        print(f"  - Sender Type: {history_record.sender_type}")
        print(f"  - Source Type: {history_record.source_type}")
        print(f"  - Message:     \"{history_record.message}\"")
        print(f"  - Timestamp:   {history_record.timestamp}")

        assert history_record.sender_type == "hearing_user"
        assert history_record.source_type == "speech"
        assert history_record.message == response.transcript

        # -------------------------------------------------------------
        # STEP 5: Engine Status & Transparency
        # -------------------------------------------------------------
        print("\n[Step 5] Checking Speech Recognition Engine Status...")
        status = speech_service.get_status()
        print(f"✓ Engine Mode:             {status.engine_mode}")
        print(f"✓ Whisper Library Found:   {status.whisper_available}")
        print(f"✓ Model Loaded in Memory:  {status.whisper_model_loaded}")
        print(f"✓ Configured Model Size:   {status.whisper_model_size}")
        print(f"✓ FFmpeg Binary Available: {status.ffmpeg_available}")
        print(f"✓ Streaming Supported:     {status.streaming_supported} (Uploaded audio batch supported)")
        print(f"✓ Supported Formats:       {status.supported_audio_formats}")

        assert status.streaming_supported is False, "Streaming should be False (uploaded audio supported)"

        print("\n" + "=" * 65)
        print("ALL SPEECH RECOGNITION SERVICE TESTS PASSED SUCCESSFULLY!")
        print("=" * 65)

    finally:
        db.close()


if __name__ == "__main__":
    run_tests()
