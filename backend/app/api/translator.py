"""Universal Translator API (English, Telugu, Hindi). Every route needs sign-in and works only on the caller's own
history: there is no user id in any path or body.

GET    /api/v1/translator/capabilities      what really works right now (engines, speech recognition, server voices)
POST   /api/v1/translator/translate         text -> translation (auto-detect or chosen source language)
POST   /api/v1/translator/speech            recording -> Whisper transcript (+ detected language) -> translation
GET    /api/v1/translator/history           own history (optionally one conversation)
DELETE /api/v1/translator/history           clear own history (optionally one conversation)
DELETE /api/v1/translator/history/{id}      delete one own entry
"""
import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from typing import Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.exceptions import ServiceUnavailableException, ValidationException
from app.core.logging import logger
from app.models.translation import TranslationEntry
from app.models.user import User
from app.services import translation_service as ts

router = APIRouter(prefix="/translator", tags=["Universal Translator"])

Lang = Literal["en", "te", "hi"]
SourceLang = Literal["auto", "en", "te", "hi"]
Mode = Literal["text", "speech", "conversation"]
MAX_TEXT = 2000
MAX_AUDIO_BYTES = 15 * 1024 * 1024
PER_MINUTE = 30

_lock = threading.Lock()
_calls: Dict[int, deque] = defaultdict(deque)


def _limit(user_id: int) -> None:
    now = time.monotonic()
    with _lock:
        dq = _calls[user_id]
        while dq and dq[0] < now - 60:
            dq.popleft()
        if len(dq) >= PER_MINUTE:
            raise ts.TranslationError(429, "too_many", f"Too many translations in a minute (limit {PER_MINUTE}). Please wait a moment.")
        dq.append(now)


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_TEXT)
    source_lang: SourceLang = "auto"
    target_lang: Lang
    mode: Mode = "text"
    speaker: Optional[Literal["A", "B"]] = None
    conversation_id: Optional[str] = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    save: bool = True
    model_config = {"extra": "forbid"}


class EntryOut(BaseModel):
    id: Optional[int] = None
    conversation_id: Optional[str] = None
    mode: str
    speaker: Optional[str] = None
    input_type: str
    source_lang: str
    target_lang: str
    detected: bool
    source_text: str
    translated_text: str
    engine: str
    engine_detail: Optional[str] = None
    speech_confidence: Optional[int] = None
    created_at: Optional[datetime] = None


def _error(e: ts.TranslationError) -> JSONResponse:
    return JSONResponse(status_code=e.status, content={"detail": e.message, "code": e.code})


def _save(db: Session, user: User, result: dict, *, mode: str, speaker, conversation_id, input_type: str,
          confidence: Optional[int], save: bool) -> EntryOut:
    out = dict(conversation_id=conversation_id, mode=mode, speaker=speaker, input_type=input_type,
               source_lang=result["source_lang"], target_lang=result["target_lang"], detected=result["detected"],
               source_text=result["source_text"], translated_text=result["translated_text"], engine=result["engine"],
               engine_detail=result.get("engine_detail"), speech_confidence=confidence)
    if not save:
        return EntryOut(**out, created_at=datetime.utcnow())
    row = TranslationEntry(user_id=user.id, **out)
    db.add(row)
    db.commit()
    db.refresh(row)
    return EntryOut.model_validate(row, from_attributes=True)


_server_voice_cache: Optional[List[str]] = None


def _server_tts_languages() -> List[str]:
    """Languages the server's own voices (pyttsx3 / Windows SAPI) can speak. Read once from the installed voices."""
    global _server_voice_cache
    if _server_voice_cache is None:
        langs = set()
        try:
            from app.services import speech_service as ss
            if getattr(ss, "PYTTSX3_AVAILABLE", False) and ss.pyttsx3 is not None:
                with ss._TTS_LOCK:
                    com = False
                    if getattr(ss, "pythoncom", None) is not None:
                        try:
                            ss.pythoncom.CoInitialize(); com = True
                        except Exception:
                            pass
                    try:
                        eng = ss.pyttsx3.init()
                        for v in eng.getProperty("voices") or []:
                            for code in (getattr(v, "languages", None) or []):
                                c = (code.decode() if isinstance(code, bytes) else str(code)).lower()[:2]
                                if c in ts.LANGUAGES:
                                    langs.add(c)
                    finally:
                        if com:
                            ss.pythoncom.CoUninitialize()
        except Exception as e:
            logger.warning(f"Could not list server voices: {type(e).__name__}")
        _server_voice_cache = sorted(langs)
    return _server_voice_cache


@router.get("/capabilities", summary="What the translator can really do right now")
def capabilities(current_user: User = Depends(get_current_user)):
    from app.services.speech_service import speech_service
    from app.utils.audio_processor import audio_processor
    engines = ts.configured_engines()
    labels = {"google": "Google Cloud Translation", "gemini": "Gemini"}
    return {
        "languages": ts.LANGUAGES,
        "translation_engines": engines,
        "translation_engine_label": " → ".join(labels[e] for e in engines) if engines else None,
        "google_translate_configured": bool((settings.GOOGLE_TRANSLATE_API_KEY or "").strip()),
        "speech_recognition": {
            "available": speech_service.whisper_model is not None and audio_processor.is_ffmpeg_available()
                         and not speech_service.mock_mode,
            "engine": "Whisper ({})".format(
                settings.TRANSLATOR_WHISPER_MODEL_SIZE if speech_service.model_installed(settings.TRANSLATOR_WHISPER_MODEL_SIZE)
                else f"{settings.WHISPER_MODEL_SIZE}; {settings.TRANSLATOR_WHISPER_MODEL_SIZE} not installed"),
            "languages": list(ts.LANGUAGES),
        },
        "server_tts_languages": _server_tts_languages(),
    }


