"""Mitra grounding rules (no real Gemini call: Gemini is faked or absent).

- Every knowledge base entry says whether it is sourced or unverified; the 10 original sign notes are unverified
  and no longer claim ISLRTC documents that could not be traced.
- Retrieval picks the right entry for general ISL / SANKETIKA questions and nothing for unrelated questions.
- Answers built on unverified sign notes always carry a warning and come with the list of real recorded videos.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import ai_assistant_service as svc_module
from app.services.ai_assistant_service import ai_assistant_service as svc
from app.services.rag_knowledge_service import ISL_KNOWLEDGE_BASE, UNVERIFIED_SOURCE, rag_knowledge_engine

client = TestClient(app)


def test_every_entry_has_honest_provenance():
    for doc in ISL_KNOWLEDGE_BASE:
        assert doc.get("verification") in {"sourced", "unverified"}, doc["id"]
    unverified = [d for d in ISL_KNOWLEDGE_BASE if d["verification"] == "unverified"]
    assert len(unverified) == 10
    assert all(d["source"] == UNVERIFIED_SOURCE for d in unverified)
    ids = {d["id"] for d in ISL_KNOWLEDGE_BASE}
    assert {"isl_overview", "isl_vs_spoken_hindi", "sanketika_about", "sanketika_sign_recognition",
            "emergency_medical_help_india", "sanketika_verified_isl_videos"} <= ids


def test_video_entry_lists_real_catalog_clips():
    video_doc = next(d for d in ISL_KNOWLEDGE_BASE if d["id"] == "sanketika_verified_isl_videos")
    assert '"Help me"' in video_doc["content"] and '"Hi, how are you?"' in video_doc["content"]


@pytest.mark.parametrize("question, expected_top", [
    ("What is Indian Sign Language?", "isl_overview"),
    ("Explain the difference between Indian Sign Language and spoken Hindi.", {"isl_overview", "isl_vs_spoken_hindi"}),
    ("What should I do if I need emergency medical assistance?", "emergency_medical_help_india"),
    ("Explain how two-handed sign recognition works.", "sanketika_sign_recognition"),
    ("What is the purpose of SANKETIKA?", "sanketika_about"),
    ("How do I sign HELLO?", "isl_greetings_courtesies"),
])
def test_retrieval_top_entry(question, expected_top):
    docs, _ = rag_knowledge_engine.retrieve(question, top_k=3)
    assert docs, question
    expected = expected_top if isinstance(expected_top, set) else {expected_top}
    assert docs[0]["id"] in expected
    if docs[0]["id"] != "isl_overview":
        # weakly related entries are cut off by RAG_RELATIVE_MARGIN
        assert "isl_transit_travel" not in [d["id"] for d in docs]


@pytest.mark.parametrize("question", [
    "Who wrote the novel Pride and Prejudice?",
    "What is the capital of France?",
    "Who won the 2022 football world cup?",
])
def test_unrelated_questions_match_nothing(question):
    docs, _ = rag_knowledge_engine.retrieve(question, top_k=3)
    assert docs == []


class CapturingModel:
    def __init__(self, text):
        self.text, self.prompts = text, []

    def generate_content(self, prompt, request_options=None):
        self.prompts.append(prompt)
        return type("Res", (), {"text": self.text})()


@pytest.fixture
def fake_model():
    saved = (svc.gemini_model, getattr(svc, "active_gemini_model_name", None))

    def setup(text):
        svc.gemini_model = CapturingModel(text)
        svc.active_gemini_model_name = "fake-gemini"
        return svc.gemini_model

    yield setup
    svc.gemini_model, svc.active_gemini_model_name = saved


def ask(q):
    res = client.post("/api/ai-assistant/ask-ai", json={"query": q})
    assert res.status_code == 200
    return res.json()


def test_unverified_sign_answer_gets_warning_and_video_list(fake_model):
    model = fake_model("Wave your open hand.")
    body = ask("How do I sign HELLO?")
    prompt = model.prompts[0]
    assert "Status: UNVERIFIED" in prompt and "Recorded ISL videos you can watch in SANKETIKA" in prompt
    assert "Never call a sign description official" in prompt
    assert body["unverified_content"] is True
    assert body["answer"].startswith("Wave your open hand.") and svc.UNVERIFIED_NOTICE in body["answer"]


def test_warning_not_duplicated_when_gemini_already_gave_it(fake_model):
    fake_model("This description is unverified; check the ISLRTC dictionary.")
    body = ask("How do I sign HELLO?")
    assert svc.UNVERIFIED_NOTICE not in body["answer"]


def test_sourced_question_uses_only_sourced_context(fake_model):
    model = fake_model("ISL is the sign language of deaf people in India.")
    body = ask("What is Indian Sign Language?")
    assert body["unverified_content"] is False
    assert "Status: UNVERIFIED" not in model.prompts[0]
    assert "Wikipedia" in body["source_attribution"]
    assert body["answer"] == "ISL is the sign language of deaf people in India."


def test_curriculum_mode_labels_unverified_notes(monkeypatch):
    monkeypatch.setattr(svc, "gemini_model", None)
    body = ask("How do I sign HELLO?")
    assert body["gemini_active"] is False
    assert svc.UNVERIFIED_NOTICE in body["answer"]


def test_unused_unverified_entry_gets_no_warning(fake_model):
    # The food note is retrieved for a cooking question, but Gemini reports it did not use it.
    fake_model("Rinse the rice, then layer it with the cooked masala.\n[[used: none]]")
    body = ask("How do I cook biryani?")
    assert svc.UNVERIFIED_NOTICE not in body["answer"]
    assert "[[used" not in body["answer"]
    assert body["unverified_content"] is False and body["answer_basis"] == "general_knowledge"
