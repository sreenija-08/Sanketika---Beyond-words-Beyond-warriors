"""Universal Translator: English, Telugu and Hindi.

Engines (never a dictionary or canned phrases):
- Google Cloud Translation Basic (v2) when GOOGLE_TRANSLATE_API_KEY is set. The key is sent in the
  X-Goog-Api-Key header (not in the URL) and never logged or returned.
- Gemini (the existing GEMINI_API_KEY, through Mitra's Gemini client) otherwise.

Every result is checked: an empty answer, an answer in the wrong script, or an engine error is reported as an
error, never shown as a translation.
"""
import html
import json
import re
from typing import Dict, List, Optional, Tuple

import httpx

from app.core.config import settings
from app.core.logging import logger

LANGUAGES: Dict[str, str] = {"en": "English", "te": "Telugu", "hi": "Hindi"}
GOOGLE_URL = "https://translation.googleapis.com/language/translate/v2"

_TELUGU = re.compile(r"[ఀ-౿]")
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_LATIN = re.compile(r"[A-Za-z]")
_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)


class TranslationError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def script_counts(text: str) -> Dict[str, int]:
    return {"te": len(_TELUGU.findall(text)), "hi": len(_DEVANAGARI.findall(text)), "en": len(_LATIN.findall(text))}


def detect_language(text: str) -> Optional[str]:
    """Telugu script -> te, Devanagari -> hi, Latin letters -> en. None when the text has no letters.
    Romanised Telugu or Hindi (e.g. "namaste") is Latin script and is reported as English: choose the language
    by hand for that."""
    counts = script_counts(text)
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else None


def has_letters(text: str) -> bool:
    return bool(_LETTER.search(text))


def output_matches(text: str, lang: str) -> bool:
    """The translation must be written mostly in the target language's script."""
    counts = script_counts(text)
    total = sum(counts.values())
    if total == 0:
        return not has_letters(text)
    return counts[lang] / total >= 0.6


def configured_engines() -> List[str]:
    from app.services.ai_assistant_service import ai_assistant_service
    choice = (settings.TRANSLATION_ENGINE or "auto").strip().lower()
    google = bool((settings.GOOGLE_TRANSLATE_API_KEY or "").strip())
    gemini = ai_assistant_service.is_gemini_active()
    if choice == "google":
        return ["google"] if google else []
    if choice == "gemini":
        return ["gemini"] if gemini else []
    return [e for e, ok in (("google", google), ("gemini", gemini)) if ok]


def _google(text: str, source: str, target: str) -> str:
    try:
        r = httpx.post(
            GOOGLE_URL,
            headers={"X-Goog-Api-Key": settings.GOOGLE_TRANSLATE_API_KEY.strip()},
            json={"q": [text], "source": source, "target": target, "format": "text"},
            timeout=settings.TRANSLATION_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as e:
        raise TranslationError(503, "engine_unreachable", f"Google Cloud Translation could not be reached ({type(e).__name__}).")
    if r.status_code != 200:
        reason = ""
        try:
            reason = (r.json().get("error") or {}).get("message", "")
        except Exception:
            pass
        logger.warning(f"Google Cloud Translation answered HTTP {r.status_code}.")
        if r.status_code in (400, 401, 403):
            raise TranslationError(503, "engine_rejected",
                                   "Google Cloud Translation refused the request (check that the API key is valid and the "
                                   f"Cloud Translation API is enabled for its project). {reason[:200]}".strip())
        if r.status_code == 429:
            raise TranslationError(429, "engine_quota", "Google Cloud Translation quota or rate limit reached. Try again later.")
        raise TranslationError(502, "engine_failed", f"Google Cloud Translation failed (HTTP {r.status_code}).")
    try:
        out = r.json()["data"]["translations"][0]["translatedText"]
    except (KeyError, IndexError, TypeError, ValueError):
        raise TranslationError(502, "engine_bad_answer", "Google Cloud Translation returned an unexpected answer.")
    return html.unescape(out or "").strip()


_PROMPT = """You are a professional translator. The text inside <text> is written in {src}.
Translate its MEANING into {tgt}.
Rules:
- Translate faithfully and completely; keep names and numbers; do not add, explain, summarise, answer questions or greet.
- Never transliterate or romanise: writing {src} words in another alphabet is NOT a translation.
- Write the result as natural {tgt} in its native script ({script}).
Reply with JSON only, exactly: {{"translation": "..."}}

<text>
{text}
</text>"""
_SCRIPTS = {"en": "Latin letters", "te": "Telugu script", "hi": "Devanagari script"}


def _gemini(text: str, source: str, target: str) -> Tuple[str, str]:
    from app.services.ai_assistant_service import ai_assistant_service
    prompt = _PROMPT.format(src=LANGUAGES[source], tgt=LANGUAGES[target], script=_SCRIPTS[target],
                            text=text.replace("</text>", "< /text>"))
    try:
        raw, model_name = ai_assistant_service._generate_with_gemini(prompt)
    except Exception as e:
        msg = str(e).lower()
        if "429" in msg or "quota" in msg or "exhausted" in msg:
            raise TranslationError(429, "engine_quota", "The Gemini quota or rate limit was reached. Try again later.")
        raise TranslationError(503, "engine_failed", f"Gemini could not translate right now ({type(e).__name__}).")
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned)
    try:
        out = json.loads(cleaned)["translation"]
    except (ValueError, KeyError, TypeError):
        m = re.search(r'\{.*"translation"\s*:\s*"(.*)"\s*\}', cleaned, re.S)
        if not m:
            raise TranslationError(502, "engine_bad_answer", "Gemini returned an answer that was not a translation.")
        out = json.loads(f'"{m.group(1)}"')
    return (out or "").strip(), model_name


