"""Translator speech pipeline: one conversion per recording, silence / short / unreadable recordings refused before any
engine runs, the transcript-only route, Whisper loop detection and the speech fields of /translate.
Gemini is never called (its boundary is replaced); Whisper runs for real where a test says so."""
import base64
import io
import json
import time
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import translator as tr_api
from app.core.config import settings
from app.main import app
from app.services import translation_service as ts
from app.services import translator_speech as tsp
from app.services.ai_assistant_service import ai_assistant_service
from app.services.speech_service import speech_service
from app.services.tts_service import translator_voices

client = TestClient(app)
PW = "TranslatorPass#2026"
HINDI = "मुझे पानी चाहिए। डॉक्टर कहाँ हैं?"
TELUGU = "నాకు నీళ్ళు కావాలి. డాక్టర్ ఎక్కడ ఉన్నారు?"


def _user(tag):
    email = f"tpipe_{tag}_{int(time.time() * 1000)}@sanketika.ai"
    assert client.post("/api/auth/register", json={"name": f"Tpipe {tag.title()}", "email": email, "password": PW,
                                                   "password_confirmation": PW}).status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": PW})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _reset_limits():
    for d in (tr_api._calls, tr_api._tts_calls, tr_api._stt_calls):
        d.clear()
    yield
    for d in (tr_api._calls, tr_api._tts_calls, tr_api._stt_calls):
        d.clear()


def _wav(samples: np.ndarray, rate=16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


@pytest.fixture(scope="module")
def hindi_wav():
    if "hi" not in translator_voices.available_languages():
        pytest.skip("Hindi voice not installed")
    return base64.b64decode(translator_voices.synthesize(HINDI, "hi")["audio_base64"])


@pytest.fixture(scope="module")
def telugu_wav():
    if "te" not in translator_voices.available_languages():
        pytest.skip("Telugu voice not installed")
    return base64.b64decode(translator_voices.synthesize(TELUGU, "te")["audio_base64"])


# ------------------------------------------------------------------ prepare (one FFmpeg run)

def test_prepare_decodes_once_into_whisper_samples_and_gemini_ogg(hindi_wav, monkeypatch):
    import subprocess
    runs = []
    real = subprocess.run
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: runs.append(a[0]) or real(*a, **k))
    rec = tsp.prepare(hindi_wav, ".wav")
    assert len(runs) == 1, "one FFmpeg process per recording"
    assert rec.samples.dtype == np.float32 and abs(len(rec.samples) / 16000 - rec.seconds) < 0.01 and rec.seconds > 1
    assert rec.ogg[:4] == b"OggS" and len(rec.ogg) < len(rec.wav) / 4      # small upload for Gemini
    with wave.open(io.BytesIO(rec.wav)) as w:
        assert (w.getframerate(), w.getnchannels()) == (16000, 1)
    assert rec.convert_ms >= 0


@pytest.mark.parametrize("make,code", [
    (lambda: _wav(np.zeros(16000 * 2, np.float32)), "no_speech"),                              # 2 s of silence
    (lambda: _wav(np.random.default_rng(0).normal(0, 0.0005, 16000 * 2).astype(np.float32)), "no_speech"),  # hiss
    (lambda: _wav(np.random.default_rng(1).normal(0, 0.05, 16000 * 3).astype(np.float32)), "no_speech"),    # loud fan
    (lambda: _wav((0.1 * np.sin(np.arange(48000) * 2 * np.pi * 50 / 16000)).astype(np.float32)), "no_speech"),  # hum
    (lambda: _wav(0.3 * np.sin(np.linspace(0, 200, 3200)).astype(np.float32)), "too_short"),  # 0.2 s
    (lambda: b"this is not audio at all" * 50, "unreadable_audio"),
])
def test_prepare_refuses_recordings_that_hold_no_speech(make, code):
    with pytest.raises(tsp.SpeechInputError) as e:
        tsp.prepare(make(), ".wav")
    assert e.value.code == code and e.value.status == 422


