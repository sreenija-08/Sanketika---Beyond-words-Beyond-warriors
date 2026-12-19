from typing import Any, List, Optional
from pydantic import BaseModel, Field, model_validator


class SpeechToTextResponse(BaseModel):
    """Output schema for speech-to-text Whisper transcription."""
    transcript: str = Field(..., example="The doctor will see you in Room 104.", description="Transcribed spoken text")
    language: Optional[str] = Field("en", example="en", description="Detected or specified language code")
    confidence: float = Field(0.96, example=0.96, description="Transcription confidence score (0.0 - 1.0)")
    duration_seconds: float = Field(0.0, example=2.4, description="Audio duration in seconds")
    conversation_id: Optional[int] = Field(None, example=42, description="ID of record stored in conversation_history table")
    engine_mode: str = Field("whisper_model", example="whisper_model", description="'whisper_model' or 'mock'")
    is_mock: bool = Field(False, description="Explicit boolean indicating if mock fallback was used")

    # Backward compatibility aliases
    transcription: Optional[str] = None
    language_detected: Optional[str] = None

    @model_validator(mode="before")
    def populate_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "transcript" in data and "transcription" not in data:
                data["transcription"] = data["transcript"]
            elif "transcription" in data and "transcript" not in data:
                data["transcript"] = data["transcription"]

            if "language" in data and "language_detected" not in data:
                data["language_detected"] = data["language"]
            elif "language_detected" in data and "language" not in data:
                data["language"] = data["language_detected"]
        return data


class SpeechModelStatusResponse(BaseModel):
    """Operational status of the Speech Recognition Engine."""
    engine_mode: str = Field(..., example="whisper_model", description="'whisper_model' or 'mock'")
    whisper_available: bool = Field(..., description="Whether openai-whisper library is installed")
    whisper_model_loaded: bool = Field(..., description="Whether Whisper model weights are loaded in memory")
    whisper_model_size: str = Field("base", example="base", description="Configured Whisper model size ('base', 'small', etc.)")
    ffmpeg_available: bool = Field(..., description="Whether FFmpeg binary is found in system PATH")
    supported_audio_formats: List[str] = Field(..., description="Supported microphone recording formats")
    streaming_supported: bool = Field(False, description="False: Uploaded audio batch processing supported; WebSocket streaming is future scope")
    noise_filtering_enabled: bool = Field(True, description="Whether background noise filtering is active")


class TextToSpeechRequest(BaseModel):
    """Request payload for text-to-speech synthesis."""
    text: str = Field(..., min_length=1, example="Doctor, please assist me.", description="Text to synthesize into spoken audio")
    language: str = Field("en-IN", example="en-IN", description="Language / accent code (e.g. en-IN, hi-IN)")
    gender: Optional[str] = Field("FEMALE", description="Voice gender preference (FEMALE, MALE)")
    speaking_rate: float = Field(1.0, ge=0.5, le=2.0, description="Speech rate multiplier")


class TextToSpeechResponse(BaseModel):
    """Response payload for text-to-speech synthesis."""
    audio_base64: Optional[str] = Field(None, description="Base64-encoded audio byte stream (WAV/MP3)")
    audio_url: Optional[str] = Field(None, description="Static URL to cached synthesized audio file")
    format: str = Field("mp3", example="mp3")
    duration_seconds: Optional[float] = Field(1.8, description="Estimated audio playback length in seconds")