_TRANSCRIBE_PROMPT = """You are a speech-to-text engine. The recording is expected to be {lang} speech (it may contain a few English words).
Write down exactly what is said, word for word, in {script}. Write numbers as the spoken words.
Do not translate, summarise, answer, explain or correct anything.
If the recording has no intelligible speech, set "transcript" to "". If it is clearly another language, give that
language's code and transcribe it in that language's own script.
{note}Reply with JSON only: {{"language": "te" | "hi" | "en" | "other" | "none", "transcript": "..."}}"""

# Extra instruction per language. Whisper wrote some Hindi in Urdu script; Gemini is told plainly not to.
_TRANSCRIBE_NOTES = {
    "hi": "Hindi must be written in Devanagari (हिन्दी), never in Urdu (Perso-Arabic) script and never in Latin letters.\n",
}


_TRANSCRIBE_CONFIG = {"response_mime_type": "application/json", "temperature": 0}


def _parse_transcript_answer(raw: str) -> Optional[Tuple[str, str]]:
    """(transcript, language) from Gemini's reply, or None. Strict JSON first; otherwise the two fields are read
    leniently: a reply whose JSON is broken only by a malformed \\u escape still carries a usable transcript (the bad
    escape is dropped, never guessed)."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw or "").strip())
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return str(data.get("transcript") or "").strip(), str(data.get("language") or "").strip().lower()
    except ValueError:
        pass
    m = re.search(r'"transcript"\s*:\s*"((?:[^"\\]|\\.)*)"', cleaned, re.S)
    if not m:
        return None
    body = re.sub(r"\\u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)), m.group(1))
    body = re.sub(r"\\u[0-9a-fA-F]{0,3}", "", body)                      # malformed escape: dropped
    body = re.sub(r'\\(["\\/])', r"\1", body).replace("\\n", " ").replace("\\t", " ")
    lang = re.search(r'"language"\s*:\s*"([a-z]+)"', cleaned)
    return body.strip(), (lang.group(1) if lang else "")


def gemini_speech_languages() -> List[str]:
    from app.core.config import settings
    return [c.strip() for c in (settings.TRANSLATOR_GEMINI_SPEECH_LANGUAGES or "").split(",") if c.strip() in LANGUAGES]


def transcribe_with_gemini(audio: bytes, lang: str, mime: str = "audio/ogg") -> Tuple[str, str, str]:
    """(transcript, language it is in, model name) for a 16 kHz recording (Ogg/Opus, 16 KB for 6 s, or WAV). The audio
    is sent to Google Gemini; one attempt is limited to TRANSLATOR_SPEECH_TIMEOUT_SECONDS.
    Raises TranslationError: 503 not configured / failed, 429 quota, 422 no intelligible speech or wrong script."""
    from app.services.ai_assistant_service import ai_assistant_service
    if not ai_assistant_service.is_gemini_active():
        raise TranslationError(503, "speech_engine_missing",
                               f"{LANGUAGES[lang]} speech needs Gemini (GEMINI_API_KEY on the server). Type the message instead.")
    prompt = _TRANSCRIBE_PROMPT.format(lang=LANGUAGES[lang], script=_SCRIPTS[lang], note=_TRANSCRIBE_NOTES.get(lang, ""))
    try:
        raw, model_name = ai_assistant_service._generate_with_gemini(
            [prompt, {"mime_type": mime, "data": audio}],
            timeout=settings.TRANSLATOR_SPEECH_TIMEOUT_SECONDS, budget=settings.TRANSLATOR_SPEECH_BUDGET_SECONDS,
            # JSON output at temperature 0: free text sometimes carried broken \u escapes for Devanagari (measured).
            generation_config=_TRANSCRIBE_CONFIG)
    except Exception as e:
        msg = str(e).lower()
        if "429" in msg or "quota" in msg or "exhausted" in msg:
            raise TranslationError(429, "engine_quota", "The Gemini quota or rate limit was reached. Try again later.")
        raise TranslationError(503, "speech_failed", f"Gemini could not transcribe the recording right now ({type(e).__name__}).")
    parsed = _parse_transcript_answer(raw)
    if parsed is None:
        raise TranslationError(502, "engine_bad_answer", "Gemini returned an answer that was not a transcript.")
    text, said_lang = parsed
    if not text or not has_letters(text) or said_lang == "none":
        raise TranslationError(422, "no_speech", "No clear speech was heard. Speak clearly into the microphone and try again.")
    if said_lang in LANGUAGES and said_lang != lang and output_matches(text, said_lang):
        lang = said_lang                                        # e.g. Hindi spoken while Telugu was expected
    if not output_matches(text, lang):
        raise TranslationError(422, "unclear_speech",
                               f"The {LANGUAGES[lang]} speech could not be recognised clearly. Try again, or type the message.")
    return text, lang, model_name


def translate(text: str, source: str, target: str) -> Dict[str, object]:
    """source may be "auto". Returns translated_text, source/target, detected flag and the engine actually used."""
    text = (text or "").strip()
    if not text:
        raise TranslationError(422, "empty", "Enter some text to translate.")
    if target not in LANGUAGES:
        raise TranslationError(422, "bad_language", "Choose English, Telugu or Hindi as the target language.")
    detected = False
    if source == "auto":
        source = detect_language(text)
        detected = True
        if source is None:
            raise TranslationError(422, "undetectable", "The language could not be detected (no letters). Choose it by hand.")
    elif source not in LANGUAGES:
        raise TranslationError(422, "bad_language", "Choose English, Telugu or Hindi as the source language.")

    base = {"source_text": text, "source_lang": source, "target_lang": target, "detected": detected}
    if source == target:
        return {**base, "translated_text": text, "engine": "none", "engine_detail": "Same language: nothing to translate."}

    engines = configured_engines()
    if not engines:
        raise TranslationError(503, "no_engine", "No translation engine is configured. Set GOOGLE_TRANSLATE_API_KEY "
                                                 "(Google Cloud Translation) or GEMINI_API_KEY in backend/.env.")
    last: Optional[TranslationError] = None
    for engine in engines:
        try:
            if engine == "google":
                out, detail = _google(text, source, target), "Google Cloud Translation (Basic v2)"
            else:
                out, model_name = _gemini(text, source, target)
                detail = f"Gemini ({model_name})"
            out = (out or "").strip()
            if not out:
                raise TranslationError(502, "engine_empty", f"{detail} returned an empty translation.")
            if has_letters(text) and not output_matches(out, target):
                raise TranslationError(502, "engine_wrong_language",
                                       f"{detail} did not return {LANGUAGES[target]} text, so it is not shown as a translation.")
            return {**base, "translated_text": out, "engine": engine, "engine_detail": detail}
        except TranslationError as e:
            logger.warning(f"Translation engine {engine} failed: {e.code}.")
            last = e
    raise last
