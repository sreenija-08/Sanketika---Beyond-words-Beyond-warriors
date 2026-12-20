"""Telugu speech in the translator: Whisper identifies the language (real model, real audio), Gemini writes it down.
Gemini is never called from tests: its boundary (ai_assistant_service._generate_with_gemini) is replaced and the test
checks what would be sent (the real recording as 16 kHz Ogg/Opus) and how every kind of answer is handled. Real Gemini transcription of
Telugu was verified separately (see PROJECT_PROGRESS.md)."""
import base64
import io
import json
import time
import wave

import pytest
from fastapi.testclient import TestClient

from app.api import translator as tr_api
from app.main import app
from app.services import translation_service as ts
from app.services import translator_speech as tsp
from app.services.ai_assistant_service import ai_assistant_service
from app.services.speech_service import speech_service
from app.services.tts_service import translator_voices

client = TestClient(app)
PW = "TranslatorPass#2026"
TELUGU = "నాకు నీళ్ళు కావాలి. డాక్టర్ ఎక్కడ ఉన్నారు?"


def _user(tag):
    email = f"tsp_{tag}_{int(time.time() * 1000)}@sanketika.ai"
    assert client.post("/api/auth/register", json={"name": f"Tsp {tag.title()}", "email": email, "password": PW,
                                                   "password_confirmation": PW}).status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": PW})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _reset_limits():
    tr_api._calls.clear()
    yield
    tr_api._calls.clear()


@pytest.fixture(scope="module")
def telugu_wav():
    """Real Telugu speech, made with the offline Telugu voice."""
    if "te" not in translator_voices.available_languages():
        pytest.skip("Telugu voice not installed")
    return base64.b64decode(translator_voices.synthesize(TELUGU, "te")["audio_base64"])


@pytest.fixture()
def gemini(monkeypatch):
    """Gemini boundary: records what is sent; answers with whatever the test sets in .answer."""
    state = {"sent": [], "answer": json.dumps({"language": "te", "transcript": TELUGU})}

    def fake(content, timeout=None, budget=None, generation_config=None):
        state["sent"].append(content)
        state["timeout"] = (timeout, budget)
        state["config"] = generation_config
        if isinstance(state["answer"], Exception):
            raise state["answer"]
        return state["answer"], "test-model"
    monkeypatch.setattr(ai_assistant_service, "_generate_with_gemini", fake)
    monkeypatch.setattr(ai_assistant_service, "is_gemini_active", lambda: True)
    # translation step (separate boundary)
    monkeypatch.setattr(ts, "_gemini", lambda text, s, t: ({"en": "I want water. Where is the doctor?", "hi": "मुझे पानी चाहिए।",
                                                            "te": TELUGU}[t], "test-model"))
    monkeypatch.setattr(ts, "configured_engines", lambda: ["gemini"])
    return state


def _post(h, wav, **data):
    return client.post("/api/v1/translator/speech", headers=h, files={"audio_file": ("rec.wav", wav, "audio/wav")},
                       data={"target_lang": "en", "save": "false", **data})


def _sent_audio(state):
    prompt, part = state["sent"][-1]
    assert "Telugu" in prompt and part["mime_type"] == "audio/ogg"
    return part["data"]


def test_chosen_telugu_goes_to_gemini_not_whisper(gemini, telugu_wav, monkeypatch):
    monkeypatch.setattr(tsp, "transcribe_whisper",
                        lambda *a, **k: pytest.fail("Whisper must not transcribe Telugu"))
    r = _post(_user("chosen"), telugu_wav, source_lang="te")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["source_text"] == TELUGU and b["source_lang"] == "te" and b["transcript_language"] == "te"
    assert b["translated_text"] == "I want water. Where is the doctor?" and b["speech_engine"] == "Gemini (test-model)"
    assert b["speech_confidence"] is None and b["detected"] is False
    data = _sent_audio(gemini)
    # the real recording, converted once to Ogg/Opus: an order of magnitude smaller than the WAV it came from
    assert data[:4] == b"OggS" and 1000 < len(data) < len(telugu_wav) / 4
    assert gemini["timeout"] == (20.0, 28.0)                       # speech-specific limits, not the 30 s / 45 s chat ones
    assert gemini["config"] == {"response_mime_type": "application/json", "temperature": 0}