@router.post("/translate", response_model=EntryOut, summary="Translate text between English, Telugu and Hindi")
def translate_text(req: TranslateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        _limit(current_user.id)
        result = ts.translate(req.text, req.source_lang, req.target_lang)
    except ts.TranslationError as e:
        return _error(e)
    return _save(db, current_user, result, mode=req.mode, speaker=req.speaker, conversation_id=req.conversation_id,
                 input_type="text", confidence=None, save=req.save)


class SpeechOut(EntryOut):
    transcript_language: str
    whisper_seconds: float
    whisper_model: str


@router.post("/speech", response_model=SpeechOut, summary="Transcribe a recording with Whisper, then translate it")
async def translate_speech(
    audio_file: UploadFile = File(...),
    target_lang: Lang = Form(...),
    source_lang: SourceLang = Form("auto"),
    mode: Mode = Form("speech"),
    speaker: Optional[Literal["A", "B"]] = Form(None),
    conversation_id: Optional[str] = Form(None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$"),
    save: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from starlette.concurrency import run_in_threadpool
    from app.services.speech_service import speech_service
    from app.utils.audio_processor import audio_processor

    data = await audio_file.read()
    if not data:
        return _error(ts.TranslationError(422, "empty_audio", "The recording is empty. Record again."))
    if len(data) > MAX_AUDIO_BYTES:
        return _error(ts.TranslationError(413, "audio_too_large", "The recording is too long (over 15 MB). Record a shorter message."))
    try:
        _limit(current_user.id)
    except ts.TranslationError as e:
        return _error(e)
    ext = audio_processor.detect_format(data, audio_file.filename or "audio.webm")
    try:
        transcript, lang, conf, seconds, _engine, is_mock = await run_in_threadpool(
            speech_service.run_whisper_inference, data, ext,
            None if source_lang == "auto" else source_lang, list(ts.LANGUAGES), settings.TRANSLATOR_WHISPER_MODEL_SIZE)
    except (ServiceUnavailableException, ValidationException) as e:
        status = getattr(e, "status_code", 503)
        return _error(ts.TranslationError(status, "speech_failed", getattr(e, "detail", None) or "Speech recognition failed."))
    if is_mock:
        return _error(ts.TranslationError(503, "speech_test_mode", "The speech service is in test mode, so no real transcription was made."))
    transcript = (transcript or "").strip()
    if not transcript or (conf == 0 and transcript.lower().startswith("no speech detected")):
        return _error(ts.TranslationError(422, "no_speech", "No speech was detected. Speak clearly into the microphone and try again."))
    lang = lang if lang in ts.LANGUAGES else (source_lang if source_lang != "auto" else "en")
    try:
        result = await run_in_threadpool(ts.translate, transcript, lang, target_lang)
    except ts.TranslationError as e:
        return JSONResponse(status_code=e.status, content={"detail": e.message, "code": e.code,
                                                           "transcript": transcript, "transcript_language": lang})
    result["detected"] = source_lang == "auto"
    entry = _save(db, current_user, result, mode=mode, speaker=speaker, conversation_id=conversation_id,
                  input_type="speech", confidence=int(round(conf * 100)) if conf is not None else None, save=save)
    return SpeechOut(**entry.model_dump(), transcript_language=lang, whisper_seconds=seconds,
                     whisper_model=speech_service.model_for(settings.TRANSLATOR_WHISPER_MODEL_SIZE)[1])


@router.get("/history", response_model=List[EntryOut], summary="Your own translator history, newest last")
def history(conversation_id: Optional[str] = Query(None, max_length=64), limit: int = Query(200, ge=1, le=500),
            db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    q = db.query(TranslationEntry).filter(TranslationEntry.user_id == current_user.id)
    if conversation_id:
        q = q.filter(TranslationEntry.conversation_id == conversation_id)
    rows = q.order_by(TranslationEntry.created_at.desc(), TranslationEntry.id.desc()).limit(limit).all()
    return [EntryOut.model_validate(r, from_attributes=True) for r in reversed(rows)]


@router.delete("/history", summary="Clear your own translator history (or one conversation)")
def clear_history(conversation_id: Optional[str] = Query(None, max_length=64),
                  db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    q = db.query(TranslationEntry).filter(TranslationEntry.user_id == current_user.id)
    if conversation_id:
        q = q.filter(TranslationEntry.conversation_id == conversation_id)
    n = q.delete(synchronize_session=False)
    db.commit()
    return {"deleted": n}


@router.delete("/history/{entry_id}", summary="Delete one of your own entries")
def delete_entry(entry_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    n = (db.query(TranslationEntry)
         .filter(TranslationEntry.id == entry_id, TranslationEntry.user_id == current_user.id)
         .delete(synchronize_session=False))
    db.commit()
    if not n:
        raise HTTPException(status_code=404, detail="Entry not found.")
    return {"deleted": 1}
