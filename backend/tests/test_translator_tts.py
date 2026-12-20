"""Translator read-aloud (POST /api/v1/translator/tts). Uses the real offline MMS-TTS voices from backend/models/tts;
nothing is mocked. Whether the audio is intelligible Telugu/Hindi was checked separately by blind transcription
(see PROJECT_PROGRESS.md) - these tests check the audio is real, in the right voice, and that nothing is hidden."""
import base64
import io
import time
import wave

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import translator as tr_api
from app.main import app
from app.services import tts_service
from app.services.tts_service import number_words, translator_voices

client = TestClient(app)
PW = "TranslatorPass#2026"
needs_voices = pytest.mark.skipif(not translator_voices.available_languages(),
                                  reason="MMS-TTS voices not installed in backend/models/tts")


def _user(tag):
    email = f"tts_{tag}_{int(time.time() * 1000)}@sanketika.ai"
    assert client.post("/api/auth/register", json={"name": f"Tts {tag.title()}", "email": email, "password": PW,
                                                   "password_confirmation": PW}).status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": PW})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _reset_limits():
    tr_api._tts_calls.clear()
    yield
    tr_api._tts_calls.clear()


def _pcm(audio_b64):
    with wave.open(io.BytesIO(base64.b64decode(audio_b64))) as w:
        assert (w.getnchannels(), w.getsampwidth()) == (1, 2)
        return w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768


def test_number_words():
    assert number_words("5", "te") == "ఐదు"
    assert number_words("15", "te") == "పదిహేను"
    assert number_words("100", "te") == "వంద"
    assert number_words("150", "te") == "నూట యాభై"
    assert number_words("250", "te") == "రెండు వందల యాభై"
    assert number_words("1000", "te") == "వెయ్యి"
    assert number_words("2025", "te") == "రెండు వేల ఇరవై ఐదు"
    assert number_words("200000", "te") == "రెండు లక్షలు"
    assert number_words("10000000", "te") == "కోటి"
    assert number_words("3.5", "te") == "మూడు పాయింట్ ఐదు"
    assert number_words("5", "hi") == "पाँच"
    assert number_words("47", "hi") == "सैंतालीस"
    assert number_words("99", "hi") == "निन्यानबे"
    assert number_words("1250", "hi") == "एक हज़ार दो सौ पचास"
    assert number_words("250000", "hi") == "दो लाख पचास हज़ार"
    assert number_words("09876", "hi") == "शून्य नौ आठ सात छह"          # codes / phone numbers digit by digit


@needs_voices
def test_prepare_speaks_numbers_and_reports_unsayable_characters():
    _, _, vocab = translator_voices._model("te")
    chunks, skipped = tts_service.prepare("టికెట్ ధర ₹250. Gate B, 10:30 కి.", "te", vocab)
    spoken = " ".join(c for c, _ in chunks)
    assert "రెండు వందల యాభై రూపాయలు" in spoken and "పది ముప్పై" in spoken
    assert not any(ch.isdigit() for ch in spoken)
    assert set(skipped) >= {"g", "a", "t", "e", "b"}                   # Latin letters are reported, not hidden
    one_word, _ = tts_service.prepare("సుప్రభాతం. మీరు ఎలా ఉన్నారు?", "te", vocab)
    assert len(one_word) == 1 and one_word[0][0].startswith("సుప్రభాతం ")   # a lone word is read with its neighbour


def test_tts_validation():
    h = _user("val")
    for body in ({"text": "", "lang": "te"}, {"text": "hi", "lang": "ta"}, {"text": "x" * 3001, "lang": "te"},
                 {"text": "hi", "lang": "te", "voice": "x"}):
        assert client.post("/api/v1/translator/tts", json=body, headers=h).status_code == 422, body


@needs_voices
@pytest.mark.parametrize("lang,text", [("te", "నాకు నీళ్ళు కావాలి. టికెట్ ధర ₹250."),
                                       ("hi", "मुझे पानी चाहिए। टिकट 1,250 रुपये का है।")])
def test_real_audio_in_the_right_voice(lang, text):
    h = _user(f"real{lang}")
    r = client.post("/api/v1/translator/tts", json={"text": text, "lang": lang}, headers=h)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["engine"] == "Meta MMS-TTS (offline)" and d["voice"] == {"te": "mms-tts-tel", "hi": "mms-tts-hin"}[lang]
    assert d["language"] == lang and d["skipped_characters"] == [] and d["cached"] is False
    rate, pcm = _pcm(d["audio_base64"])
    assert rate == 16000 and abs(len(pcm) / rate - d["duration_seconds"]) < 0.05
    assert 2.0 < d["duration_seconds"] < 15
    voiced = np.abs(pcm) > 0.02
    assert voiced.mean() > 0.2 and np.abs(pcm).max() > 0.2            # real speech energy, not silence
    again = client.post("/api/v1/translator/tts", json={"text": text, "lang": lang}, headers=h).json()
    assert again["cached"] is True and again["audio_base64"] == d["audio_base64"]   # replay is identical and instant


@needs_voices
def test_nothing_to_say_is_an_error_not_silence():
    h = _user("empty")
    r = client.post("/api/v1/translator/tts", json={"text": "OK 👍 ...", "lang": "te"}, headers=h)
    assert r.status_code == 422 and r.json()["code"] == "nothing_to_speak"


def test_missing_voice_is_refused_not_substituted(monkeypatch):
    h = _user("missing")
    monkeypatch.setattr(translator_voices, "available_languages", lambda: [])
    monkeypatch.setattr(tr_api, "_server_tts_languages", lambda: ["en"])
    for lang in ("te", "hi"):
        r = client.post("/api/v1/translator/tts", json={"text": "నమస్కారం", "lang": lang}, headers=h)
        assert r.status_code == 503 and r.json()["code"] == "voice_missing"
    caps = client.get("/api/v1/translator/capabilities", headers=h).json()
    assert caps["server_tts_languages"] == ["en"]


@needs_voices
def test_capabilities_list_installed_voices():
    h = _user("caps")
    caps = client.get("/api/v1/translator/capabilities", headers=h).json()
    assert {"te", "hi"} <= set(caps["server_tts_languages"])
    assert caps["server_voices"]["te"] == caps["server_voices"]["hi"] == "Meta MMS-TTS (offline)"


def test_tts_rate_limit(monkeypatch):
    h = _user("rl")
    monkeypatch.setattr(tr_api, "TTS_PER_MINUTE", 2)
    monkeypatch.setattr(translator_voices, "available_languages", lambda: [])
    monkeypatch.setattr(tr_api, "_server_tts_languages", lambda: [])
    codes = [client.post("/api/v1/translator/tts", json={"text": "x", "lang": "te"}, headers=h).status_code for _ in range(3)]
    assert codes == [503, 503, 429]