def test_quiet_and_noisy_speech_are_not_mistaken_for_silence(hindi_wav):
    """A quiet microphone (peak about 0.01 of full scale) or loud background noise must not be refused as silence."""
    x = tsp.prepare(hindi_wav, ".wav").samples
    quiet = x * (0.01 / float(np.max(np.abs(x))))
    assert tsp.prepare(_wav(quiet), ".wav").seconds > 1
    noise = np.random.default_rng(2).normal(0, 1, len(x)).astype(np.float32)
    noisy = x + noise * np.sqrt(np.mean(x ** 2) / np.mean(noise ** 2))      # 0 dB SNR
    assert tsp.prepare(_wav(noisy), ".wav").seconds > 1


@pytest.mark.parametrize("raw,expected", [
    ('{"language": "hi", "transcript": "मुझे पानी चाहिए"}', ("मुझे पानी चाहिए", "hi")),
    ('```json\n{"language": "te", "transcript": "నమస్కారం"}\n```', ("నమస్కారం", "te")),
    # seen from Gemini: Devanagari as \\u escapes with one malformed (3 hex digits): the bad escape is dropped
    ('{"language": "hi", "transcript": "\\u092e\\u0947\\u091c\\u0930 \\u091\\u0940"}', ("मेजर ी", "hi")),
    ('{"language": "hi", "transcript": "वह बोला \\"हाँ\\""}', ('वह बोला "हाँ"', "hi")),
    ("I am sorry, I cannot help with that.", None),
])
def test_gemini_transcript_answers_are_parsed_strictly_then_leniently(raw, expected):
    assert ts._parse_transcript_answer(raw) == expected


def test_looks_degenerate():
    assert tsp.looks_degenerate("प्रदा प्रदा प्रदा प्रदा प्रदा प्रदा प्रदा प्रदा")
    assert tsp.looks_degenerate("तो तो तो तो तो तो")
    assert tsp.looks_degenerate("ab cd ab cd ab cd ab cd ab cd")
    assert not tsp.looks_degenerate("मेरी ट्रेन पाँच बजे है और टिकट एक हजार रुपये का है।")
    assert not tsp.looks_degenerate("Where is the nearest pharmacy? I need medicine.")
    assert not tsp.looks_degenerate("no no")


def test_real_whisper_decode_is_capped_and_returns_confidence(hindi_wav):
    if speech_service.whisper_model is None:
        pytest.skip("Whisper model not loaded")
    rec = tsp.prepare(hindi_wav, ".wav")
    text, conf, label, ms = tsp.transcribe_whisper(rec, "hi", None)          # the always-loaded model
    assert isinstance(text, str) and label == settings.WHISPER_MODEL_SIZE and ms > 0
    assert conf is None or 50 <= conf <= 99
    assert len(text) < 14 * rec.seconds * 6                                  # bounded output, no runaway loop


def test_language_id_uses_the_loaded_model(telugu_wav, hindi_wav, monkeypatch):
    if speech_service.whisper_model is None:
        pytest.skip("Whisper model not loaded")
    monkeypatch.setattr(speech_service, "model_for", lambda *a: pytest.fail("language id must not load the large model"))
    assert tsp.identify_language(tsp.prepare(telugu_wav, ".wav"), ["en", "te", "hi"])[0] == "te"
    assert tsp.identify_language(tsp.prepare(hindi_wav, ".wav"), ["en", "te", "hi"])[0] == "hi"


# ------------------------------------------------------------------ /speech/transcribe

@pytest.fixture()
def gemini(monkeypatch):
    state = {"sent": [], "answer": json.dumps({"language": "te", "transcript": TELUGU})}

    def fake(content, timeout=None, budget=None, generation_config=None):
        state["sent"].append(content)
        return state["answer"], "test-model"
    monkeypatch.setattr(ai_assistant_service, "_generate_with_gemini", fake)
    monkeypatch.setattr(ai_assistant_service, "is_gemini_active", lambda: True)
    return state


def _transcribe(h, audio, source="auto"):
    return client.post("/api/v1/translator/speech/transcribe", headers=h,
                       files={"audio_file": ("rec.wav", audio, "audio/wav")}, data={"source_lang": source})