def test_auto_detects_telugu_with_real_whisper(gemini, telugu_wav, monkeypatch):
    if speech_service.whisper_model is None:
        pytest.skip("Whisper model not loaded")
    monkeypatch.setattr(tsp, "transcribe_whisper",
                        lambda *a, **k: pytest.fail("Whisper must not transcribe Telugu"))
    r = _post(_user("auto"), telugu_wav, source_lang="auto")
    assert r.status_code == 200, r.text
    assert r.json()["source_lang"] == "te" and r.json()["detected"] is True and len(gemini["sent"]) == 1


@pytest.mark.parametrize("answer,code", [
    (json.dumps({"language": "te", "transcript": "PHP pankik it prapr pilen"}), "unclear_speech"),   # wrong script
    (json.dumps({"language": "none", "transcript": ""}), "no_speech"),
    (json.dumps({"language": "te", "transcript": "..."}), "no_speech"),
    ("I am sorry, I cannot help with that.", "engine_bad_answer"),
])
def test_bad_transcripts_are_never_translated(gemini, telugu_wav, monkeypatch, answer, code):
    monkeypatch.setattr(ts, "translate", lambda *a: pytest.fail("must not translate"))
    gemini["answer"] = answer
    r = _post(_user("bad"), telugu_wav, source_lang="te", save="true")
    assert r.json()["code"] == code and r.status_code in (422, 502)
    assert "source_text" not in r.json()


def test_other_language_heard_is_reported_as_that_language(gemini, telugu_wav):
    gemini["answer"] = json.dumps({"language": "hi", "transcript": "मुझे पानी चाहिए"})
    b = _post(_user("hindi"), telugu_wav, source_lang="te").json()
    assert b["source_lang"] == "hi" and b["source_text"] == "मुझे पानी चाहिए"


def test_gemini_missing_or_failing(gemini, telugu_wav, monkeypatch):
    h = _user("fail")
    gemini["answer"] = RuntimeError("429 Resource has been exhausted (quota)")
    assert _post(h, telugu_wav, source_lang="te").json()["code"] == "engine_quota"
    gemini["answer"] = TimeoutError("slow")
    assert _post(h, telugu_wav, source_lang="te").json()["code"] == "speech_failed"
    monkeypatch.setattr(ai_assistant_service, "is_gemini_active", lambda: False)
    r = _post(h, telugu_wav, source_lang="te")
    assert r.status_code == 503 and r.json()["code"] == "speech_engine_missing"


@pytest.mark.parametrize("heard", ["मुझे पानी चाहिए डॉक्टर कहाँ", "the the the the the the the the"])
def test_whisper_nonsense_is_not_translated(gemini, telugu_wav, monkeypatch, heard):
    """Whisper's failure modes (wrong script; one word repeated) are refused for English, the language it still handles."""
    monkeypatch.setattr(tsp, "transcribe_whisper", lambda *a, **k: (heard, 60, "small", 5))
    monkeypatch.setattr(ts, "translate", lambda *a: pytest.fail("must not translate"))
    r = _post(_user("whisper"), telugu_wav, source_lang="en")
    assert r.status_code == 422 and r.json()["code"] == "unclear_speech"


def test_capabilities_say_which_engine_hears_which_language(monkeypatch):
    c = client.get("/api/v1/translator/capabilities", headers=_user("caps")).json()["speech_recognition"]
    assert c["engines"] == {"en": "Whisper", "te": "Gemini", "hi": "Gemini"} and c["sent_to_google"] == ["te", "hi"]
    assert c["gemini_ready"] is False                              # tests run without a Gemini key
