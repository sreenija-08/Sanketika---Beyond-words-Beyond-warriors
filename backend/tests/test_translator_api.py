"""Universal Translator API. External engines are never called from tests: the engine functions are replaced at
the boundary to check the plumbing and the safety checks; real translations were verified separately (see
PROJECT_PROGRESS.md). Speech recognition uses the real Whisper model on a real synthesized English recording."""
import io
import os
import tempfile
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import translator as tr_api
from app.core.config import settings
from app.main import app
from app.services import translation_service as ts

client = TestClient(app)
PW = "TranslatorPass#2026"


def _user(tag):
    email = f"tr_{tag}_{int(time.time() * 1000)}@sanketika.ai"
    assert client.post("/api/auth/register", json={"name": f"Tr {tag.title()}", "email": email, "password": PW,
                                                   "password_confirmation": PW}).status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": PW})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _reset_limits():
    tr_api._calls.clear()
    tr_api._tts_calls.clear()
    yield
    tr_api._calls.clear()
    tr_api._tts_calls.clear()


@pytest.fixture()
def fake_gemini(monkeypatch):
    """Stand-in for the Gemini boundary: returns whatever the test queues (or a fixed text per target)."""
    calls = []
    answers = {"te": "నమస్తే, మీరు ఎలా ఉన్నారు?", "hi": "नमस्ते, आप कैसे हैं?", "en": "Hello, how are you?"}

    def fake(text, source, target):
        calls.append((text, source, target))
        return answers[target], "test-model"
    monkeypatch.setattr(ts, "_gemini", fake)
    monkeypatch.setattr(ts, "configured_engines", lambda: ["gemini"])
    return calls


def test_routes_need_sign_in():
    for m, p in (("GET", "/api/v1/translator/capabilities"), ("POST", "/api/v1/translator/translate"),
                 ("POST", "/api/v1/translator/speech"), ("GET", "/api/v1/translator/history"),
                 ("DELETE", "/api/v1/translator/history"), ("DELETE", "/api/v1/translator/history/1"),
                 ("POST", "/api/v1/translator/tts")):
        assert client.request(m, p).status_code in (401, 403), p


def test_script_detection_and_checks():
    assert ts.detect_language("How are you?") == "en"
    assert ts.detect_language("మీరు ఎలా ఉన్నారు?") == "te"
    assert ts.detect_language("आप कैसे हैं?") == "hi"
    assert ts.detect_language("12345 !!") is None
    assert ts.output_matches("నమస్తే", "te") and not ts.output_matches("Namaste", "te")
    assert not ts.output_matches("Naaku neellu", "hi")


def test_no_engine_is_an_error_not_a_translation(monkeypatch):
    monkeypatch.setattr(ts, "configured_engines", lambda: [])
    h = _user("noengine")
    r = client.post("/api/v1/translator/translate", json={"text": "Hello", "target_lang": "te"}, headers=h)
    assert r.status_code == 503 and r.json()["code"] == "no_engine"
    assert client.get("/api/v1/translator/history", headers=h).json() == []


