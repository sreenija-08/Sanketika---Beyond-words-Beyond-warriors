"""Server voices for the Universal Translator: Telugu and Hindi read aloud when the user's device has no voice for them.

Engine: Meta MMS-TTS (VITS) models facebook/mms-tts-tel and facebook/mms-tts-hin, run offline through the existing
transformers + torch install. The models are read from TTS_MODEL_DIR (default backend/models/tts/mms-tts-<code>) and
are never downloaded by the app. Licence: CC-BY-NC-4.0 (non-commercial use).

The models only know the letters of their own script, and silently skip anything else. So before synthesis:
  * numbers become words (Telugu / Hindi, Indian numbering: thousand, lakh, crore), with ₹ and % spoken as words;
  * the text is split at sentence and clause punctuation, which become short pauses;
  * characters the voice still cannot say (Latin letters, symbols) are reported back, never hidden.
"""
import base64
import io
import os
import re
import threading
import time
import wave
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.logging import logger

VOICES = {"te": "mms-tts-tel", "hi": "mms-tts-hin"}
ENGINE_LABEL = "Meta MMS-TTS (offline)"
MAX_TTS_TEXT = 3000

# ------------------------------------------------------------------ numbers to words

_TE_UNITS = ["సున్నా", "ఒకటి", "రెండు", "మూడు", "నాలుగు", "ఐదు", "ఆరు", "ఏడు", "ఎనిమిది", "తొమ్మిది"]
_TE_TEENS = ["పది", "పదకొండు", "పన్నెండు", "పదమూడు", "పద్నాలుగు", "పదిహేను", "పదహారు", "పదిహేడు", "పద్దెనిమిది", "పందొమ్మిది"]
_TE_TENS = {2: "ఇరవై", 3: "ముప్పై", 4: "నలభై", 5: "యాభై", 6: "అరవై", 7: "డెబ్బై", 8: "ఎనభై", 9: "తొంభై"}

_HI_0_99 = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ "
    "दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस "
    "तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
    "चालीस इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास "
    "पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ "
    "साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर "
    "सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी "
    "अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी "
    "नब्बे इक्यानबे बानबे तिरानबे चौरानबे पंचानबे छियानबे सत्तानबे अट्ठानबे निन्यानबे"
).split()
assert len(_HI_0_99) == 100

_WORDS = {
    "te": {"point": "పాయింట్", "percent": "శాతం", "rupees": "రూపాయలు"},
    "hi": {"point": "दशमलव", "percent": "प्रतिशत", "rupees": "रुपये"},
}


