"""Universal Translator API (English, Telugu, Hindi). Every route needs sign-in and works only on the caller's own
history: there is no user id in any path or body.

GET    /api/v1/translator/capabilities      what really works right now (engines, speech recognition, server voices)
POST   /api/v1/translator/translate         text -> translation (auto-detect or chosen source language)
POST   /api/v1/translator/speech/transcribe recording -> transcript + language only (the page shows it at once)
POST   /api/v1/translator/speech            recording -> transcript -> translation in one call (kept for simple clients)
POST   /api/v1/translator/tts               text -> spoken audio (te/hi: offline MMS-TTS voices; en: the server's voice)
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
from app.services import translator_speech as tsp
from app.services.tts_service import TTSError, translator_voices

router = APIRouter(prefix="/translator", tags=["Universal Translator"])

Lang = Literal["en", "te", "hi"]
SourceLang = Literal["auto", "en", "te", "hi"]
Mode = Literal["text", "speech", "conversation"]
MAX_TEXT = 2000
MAX_AUDIO_BYTES = 15 * 1024 * 1024
PER_MINUTE = 30
TTS_PER_MINUTE = 150   # the page asks sentence by sentence; repeats are cached in the browser

_lock = threading.Lock()
_calls: Dict[int, deque] = defaultdict(deque)
_tts_calls: Dict[int, deque] = defaultdict(deque)
_stt_calls: Dict[int, deque] = defaultdict(deque)


def _limit(user_id: int, calls: Optional[Dict[int, deque]] = None, limit: Optional[int] = None,
           what: str = "translations") -> None:
    calls = _calls if calls is None else calls
    limit = PER_MINUTE if limit is None else limit
    now = time.monotonic()
    with _lock:
        dq = calls[user_id]
        while dq and dq[0] < now - 60:
            dq.popleft()
        if len(dq) >= limit:
            raise ts.TranslationError(429, "too_many", f"Too many {what} in a minute (limit {limit}). Please wait a moment.")
        dq.append(now)


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=MAX_TEXT)
    source_lang: SourceLang = "auto"
    target_lang: Lang
    mode: Mode = "text"
    speaker: Optional[Literal["A", "B"]] = None
    conversation_id: Optional[str] = Field(None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    save: bool = True
    input_type: Literal["text", "speech"] = "text"          # "speech": the text was just transcribed from a recording
    speech_confidence: Optional[int] = Field(None, ge=0, le=100)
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
    timings: Optional[Dict[str, int]] = None                 # milliseconds per stage of this request (not stored)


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
    tsp.warm_up_async()                    # once per server run, in the background: first real request is not the cold one
    from app.services.ai_assistant_service import ai_assistant_service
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
            "engines": {code: ("Gemini" if code in ts.gemini_speech_languages() else "Whisper") for code in ts.LANGUAGES},
            "sent_to_google": ts.gemini_speech_languages(),
            # Gemini off (no key): those languages cannot be spoken; the page says so instead of failing later.
            "gemini_ready": ai_assistant_service.is_gemini_active(),
        },
        "server_tts_languages": sorted(set(_server_tts_languages()) | set(translator_voices.available_languages())),
        "server_voices": {
            **{lang: "Windows voice" for lang in _server_tts_languages()},
            **{lang: "Meta MMS-TTS (offline)" for lang in translator_voices.available_languages()},
        },
    }


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)
    lang: Lang
    model_config = {"extra": "forbid"}


@router.post("/tts", summary="Read text aloud with the server's voice for that language")
async def speak_text(req: TTSRequest, current_user: User = Depends(get_current_user)):
    """Telugu and Hindi use the offline MMS-TTS voices; English uses the server's own (Windows) voice. A language the
    server has no voice for is refused (503) rather than read by a voice of another language."""
    from fastapi.concurrency import run_in_threadpool
    try:
        _limit(current_user.id, _tts_calls, TTS_PER_MINUTE, "read-aloud requests")
    except ts.TranslationError as e:
        return _error(e)
    try:
        if req.lang in translator_voices.available_languages():
            return await run_in_threadpool(translator_voices.synthesize, req.text, req.lang)
        if req.lang == "en" and "en" in _server_tts_languages():
            from app.schemas.speech import TextToSpeechRequest
            from app.services.speech_service import speech_service
            r = await run_in_threadpool(speech_service.synthesize_speech, TextToSpeechRequest(text=req.text, language="en-IN"))
            return {"audio_base64": r.audio_base64, "format": r.format, "duration_seconds": r.duration_seconds,
                    "language": "en", "engine": "Windows voice (pyttsx3)", "voice": None,
                    "spoken_text": req.text.strip(), "skipped_characters": [], "cached": False}
        return JSONResponse(status_code=503, content={
            "detail": f"The server has no {ts.LANGUAGES[req.lang]} voice.", "code": "voice_missing"})
    except TTSError as e:
        return JSONResponse(status_code=e.status, content={"detail": e.message, "code": e.code})
    except Exception as e:
        logger.error(f"Translator read-aloud failed: {type(e).__name__}: {e}")
        return JSONResponse(status_code=500, content={"detail": "The server could not produce the audio.", "code": "tts_failed"})


@router.post("/translate", response_model=EntryOut, summary="Translate text between English, Telugu and Hindi")
def translate_text(req: TranslateRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    started = time.perf_counter()
    try:
        _limit(current_user.id)
        result = ts.translate(req.text, req.source_lang, req.target_lang)
    except ts.TranslationError as e:
        return _error(e)
    translate_ms = int(round((time.perf_counter() - started) * 1000))
    entry = _save(db, current_user, result, mode=req.mode, speaker=req.speaker, conversation_id=req.conversation_id,
                  input_type=req.input_type, confidence=req.speech_confidence if req.input_type == "speech" else None, save=req.save)
    entry.timings = {"translate_ms": translate_ms}
    logger.info(f"Translator translate {req.source_lang}->{req.target_lang} {len(req.text)} chars: {translate_ms} ms ({result['engine']}).")
    return entry


class TranscribeOut(BaseModel):
    transcript: str
    language: str                              # language the recording was in (en / te / hi)
    detected: bool                             # True when the language was identified, False when the user chose it
    engine: str                                # "Whisper (small)" or "Gemini (model)"
    confidence: Optional[int] = None           # Whisper only
    audio_seconds: float
    sent_to_google: bool
    timings: Dict[str, int]                    # prepare_ms, identify_ms, transcribe_ms, total_ms


class SpeechOut(EntryOut):
    transcript_language: str
    whisper_seconds: float
    whisper_model: str
    speech_engine: str                       # what produced the transcript, e.g. "Whisper (small)" or "Gemini (...)"
    speech_seconds: float


def _hear(data: bytes, ext: str, source_lang: str) -> TranscribeOut:
    """One recording -> transcript. Blocking (run in a worker thread). Raises ts.TranslationError / tsp.SpeechInputError."""
    t0 = time.perf_counter()
    rec = tsp.prepare(data, ext)
    timings = {"prepare_ms": rec.convert_ms}
    gemini_langs = ts.gemini_speech_languages()
    detected = source_lang == "auto"
    lang = None if detected else source_lang
    if lang is None:
        lang, _p, ms = tsp.identify_language(rec, list(ts.LANGUAGES))
        timings["identify_ms"] = ms
    conf: Optional[int] = None
    if lang in gemini_langs:
        t = time.perf_counter()
        text, lang, model_name = ts.transcribe_with_gemini(rec.ogg or rec.wav, lang, "audio/ogg" if rec.ogg else "audio/wav")
        timings["transcribe_ms"] = int(round((time.perf_counter() - t) * 1000))
        engine, google = f"Gemini ({model_name})", True
    else:
        text, conf, label, ms = tsp.transcribe_whisper(rec, lang, settings.TRANSLATOR_WHISPER_MODEL_SIZE)
        timings["transcribe_ms"] = ms
        engine, google = f"Whisper ({label})", False
        if not text or not ts.has_letters(text):
            raise ts.TranslationError(422, "no_speech", "No speech was detected. Speak clearly into the microphone and try again.")
        if tsp.looks_degenerate(text) or not ts.output_matches(text, lang):
            # Whisper's failure mode (repeated syllables, or the wrong script): never translated.
            raise ts.TranslationError(422, "unclear_speech",
                                      f"The {ts.LANGUAGES[lang]} speech could not be recognised clearly. Try again, or type the message.")
    timings["total_ms"] = int(round((time.perf_counter() - t0) * 1000))
    logger.info(f"Translator speech {rec.seconds}s audio -> {lang} via {engine}: {timings}")
    return TranscribeOut(transcript=text, language=lang, detected=detected, engine=engine, confidence=conf,
                         audio_seconds=rec.seconds, sent_to_google=google, timings=timings)


async def _read_upload(audio_file: UploadFile, user: User):
    """(bytes, ext) of an upload after the size / empty / rate-limit checks, or a JSONResponse error."""
    from app.utils.audio_processor import audio_processor
    data = await audio_file.read()
    if not data:
        return _error(ts.TranslationError(422, "empty_audio", "The recording is empty. Record again."))
    if len(data) > MAX_AUDIO_BYTES:
        return _error(ts.TranslationError(413, "audio_too_large", "The recording is too long (over 15 MB). Record a shorter message."))
    try:
        _limit(user.id, _stt_calls, PER_MINUTE, "recordings")
    except ts.TranslationError as e:
        return _error(e)
    return data, audio_processor.detect_format(data, audio_file.filename or "audio.webm")


def _speech_error(e: Exception) -> JSONResponse:
    if isinstance(e, (ts.TranslationError, tsp.SpeechInputError)):
        return JSONResponse(status_code=e.status, content={"detail": e.message, "code": e.code})
    status = getattr(e, "status_code", 503)
    return _error(ts.TranslationError(status, "speech_failed", getattr(e, "detail", None) or "Speech recognition failed."))


@router.post("/speech/transcribe", response_model=TranscribeOut, summary="Recording to text only (Whisper; Telugu: Gemini)")
async def transcribe_speech(
    audio_file: UploadFile = File(...),
    source_lang: SourceLang = Form("auto"),
    current_user: User = Depends(get_current_user),
):
    """The page calls this first, shows the transcript at once, then calls /translate with it, so the person sees what was
    heard without waiting for the translation."""
    from starlette.concurrency import run_in_threadpool
    got = await _read_upload(audio_file, current_user)
    if isinstance(got, JSONResponse):
        return got
    try:
        return await run_in_threadpool(_hear, got[0], got[1], source_lang)
    except (ts.TranslationError, tsp.SpeechInputError, ServiceUnavailableException, ValidationException) as e:
        return _speech_error(e)


@router.post("/speech", response_model=SpeechOut, summary="Recording to text to translation in one call")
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
    got = await _read_upload(audio_file, current_user)
    if isinstance(got, JSONResponse):
        return got
    started = time.perf_counter()
    try:
        heard = await run_in_threadpool(_hear, got[0], got[1], source_lang)
    except (ts.TranslationError, tsp.SpeechInputError, ServiceUnavailableException, ValidationException) as e:
        return _speech_error(e)
    t = time.perf_counter()
    try:
        result = await run_in_threadpool(ts.translate, heard.transcript, heard.language, target_lang)
    except ts.TranslationError as e:
        return JSONResponse(status_code=e.status, content={"detail": e.message, "code": e.code,
                                                           "transcript": heard.transcript, "transcript_language": heard.language})
    timings = {**heard.timings, "translate_ms": int(round((time.perf_counter() - t) * 1000))}
    timings["total_ms"] = int(round((time.perf_counter() - started) * 1000))
    result["detected"] = source_lang == "auto"
    entry = _save(db, current_user, result, mode=mode, speaker=speaker, conversation_id=conversation_id,
                  input_type="speech", confidence=heard.confidence, save=save)
    seconds = round(timings["total_ms"] / 1000, 2)
    return SpeechOut(**{**entry.model_dump(), "timings": timings}, transcript_language=heard.language, whisper_seconds=seconds,
                     whisper_model=heard.engine, speech_engine=heard.engine, speech_seconds=seconds)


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