def test_translate_detects_saves_and_reports_engine(fake_gemini):
    h = _user("text")
    r = client.post("/api/v1/translator/translate", headers=h,
                    json={"text": "Hello, how are you?", "target_lang": "te", "conversation_id": "conv-1"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["source_lang"] == "en" and b["detected"] is True and b["engine"] == "gemini"
    assert b["translated_text"] == "నమస్తే, మీరు ఎలా ఉన్నారు?" and b["id"] and b["engine_detail"] == "Gemini (test-model)"
    assert fake_gemini == [("Hello, how are you?", "en", "te")]
    # manual source language wins over detection
    r2 = client.post("/api/v1/translator/translate", headers=h,
                     json={"text": "Namaste", "source_lang": "hi", "target_lang": "en", "save": False})
    assert r2.json()["source_lang"] == "hi" and r2.json()["detected"] is False and r2.json()["id"] is None
    # same language: no engine call
    r3 = client.post("/api/v1/translator/translate", headers=h, json={"text": "Hello", "target_lang": "en"})
    assert r3.json()["engine"] == "none" and r3.json()["translated_text"] == "Hello" and len(fake_gemini) == 2
    hist = client.get("/api/v1/translator/history", headers=h).json()
    assert [e["source_text"] for e in hist] == ["Hello, how are you?", "Hello"]


def test_wrong_language_or_empty_answers_are_rejected(monkeypatch):
    monkeypatch.setattr(ts, "configured_engines", lambda: ["gemini"])
    h = _user("reject")
    for bad in ("Naaku neellu kaavali", "", "   "):
        monkeypatch.setattr(ts, "_gemini", lambda *a, _b=bad: (_b, "test-model"))
        r = client.post("/api/v1/translator/translate", json={"text": "I need water", "target_lang": "te"}, headers=h)
        assert r.status_code == 502 and r.json()["code"] in ("engine_wrong_language", "engine_empty"), bad
    assert client.get("/api/v1/translator/history", headers=h).json() == []


def test_google_is_preferred_key_in_header_and_falls_back_to_gemini(monkeypatch):
    sent = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        sent.update(url=url, headers=headers, json=json)
        return httpx.Response(200, json={"data": {"translations": [{"translatedText": "मुझे पानी चाहिए &amp; खाना"}]}})
    monkeypatch.setattr(settings, "GOOGLE_TRANSLATE_API_KEY", "test-google-key")
    monkeypatch.setattr(settings, "TRANSLATION_ENGINE", "auto")
    monkeypatch.setattr(ts.httpx, "post", fake_post)
    monkeypatch.setattr(ts, "_gemini", lambda *a: ("मुझे पानी चाहिए", "test-model"))
    from app.services.ai_assistant_service import ai_assistant_service
    monkeypatch.setattr(ai_assistant_service, "is_gemini_active", lambda: True)
    assert ts.configured_engines() == ["google", "gemini"]
    r = ts.translate("I need water and food", "auto", "hi")
    assert r["engine"] == "google" and r["translated_text"] == "मुझे पानी चाहिए & खाना"
    assert "key" not in sent["url"] and sent["headers"]["X-Goog-Api-Key"] == "test-google-key"
    assert sent["json"] == {"q": ["I need water and food"], "source": "en", "target": "hi", "format": "text"}

    monkeypatch.setattr(ts.httpx, "post", lambda *a, **k: httpx.Response(403, json={"error": {"message": "API not enabled"}}))
    r = ts.translate("I need water", "en", "hi")
    assert r["engine"] == "gemini"                              # fell back, and says so
    monkeypatch.setattr(settings, "TRANSLATION_ENGINE", "google")
    with pytest.raises(ts.TranslationError) as e:
        ts.translate("I need water", "en", "hi")
    assert e.value.code == "engine_rejected" and "test-google-key" not in e.value.message


def test_validation_and_isolation(fake_gemini):
    a, b = _user("iso_a"), _user("iso_b")
    for body in ({"text": "", "target_lang": "te"}, {"text": "hi", "target_lang": "fr"}, {"text": "x" * 2001, "target_lang": "te"},
                 {"text": "hi", "target_lang": "te", "user_id": 1}, {"text": "hi", "target_lang": "te", "conversation_id": "bad id!"},
                 {"text": "hi", "source_lang": "ta", "target_lang": "te"}):
        assert client.post("/api/v1/translator/translate", json=body, headers=a).status_code == 422, body
    assert client.post("/api/v1/translator/translate", json={"text": "1234", "target_lang": "te"}, headers=a).json()["code"] == "undetectable"
    ea = client.post("/api/v1/translator/translate", json={"text": "Hello A", "target_lang": "hi", "conversation_id": "c1"}, headers=a).json()
    client.post("/api/v1/translator/translate", json={"text": "Hello A2", "target_lang": "hi", "conversation_id": "c2"}, headers=a)
    client.post("/api/v1/translator/translate", json={"text": "Hello B", "target_lang": "hi"}, headers=b)
    assert [e["source_text"] for e in client.get("/api/v1/translator/history", headers=b).json()] == ["Hello B"]
    assert client.delete(f"/api/v1/translator/history/{ea['id']}", headers=b).status_code == 404     # not B's
    assert len(client.get("/api/v1/translator/history", headers=a).json()) == 2
    assert client.delete("/api/v1/translator/history?conversation_id=c2", headers=a).json() == {"deleted": 1}
    assert client.delete(f"/api/v1/translator/history/{ea['id']}", headers=a).status_code == 200
    assert client.get("/api/v1/translator/history", headers=a).json() == []
    assert client.delete("/api/v1/translator/history", headers=b).json() == {"deleted": 1}


def test_rate_limit(fake_gemini, monkeypatch):
    monkeypatch.setattr(tr_api, "PER_MINUTE", 3)
    h = _user("rate")
    codes = [client.post("/api/v1/translator/translate", json={"text": "Hello", "target_lang": "te", "save": False}, headers=h).status_code
             for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def _english_recording() -> bytes:
    """A real English recording made with the server's own (English) Windows voice."""
    pyttsx3 = pytest.importorskip("pyttsx3")
    from app.services import speech_service as ss
    path = os.path.join(tempfile.gettempdir(), f"tr_test_{os.getpid()}.wav")
    with ss._TTS_LOCK:
        eng = pyttsx3.init()
        eng.save_to_file("Where is the nearest railway station?", path)
        eng.runAndWait()
        eng.stop()
    data = open(path, "rb").read()
    os.remove(path)
    return data


def test_speech_uses_real_whisper_and_detects_among_three_languages(fake_gemini):
    from app.services.speech_service import speech_service
    if speech_service.whisper_model is None:
        pytest.skip("Whisper model not loaded")
    h = _user("speech")
    wav = _english_recording()
    r = client.post("/api/v1/translator/speech", headers=h, files={"audio_file": ("rec.wav", wav, "audio/wav")},
                    data={"target_lang": "te", "source_lang": "auto", "mode": "conversation", "speaker": "A", "conversation_id": "talk-1"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["transcript_language"] == "en" and b["source_lang"] == "en" and b["detected"] is True
    assert "station" in b["source_text"].lower() and b["input_type"] == "speech" and b["speaker"] == "A"
    assert b["translated_text"] == "నమస్తే, మీరు ఎలా ఉన్నారు?" and b["speech_confidence"] is not None
    hist = client.get("/api/v1/translator/history?conversation_id=talk-1", headers=h).json()
    assert len(hist) == 1 and hist[0]["mode"] == "conversation"
    # Hub's conversation history is not written by the translator
    from app.database.session import SessionLocal
    from app.models.conversation import ConversationHistory
    db = SessionLocal()
    try:
        assert db.query(ConversationHistory).filter(ConversationHistory.message.contains("railway station")).count() == 0
    finally:
        db.close()


def test_speech_errors(fake_gemini):
    h = _user("speecherr")
    assert client.post("/api/v1/translator/speech", headers=h, files={"audio_file": ("a.webm", b"", "audio/webm")},
                       data={"target_lang": "te"}).json()["code"] == "empty_audio"
    assert client.post("/api/v1/translator/speech", headers=h, files={"audio_file": ("a.webm", b"x", "audio/webm")},
                       data={"target_lang": "fr"}).status_code == 422


def test_capabilities_reports_reality(monkeypatch):
    h = _user("caps")
    c = client.get("/api/v1/translator/capabilities", headers=h).json()
    assert c["languages"] == {"en": "English", "te": "Telugu", "hi": "Hindi"}
    assert c["translation_engines"] == []          # tests blank the Gemini key and have no Google key
    assert c["google_translate_configured"] is False
    assert set(c["server_tts_languages"]) <= {"en", "te", "hi"}
    assert "GOOGLE_TRANSLATE_API_KEY" not in str(c) or c["google_translate_configured"] is False