def _te_below_100(n: int) -> str:
    if n < 10:
        return _TE_UNITS[n]
    if n < 20:
        return _TE_TEENS[n - 10]
    return _TE_TENS[n // 10] + (f" {_TE_UNITS[n % 10]}" if n % 10 else "")


def _te_below_1000(n: int) -> str:
    if n < 100:
        return _te_below_100(n)
    h, r = divmod(n, 100)
    if h == 1:
        return "వంద" if r == 0 else f"నూట {_te_below_100(r)}"
    return f"{_TE_UNITS[h]} వందలు" if r == 0 else f"{_TE_UNITS[h]} వందల {_te_below_100(r)}"


def _te_scale(n: int, size: int, one: str, many_end: str, many_join: str, below) -> str:
    q, r = divmod(n, size)
    head = one if q == 1 else f"{_te_number(q)} {many_end if r == 0 else many_join}"
    return head if r == 0 else f"{head} {below(r)}"


def _te_number(n: int) -> str:
    if n < 1000:
        return _te_below_1000(n)
    if n < 100_000:
        return _te_scale(n, 1000, "వెయ్యి", "వేలు", "వేల", _te_below_1000)
    if n < 10_000_000:
        return _te_scale(n, 100_000, "లక్ష", "లక్షలు", "లక్షల", _te_number)
    return _te_scale(n, 10_000_000, "కోటి", "కోట్లు", "కోట్ల", _te_number)


def _hi_number(n: int) -> str:
    if n < 100:
        return _HI_0_99[n]
    for size, word in ((10_000_000, "करोड़"), (100_000, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= size:
            q, r = divmod(n, size)
            return f"{_hi_number(q)} {word}" + (f" {_hi_number(r)}" if r else "")
    return _HI_0_99[n]


def number_words(digits: str, lang: str) -> str:
    """Spoken form of a run of digits (optionally with one decimal point) in Telugu or Hindi."""
    say = _te_number if lang == "te" else _hi_number
    whole, _, frac = digits.partition(".")
    if len(whole) > 9 or (len(whole) > 1 and whole.startswith("0")):     # phone numbers, codes: digit by digit
        out = " ".join(say(int(d)) for d in whole)
    else:
        out = say(int(whole))
    if frac:
        out += f" {_WORDS[lang]['point']} " + " ".join(say(int(d)) for d in frac)
    return out


_NUM = re.compile(r"(₹\s*)?(\d[\d,]*(?:\.\d+)?)(\s*%)?")


def _numbers_to_words(text: str, lang: str) -> str:
    def repl(m):
        raw = m.group(2).rstrip(",")
        tail = m.group(2)[len(raw):]
        digits = re.sub(r"(?<=\d),(?=\d)", "", raw)
        words = number_words(digits, lang)
        if m.group(3):
            words += f" {_WORDS[lang]['percent']}"
        if m.group(1):
            words += f" {_WORDS[lang]['rupees']}"
        return f" {words} {tail}"
    text = re.sub(r"(?<=\d):(?=\d)", " ", text)            # 5:30 -> 5 30
    return _NUM.sub(repl, text)


# ------------------------------------------------------------------ text preparation

_LONG_PAUSE = re.compile(r"[.!?।॥\n]+")
_SHORT_PAUSE = re.compile(r"[,;:–—]+")


def prepare(text: str, lang: str, vocab: Dict[str, int]) -> Tuple[List[Tuple[str, float]], List[str]]:
    """(chunks as (text, pause seconds after), characters the voice cannot say)."""
    text = _numbers_to_words(text.replace("‌", "").replace("‍", ""), lang)
    chunks: List[Tuple[str, float]] = []
    skipped: List[str] = []
    for sentence in _LONG_PAUSE.split(text):
        parts = _SHORT_PAUSE.split(sentence)
        for i, part in enumerate(parts):
            kept = []
            for ch in part.lower():
                if ch in vocab or ch == " ":
                    kept.append(ch)
                elif not ch.isspace() and ch not in "\"'“”‘’()[]{}" and ch not in skipped:
                    skipped.append(ch)
            words = " ".join("".join(kept).split())
            if any(ch != " " and ch not in "-'_" for ch in words):
                for piece in _split_long(words):
                    chunks.append((piece, 0.12 if i < len(parts) - 1 else 0.35))
    return _join_single_words(chunks), skipped


def _join_single_words(chunks: List[Tuple[str, float]]) -> List[Tuple[str, float]]:
    """The voices garble a word spoken on its own ("सुप्रभात।" alone was heard as "चुप रह", but is clear inside a
    sentence), so a one-word piece is read together with the next piece (or the previous one, at the end)."""
    out: List[Tuple[str, float]] = []
    carry = ""
    for text, pause in chunks:
        text = f"{carry} {text}".strip() if carry else text
        carry = ""
        if len(text.split(" ")) == 1:
            carry = text
            continue
        out.append((text, pause))
    if carry:
        if out:
            out[-1] = (f"{out[-1][0]} {carry}", out[-1][1])
        else:
            out.append((carry, 0.35))
    return out


def _split_long(words: str, limit: int = 300) -> List[str]:
    out, cur = [], ""
    for w in words.split(" "):
        if cur and len(cur) + 1 + len(w) > limit:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    return out + ([cur] if cur else [])


# ------------------------------------------------------------------ synthesis


class TTSError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class TranslatorVoices:
    def __init__(self):
        self._models: Dict[str, tuple] = {}
        self._load_lock = threading.Lock()
        self._synth_lock = threading.Lock()
        self._cache: "OrderedDict[Tuple[str, str], dict]" = OrderedDict()
        self._cache_lock = threading.Lock()

    @staticmethod
    def model_dir(lang: str) -> str:
        root = settings.TTS_MODEL_DIR or os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "models", "tts"))
        return os.path.join(root, VOICES[lang])

    def installed(self, lang: str) -> bool:
        d = self.model_dir(lang) if lang in VOICES else None
        return bool(d) and all(os.path.exists(os.path.join(d, f)) for f in ("config.json", "model.safetensors", "vocab.json"))

    def available_languages(self) -> List[str]:
        return [lang for lang in VOICES if self.installed(lang)]

    def _model(self, lang: str):
        with self._load_lock:
            if lang not in self._models:
                if not self.installed(lang):
                    raise TTSError(503, "voice_missing", f"The server's {lang} voice is not installed.")
                try:
                    import torch  # noqa: F401
                    from transformers import AutoTokenizer, VitsModel
                    started = time.time()
                    d = self.model_dir(lang)
                    tok = AutoTokenizer.from_pretrained(d)
                    model = VitsModel.from_pretrained(d).eval()
                    self._models[lang] = (tok, model, tok.get_vocab())
                    logger.info(f"Translator voice {VOICES[lang]} loaded in {time.time() - started:.1f}s.")
                except Exception as e:
                    logger.error(f"Could not load translator voice {VOICES[lang]}: {type(e).__name__}: {e}")
                    raise TTSError(503, "voice_failed", "The server voice could not be loaded.")
            return self._models[lang]

    def synthesize(self, text: str, lang: str) -> dict:
        """WAV audio (base64) of text in Telugu or Hindi, with what was skipped. Raises TTSError."""
        text = (text or "").strip()
        if not text:
            raise TTSError(422, "empty_text", "There is no text to read aloud.")
        if len(text) > MAX_TTS_TEXT:
            raise TTSError(413, "text_too_long", f"Text to read aloud is limited to {MAX_TTS_TEXT} characters.")
        if lang not in VOICES:
            raise TTSError(422, "unsupported_language", "The server voice speaks Telugu and Hindi only.")
        key = (lang, text)
        with self._cache_lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return {**self._cache[key], "cached": True}

        import numpy as np
        import torch
        tok, model, vocab = self._model(lang)
        chunks, skipped = prepare(text, lang, vocab)
        if not chunks:
            raise TTSError(422, "nothing_to_speak",
                           f"The {'Telugu' if lang == 'te' else 'Hindi'} voice cannot pronounce any of this text.")
        rate = model.config.sampling_rate
        started = time.time()
        pieces = [np.zeros(int(0.05 * rate), dtype=np.float32)]
        with self._synth_lock, torch.no_grad():
            model.speaking_rate = settings.TTS_SPEAKING_RATE
            for chunk, pause in chunks:
                torch.manual_seed(0)                      # repeatable audio for the same text
                inputs = tok(chunk, return_tensors="pt")
                if inputs["input_ids"].shape[-1] < 2:
                    continue
                wav = model(**inputs).waveform[0].cpu().numpy().astype(np.float32)
                pieces += [wav, np.zeros(int(pause * rate), dtype=np.float32)]
        audio = np.concatenate(pieces)
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        if peak > 0.98:
            audio = audio * (0.98 / peak)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((audio * 32767).astype("<i2").tobytes())
        result = {
            "audio_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
            "format": "wav",
            "sample_rate": rate,
            "duration_seconds": round(len(audio) / rate, 2),
            "synthesis_seconds": round(time.time() - started, 2),
            "language": lang,
            "engine": ENGINE_LABEL,
            "voice": VOICES[lang],
            "spoken_text": " ".join(c for c, _ in chunks),
            "skipped_characters": skipped,
            "cached": False,
        }
        with self._cache_lock:
            self._cache[key] = result
            while len(self._cache) > 48:
                self._cache.popitem(last=False)
        return result


translator_voices = TranslatorVoices()
