from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_optional_current_user
from app.core.exceptions import ValidationException
from app.models.user import User
from app.schemas.speech import (
    SpeechModelStatusResponse,
    SpeechToTextResponse,
    TextToSpeechRequest,
    TextToSpeechResponse,
)
from app.services.speech_service import speech_service

router = APIRouter(tags=["Speech & Voice Engine"])


@router.post(
    "/speech-to-text",
    response_model=SpeechToTextResponse,
    status_code=status.HTTP_200_OK,
    summary="Transcribe audio file via Whisper and store transcript in Conversation History",
    response_description="Transcription result with confidence and stored ConversationHistory record ID"
)
async def speech_to_text_endpoint(
    audio_file: UploadFile = File(..., description="Microphone audio upload (WAV, MP3, WebM, M4A, OGG)"),
    language: Optional[str] = Form(None, description="Optional language hint (e.g. 'en', 'hi')"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """
    Transcribes incoming spoken audio from hearing users using OpenAI Whisper:
    - Accepts microphone audio uploads in standard web formats (WAV, MP3, WebM, M4A, OGG).
    - Preprocesses and applies bandpass noise filtering via FFmpeg (when available).
    - Executes speech transcription.
    - Automatically persists transcript to the existing `conversation_history` database table.
    - If user is authenticated via Bearer token, associates transcript with `user_id`.
    """
    if not audio_file or not audio_file.filename:
        raise ValidationException("Audio file is required.")

    file_bytes = await audio_file.read()
    if len(file_bytes) == 0:
        raise ValidationException("Uploaded audio file is empty.")

    user_id = current_user.id if current_user else None

    result = speech_service.transcribe_and_save(
        db=db,
        file_bytes=file_bytes,
        filename=audio_file.filename,
        user_id=user_id,
        language_hint=language
    )
    return result


@router.get(
    "/speech/status",
    response_model=SpeechModelStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Speech Recognition Engine Status",
    response_description="Shows Whisper model loading status, FFmpeg availability, and streaming support"
)
def get_speech_engine_status():
    """
    Returns the operational status of the Speech Recognition Engine:
    - `engine_mode`: 'whisper_model' or 'mock'
    - `whisper_available`: True if openai-whisper library is installed
    - `ffmpeg_available`: True if FFmpeg binary is found in system PATH
    - `streaming_supported`: Explicitly reports uploaded audio is supported; real-time WebSocket streaming is future scope
    """
    return speech_service.get_status()


@router.post(
    "/speech/synthesize",
    response_model=TextToSpeechResponse,
    status_code=status.HTTP_200_OK,
    summary="Synthesize text to natural spoken audio"
)
def synthesize_speech_endpoint(
    req: TextToSpeechRequest
):
    """
    Converts recognized sign glosses or text into natural spoken speech.
    Returns base64 encoded audio for immediate browser playback.
    """
    if not req.text.strip():
        raise ValidationException("Text cannot be empty for speech synthesis.")

    result = speech_service.synthesize_speech(req)
    return result
