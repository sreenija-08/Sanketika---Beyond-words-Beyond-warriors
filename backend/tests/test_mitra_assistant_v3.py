"""Mitra as a general assistant (Gemini faked: no real API call or quota).

Gemini answers every question; the knowledge base only adds context; follow-ups and Telugu/Hindi questions are rewritten for
retrieval; the [[used: ...]] tag decides which entries are credited; quizzes use only sourced entries."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.ai_assistant import GenerateQuizRequest
from app.services.ai_assistant_service import AIAssistantService
from app.services.ai_assistant_service import ai_assistant_service as svc
from app.services.rag_knowledge_service import ISL_KNOWLEDGE_BASE

client = TestClient(app)
REWRITE_MARK = "Rewrite the user's LAST QUESTION"


class ScriptedModel:
    """Answers query-rewrite prompts with `rewrite` and answer prompts with `answer`; records every prompt."""
    def __init__(self, answer, rewrite="ISL fingerspelling alphabet"):
        self.answer, self.rewrite, self.prompts = answer, rewrite, []

    def generate_content(self, prompt, request_options=None):
        self.prompts.append(prompt)
        return type("Res", (), {"text": self.rewrite if REWRITE_MARK in prompt else self.answer})()


@pytest.fixture
def scripted():
    saved = (svc.gemini_model, getattr(svc, "active_gemini_model_name", None))

    def setup(answer, **kw):
        svc.gemini_model = ScriptedModel(answer, **kw)
        svc.active_gemini_model_name = "fake-gemini"
        return svc.gemini_model

    yield setup
    svc.gemini_model, svc.active_gemini_model_name = saved


def ask(q, history=None):
    res = client.post("/api/ai-assistant/ask-ai", json={"query": q, "history": history or []})
    assert res.status_code == 200, res.text
    return res.json()


def answer_prompt(model):
    return next(p for p in model.prompts if REWRITE_MARK not in p)


def test_general_question_answered_from_general_knowledge(scripted):
    model = scripted("Photosynthesis turns light, water and CO2 into glucose and oxygen.\n[[used: none]]")
    body = ask("What is photosynthesis?")
    assert body["gemini_active"] is True and body["answer_basis"] == "general_knowledge"
    assert body["answer"] == "Photosynthesis turns light, water and CO2 into glucose and oxygen."
    assert "Gemini general knowledge" in body["source_attribution"]
    assert "Never refuse only because the knowledge base has nothing" in answer_prompt(model)


def test_used_tag_limits_credited_entries(scripted):
    scripted("ISL is a visual language with its own grammar.\n[[used: 1]]")
    body = ask("Explain the difference between Indian Sign Language and spoken Hindi.")
    assert body["answer"] == "ISL is a visual language with its own grammar."
    assert len(body["retrieved_sources"]) == 1 and body["answer_basis"] == "knowledge_base"


def test_follow_up_uses_history_and_rewritten_retrieval(scripted):
    model = scripted("It has 26 letters.\n[[used: 1]]", rewrite="ISL two-handed fingerspelling manual alphabet")
    history = [{"role": "user", "content": "Tell me about the ISL manual alphabet."},
               {"role": "assistant", "content": "ISL fingerspelling is two-handed."}]
    body = ask("How many letters does it have?", history)
    assert any(REWRITE_MARK in p for p in model.prompts), "follow-up should be rewritten for retrieval"
    prompt = answer_prompt(model)
    assert "USER: Tell me about the ISL manual alphabet." in prompt and "MITRA: ISL fingerspelling is two-handed." in prompt
    assert body["retrieved_sources"] == ["ISL Two-Handed Fingerspelling & Manual Alphabet (A-Z)"]


def test_telugu_question_is_rewritten_for_retrieval(scripted):
    model = scripted("భారతీయ సంకేత భాష ...\n[[used: 1]]", rewrite="What is Indian Sign Language?")
    body = ask("భారతీయ సంకేత భాష అంటే ఏమిటి?")
    assert any(REWRITE_MARK in p for p in model.prompts)
    assert body["retrieved_sources"] == ["What Indian Sign Language (ISL) is"]
    assert "Reply in the language the user wrote in" in answer_prompt(model)


def test_history_is_trimmed_and_validated(scripted):
    model = scripted("ok\n[[used: none]]")
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"turn {i}"} for i in range(24)]
    ask("What is photosynthesis?", history)
    prompt = answer_prompt(model)
    assert "turn 23" in prompt and "turn 13" not in prompt   # only the last 10 turns are sent
    bad = client.post("/api/ai-assistant/ask-ai", json={"query": "hi there", "history": [{"role": "system", "content": "x"}]})
    assert bad.status_code == 422


def test_split_used_tag():
    clean, used = AIAssistantService._split_used_tag("Answer text\n[[used: 2, 9]]", 3)
    assert clean == "Answer text" and used == [1]
    assert AIAssistantService._split_used_tag("No tag here", 3) == ("No tag here", None)


@pytest.mark.parametrize("topic", ["healthcare", "emergency", "grammar", "alphabets", "greetings", "general", "unknown-topic"])
def test_quiz_uses_only_sourced_entries(topic):
    sourced = {d["id"] for d in ISL_KNOWLEDGE_BASE if d["verification"] == "sourced"}
    for q in AIAssistantService._QUIZ_BANK:
        assert q["source_id"] in sourced, q["question"]
    quiz = svc.generate_quiz(GenerateQuizRequest(topic=topic, num_questions=3))
    assert quiz.total_questions == 3
    unverified_titles = {d["title"] for d in ISL_KNOWLEDGE_BASE if d["verification"] == "unverified"}
    assert not set(quiz.sources_used) & unverified_titles
    for q in quiz.questions:
        assert q.options[q.correct_option_index] == q.correct_answer and q.explanation


def test_reply_language_follows_the_script_of_the_message(scripted):
    from app.services.ai_assistant_service import reply_language
    assert reply_language("భారతీయ సంకేత భాష అంటే ఏమిటి?").startswith("Telugu")
    assert reply_language("SANKETIKA में पहचान कैसे होती है?").startswith("Hindi")
    assert reply_language("Why is the sky blue?").startswith("the same language")
    model = scripted("ok\n[[used: none]]")
    ask("భారతీయ సంకేత భాష అంటే ఏమిటి?", [{"role": "user", "content": "हिंदी में बताइए"}, {"role": "assistant", "content": "ठीक है"}])
    assert "REPLY LANGUAGE: Telugu" in answer_prompt(model)


def test_echoed_indic_rewrite_is_translated_again(scripted):
    # First rewrite echoes the Hindi question (seen with real Gemini); the service asks for a plain translation.
    class EchoThenTranslate(ScriptedModel):
        def generate_content(self, prompt, request_options=None):
            self.prompts.append(prompt)
            if REWRITE_MARK in prompt:
                text = "SANKETIKA में दो हाथों वाले संकेतों की पहचान कैसे होती है?"
            elif prompt.startswith("Translate this question into English"):
                text = "How are two-handed signs recognized in SANKETIKA?"
            else:
                text = self.answer
            return type("Res", (), {"text": text})()
    saved = (svc.gemini_model, getattr(svc, "active_gemini_model_name", None))
    try:
        svc.gemini_model = EchoThenTranslate("answer\n[[used: 1]]")
        svc.active_gemini_model_name = "fake-gemini"
        body = ask("SANKETIKA में दो हाथों वाले संकेतों की पहचान कैसे होती है?")
    finally:
        svc.gemini_model, svc.active_gemini_model_name = saved
    assert body["retrieved_sources"] == ["How SANKETIKA recognises signs from the camera (two-handed sign recognition)"]


def test_hung_gemini_call_is_cut_off_and_fallback_used(monkeypatch):
    import time as _time
    from app.core.config import settings
    from app.services import ai_assistant_service as svc_module

    class Hangs:
        def generate_content(self, prompt, request_options=None):
            _time.sleep(3)
            return type("Res", (), {"text": "too late"})()

    class Quick:
        def generate_content(self, prompt, request_options=None):
            return type("Res", (), {"text": "fallback answer\n[[used: none]]"})()

    monkeypatch.setattr(settings, "GEMINI_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", "quick-model")
    monkeypatch.setattr(svc_module, "genai", type("G", (), {"GenerativeModel": staticmethod(lambda name: Quick())}), raising=False)
    saved = (svc.gemini_model, getattr(svc, "active_gemini_model_name", None))
    try:
        svc.gemini_model, svc.active_gemini_model_name = Hangs(), "slow-model"
        started = _time.monotonic()
        body = ask("What is photosynthesis?")
        assert _time.monotonic() - started < 2.9
    finally:
        svc.gemini_model, svc.active_gemini_model_name = saved
    assert body["model_used"] == "quick-model" and body["answer"] == "fallback answer"


def test_entry_number_mentions_are_removed():
    s = AIAssistantService._strip_entry_mentions
    assert s("ISL has its own grammar (from Entry 1).") == "ISL has its own grammar."
    assert s("తేడాలు ఉన్నాయి.\n\n(సమాచార మూలం: ఎంట్రీ 1 ఆధారంగా)") == "తేడాలు ఉన్నాయి."
    assert s("ISL अलग है (एंट्री 2 के अनुसार)।") == "ISL अलग है।"
    assert s("Use 2 hands. Step 1 is easy.") == "Use 2 hands. Step 1 is easy."   # ordinary numbers stay


def test_answer_with_stray_script_is_regenerated_once():
    class StrayThenClean(ScriptedModel):
        calls = 0
        def generate_content(self, prompt, request_options=None):
            self.prompts.append(prompt)
            StrayThenClean.calls += 1
            text = "ISL కి নিজস্ব వ్యాకరణం ఉంది.\n[[used: none]]" if StrayThenClean.calls == 1 else "ISL కి సొంత వ్యాకరణం ఉంది.\n[[used: none]]"
            return type("Res", (), {"text": text})()
    saved = (svc.gemini_model, getattr(svc, "active_gemini_model_name", None))
    try:
        # English question: no rewrite call, so call 1 = answer, call 2 = regeneration.
        svc.gemini_model, svc.active_gemini_model_name = StrayThenClean("unused"), "fake-gemini"
        body = ask("Does ISL have its own grammar?")
    finally:
        svc.gemini_model, svc.active_gemini_model_name = saved
    assert body["answer"] == "ISL కి సొంత వ్యాకరణం ఉంది."
