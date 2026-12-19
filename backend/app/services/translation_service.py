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