def test_transcribe_returns_the_transcript_without_translating(gemini, telugu_wav, monkeypatch):
    monkeypatch.setattr(ts, "translate", lambda *a: pytest.fail("transcribe must not translate"))
    r = _transcribe(_user("tr"), telugu_wav, "te")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["transcript"] == TELUGU and b["language"] == "te" and b["detected"] is False
    assert b["engine"] == "Gemini (test-model)" and b["sent_to_google"] is True and b["audio_seconds"] > 1
    assert {"prepare_ms", "transcribe_ms", "total_ms"} <= set(b["timings"])
    assert gemini["sent"][0][1]["mime_type"] == "audio/ogg"


def test_transcribe_hindi_goes_to_gemini_in_devanagari(gemini, hindi_wav, monkeypatch):
    """Hindi, detected or chosen: Gemini writes it down (told to use Devanagari, never Urdu or Latin); Whisper never runs."""
    if speech_service.whisper_model is None:
        pytest.skip("Whisper model not loaded")
    monkeypatch.setattr(tsp, "transcribe_whisper", lambda *a, **k: pytest.fail("Whisper must not transcribe Hindi"))
    gemini["answer"] = json.dumps({"language": "hi", "transcript": HINDI})
    h = _user("hi")
    for source, detected in (("auto", True), ("hi", False)):
        b = _transcribe(h, hindi_wav, source).json()
        assert b["transcript"] == HINDI and b["language"] == "hi" and b["detected"] is detected
        assert b["engine"] == "Gemini (test-model)" and b["sent_to_google"] is True and b["confidence"] is None
    assert "identify_ms" in _transcribe(h, hindi_wav, "auto").json()["timings"]
    prompt, part = gemini["sent"][-1]
    assert "Hindi" in prompt and "Devanagari" in prompt and "never in Urdu" in prompt and part["mime_type"] == "audio/ogg"


@pytest.mark.parametrize("answer,code", [
    ({"language": "hi", "transcript": "مجھے پانی چاہیے۔ ڈاکٹر کہاں ہیں؟"}, "unclear_speech"),     # Urdu script
    ({"language": "hi", "transcript": "mujhe paani chahiye. doctor kahan hain?"}, "unclear_speech"),  # Latin transliteration
    ({"language": "none", "transcript": ""}, "no_speech"),
    ({"language": "hi", "transcript": "।।"}, "no_speech"),
])
def test_hindi_transcripts_not_in_devanagari_are_never_translated(gemini, hindi_wav, monkeypatch, answer, code):
    monkeypatch.setattr(ts, "translate", lambda *a: pytest.fail("must not translate"))
    gemini["answer"] = json.dumps(answer, ensure_ascii=False)
    r = client.post("/api/v1/translator/speech", headers=_user("urdu"), files={"audio_file": ("rec.wav", hindi_wav, "audio/wav")},
                    data={"source_lang": "hi", "target_lang": "en", "save": "false"})
    assert r.status_code == 422 and r.json()["code"] == code and "source_text" not in r.json()


def test_hindi_numbers_in_devanagari_are_accepted(gemini, hindi_wav):
    gemini["answer"] = json.dumps({"language": "hi", "transcript": "मेरी ट्रेन 5 बजे है और टिकट 1250 रुपये का है।"})
    b = _transcribe(_user("num"), hindi_wav, "hi").json()
    assert b["transcript"].startswith("मेरी ट्रेन 5 बजे")


def test_english_speech_still_uses_whisper(gemini, hindi_wav, monkeypatch):
    monkeypatch.setattr(tsp, "transcribe_whisper", lambda rec, lang, size: ("Where is the doctor?", 88, "small", 900))
    b = _transcribe(_user("en"), hindi_wav, "en").json()
    assert b["engine"] == "Whisper (small)" and b["sent_to_google"] is False and b["confidence"] == 88 and gemini["sent"] == []


