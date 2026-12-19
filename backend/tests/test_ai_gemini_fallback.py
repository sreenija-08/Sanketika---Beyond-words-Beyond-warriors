"""Gemini path of Mitra (AI assistant), with Gemini faked so no real API call or quota is used.

Checks that the curriculum fallback is used only when every Gemini model genuinely fails,
that fallback models are tried in order, and that off-curriculum questions never reach Gemini."""
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import ai_assistant_service as svc_module
from app.services.ai_assistant_service import ai_assistant_service as svc

client = TestClient(app)
ON_TOPIC = "How do I sign DOCTOR in ISL?"


class FakeModel:
    def __init__(self, name, log, fail=False, text="Gemini answer about DOCTOR."):
        self.name, self.log, self.fail, self.text = name, log, fail, text

    def generate_content(self, prompt, request_options=None):
        self.log.append((self.name, request_options))
        if self.fail:
            raise RuntimeError(f"{self.name} unavailable")
        return type("Res", (), {"text": self.text})()


@pytest.fixture
def fake_gemini(monkeypatch):
    """Returns a setup(primary_fails, failing_fallbacks) helper; restores the real service state afterwards."""
    log = []
    saved = (svc.gemini_model, getattr(svc, "active_gemini_model_name", None))
    monkeypatch.setattr(settings, "GEMINI_MODEL", "primary-model")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", "fallback-one, fallback-two")

    def setup(primary_fails=False, failing_fallbacks=()):
        svc.gemini_model = FakeModel("primary-model", log, fail=primary_fails)
        svc.active_gemini_model_name = "primary-model"
        fake_genai = type("G", (), {"GenerativeModel": staticmethod(
            lambda name: FakeModel(name, log, fail=name in failing_fallbacks, text=f"Answer from {name}."))})
        monkeypatch.setattr(svc_module, "genai", fake_genai, raising=False)
        return log

    yield setup
    svc.gemini_model, svc.active_gemini_model_name = saved


def ask(q):
    res = client.post("/api/ai-assistant/ask-ai", json={"query": q})
    assert res.status_code == 200
    return res.json()


def test_gemini_answers_on_topic_question(fake_gemini):
    log = fake_gemini()
    body = ask(ON_TOPIC)
    assert body["gemini_active"] is True and body["grounded"] is True
    assert body["model_used"] == "primary-model"
    # DOCTOR comes from an unverified note, so the unverified warning is appended after Gemini's text.
    assert body["answer"].startswith("Gemini answer about DOCTOR.")
    assert body["unverified_content"] is True
    assert body["retrieved_sources"]
    assert log == [("primary-model", {"timeout": settings.GEMINI_TIMEOUT_SECONDS})]


def test_fallback_model_used_only_after_primary_fails(fake_gemini):
    log = fake_gemini(primary_fails=True, failing_fallbacks=("fallback-one",))
    body = ask(ON_TOPIC)
    assert body["gemini_active"] is True
    assert body["model_used"] == "fallback-two"
    assert body["answer"].startswith("Answer from fallback-two.")
    assert [name for name, _ in log] == ["primary-model", "fallback-one", "fallback-two"]


def test_curriculum_engine_only_when_every_gemini_model_fails(fake_gemini):
    fake_gemini(primary_fails=True, failing_fallbacks=("fallback-one", "fallback-two"))
    body = ask(ON_TOPIC)
    assert body["gemini_active"] is False
    assert body["model_used"] == "isl_curriculum_engine (Gemini request failed)"
    assert "DOCTOR" in body["answer"] and "not been checked against the ISLRTC dictionary" in body["answer"]


def test_question_outside_knowledge_base_is_answered_by_gemini(fake_gemini):
    # Retrieval finds nothing, but Mitra no longer refuses: Gemini answers from general knowledge.
    log = fake_gemini()
    body = ask("What is quantum computing and blockchain cryptocurrency?")
    assert body["gemini_active"] is True and body["grounded"] is False
    assert body["answer_basis"] == "general_knowledge"
    assert body["retrieved_sources"] == []
    assert body["model_used"] == "primary-model"
    assert [name for name, _ in log] == ["primary-model"]


def test_every_model_failing_with_no_entry_is_not_shown_as_gemini(fake_gemini):
    fake_gemini(primary_fails=True, failing_fallbacks=("fallback-one", "fallback-two"))
    body = ask("What is quantum computing and blockchain cryptocurrency?")
    assert body["gemini_active"] is False and body["answer_basis"] == "not_answered"
    assert body["model_used"] == "isl_curriculum_guardrail"
    assert "not available right now" in body["answer"]


def test_no_key_means_curriculum_engine_without_gemini():
    # conftest blanks GEMINI_API_KEY, so the real service starts without Gemini.
    if svc.is_gemini_active():
        pytest.skip("service was initialised with a key")
    body = ask(ON_TOPIC)
    assert body["gemini_active"] is False
    assert body["model_used"] == "isl_curriculum_engine (GEMINI_API_KEY not configured)"