@pytest.mark.parametrize("target,expected,engine", [
    ("te", "నాకు నీళ్ళు కావాలి. డాక్టర్ ఎక్కడ ఉన్నారు?", "gemini"),
    ("en", "I want water. Where is the doctor?", "gemini"),
    ("hi", HINDI, "none"),                                     # same language: shown as heard, nothing to translate
])
def test_hindi_speech_to_telugu_english_and_hindi(gemini, hindi_wav, monkeypatch, target, expected, engine):
    gemini["answer"] = json.dumps({"language": "hi", "transcript": HINDI})
    monkeypatch.setattr(ts, "_gemini", lambda text, s, t: ({"te": "నాకు నీళ్ళు కావాలి. డాక్టర్ ఎక్కడ ఉన్నారు?",
                                                            "en": "I want water. Where is the doctor?"}[t], "test-model"))
    monkeypatch.setattr(ts, "configured_engines", lambda: ["gemini"])
    h = _user("flow")
    # the page's two steps: transcript first, then /translate with it
    heard = _transcribe(h, hindi_wav, "hi").json()
    b = client.post("/api/v1/translator/translate", headers=h, json={"text": heard["transcript"], "source_lang": heard["language"],
                    "target_lang": target, "mode": "speech", "input_type": "speech"}).json()
    assert b["source_text"] == HINDI and b["translated_text"] == expected and b["engine"] == engine and b["input_type"] == "speech"
    # the one-call route gives the same
    b = client.post("/api/v1/translator/speech", headers=h, files={"audio_file": ("rec.wav", hindi_wav, "audio/wav")},
                    data={"source_lang": "auto", "target_lang": target, "save": "false"}).json()
    assert b["translated_text"] == expected and b["speech_engine"] == "Gemini (test-model)" and b["source_lang"] == "hi"


def test_transcribe_refuses_silence_and_empty_uploads(gemini):
    h = _user("sil")
    r = _transcribe(h, _wav(np.zeros(16000 * 2, np.float32)), "te")
    assert r.status_code == 422 and r.json()["code"] == "no_speech" and gemini["sent"] == []
    r = _transcribe(h, b"", "te")
    assert r.status_code == 422 and r.json()["code"] == "empty_audio"


def test_transcribe_refuses_whisper_loops(gemini, hindi_wav, monkeypatch):
    monkeypatch.setattr(tsp, "transcribe_whisper", lambda *a: ("so so so so so so so so", 55, "small", 10))
    r = _transcribe(_user("loop"), hindi_wav, "en")
    assert r.status_code == 422 and r.json()["code"] == "unclear_speech"


def test_transcribe_needs_sign_in_and_is_rate_limited(gemini, telugu_wav, monkeypatch):
    assert _transcribe({}, telugu_wav, "te").status_code == 401
    monkeypatch.setattr(tr_api, "PER_MINUTE", 2)
    h = _user("rate")
    assert [_transcribe(h, telugu_wav, "te").status_code for _ in range(3)] == [200, 200, 429]


# ------------------------------------------------------------------ /translate after a transcript

def test_translate_records_speech_input_and_reports_timing(monkeypatch):
    monkeypatch.setattr(ts, "_gemini", lambda text, s, t: ("I want water.", "test-model"))
    monkeypatch.setattr(ts, "configured_engines", lambda: ["gemini"])
    h = _user("tx")
    r = client.post("/api/v1/translator/translate", headers=h, json={
        "text": TELUGU, "source_lang": "te", "target_lang": "en", "mode": "speech", "input_type": "speech", "speech_confidence": 77})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["input_type"] == "speech" and b["speech_confidence"] == 77 and b["timings"]["translate_ms"] >= 0
    saved = client.get("/api/v1/translator/history", headers=h).json()
    assert saved[-1]["input_type"] == "speech"
    # typed text keeps input_type "text" and never carries a confidence
    b = client.post("/api/v1/translator/translate", headers=h, json={
        "text": TELUGU, "source_lang": "te", "target_lang": "en", "speech_confidence": 77}).json()
    assert b["input_type"] == "text" and b["speech_confidence"] is None


def test_warm_up_is_off_in_tests_and_runs_once(monkeypatch):
    assert tsp.warm_up_async() is False                       # TRANSLATOR_WARMUP=0 in conftest
    started = []
    monkeypatch.setattr(settings, "TRANSLATOR_WARMUP", True)
    monkeypatch.setattr(tsp, "_warm_started", False)
    monkeypatch.setattr(tsp.threading, "Thread", lambda **k: type("T", (), {"start": lambda self: started.append(k["name"])})())
    assert tsp.warm_up_async() is True and tsp.warm_up_async() is False and started == ["translator-warmup"]
