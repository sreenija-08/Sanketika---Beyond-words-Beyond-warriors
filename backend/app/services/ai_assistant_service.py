import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.models.conversation import ConversationHistory
from app.schemas.ai_assistant import (
    AIHistoryResponse,
    AIInteractionHistoryItem,
    AskAIRequest,
    AskAIResponse,
    ChatTurn,
    GenerateQuizRequest,
    GenerateQuizResponse,
    QuizQuestion,
)
from app.services.rag_knowledge_service import ISL_KNOWLEDGE_BASE, rag_knowledge_engine

# Safe optional import of Google Generative AI
try:
    import google.generativeai as genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False
    logger.info("google-generativeai library not installed. Mitra will only show built-in knowledge base entries.")

# Gemini calls run in worker threads so a hard wall-clock limit can be enforced: in testing, one call with
# request_options timeout=30 s still took 75 s (the client library retried internally).
_GEMINI_POOL = ThreadPoolExecutor(max_workers=8, thread_name_prefix="gemini")

ISLRTC_DICTIONARY_URL = "https://divyangjan.depwd.gov.in/islrtc/"   # the "ISL Dictionary Website" link on islrtc.nic.in

# Telugu (U+0C00-U+0C7F) or Devanagari (U+0900-U+097F) text: the retrieval embeddings are English-only.
_INDIC_SCRIPT = re.compile(r"[\u0900-\u097F\u0C00-\u0C7F]")
_TELUGU = re.compile(r"[\u0C00-\u0C7F]")
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN_WORD = re.compile(r"\b[A-Za-z][A-Za-z0-9-]{2,}\b")


def reply_language(text: str) -> str:
    """Language Mitra must answer in, decided from the script of the user's message (Gemini once replied to Telugu in Hindi)."""
    telugu, devanagari = len(_TELUGU.findall(text)), len(_DEVANAGARI.findall(text))
    if telugu and telugu >= devanagari:
        return "Telugu (తెలుగు), in Telugu script"
    if devanagari:
        return "Hindi (हिन्दी), in Devanagari script"
    return "the same language as the user's new message (English unless they wrote in another language)"
# "Entry 1" in English, Telugu (ఎంట్రీ) or Hindi (एंट्री / प्रविष्टि): internal context numbers that must not reach the user.
_ENTRY_WORD = r"(?:entries|entry|ఎంట్రీ|ఎంట్రీలు|एंट्री|प्रविष्टि)\s*\d+(?:\s*(?:,|and|और|మరియు)\s*\d+)*"
_ENTRY_PAREN = re.compile(r"\s*\((?:[^()\n]{0,60}?)" + _ENTRY_WORD + r"(?:[^()\n]{0,40})\)", re.IGNORECASE)
_ENTRY_LINE = re.compile(r"^[^\n]{0,80}" + _ENTRY_WORD + r"[^\n]{0,40}$", re.IGNORECASE | re.MULTILINE)
# Scripts Mitra never needs (Cyrillic, Arabic, Bengali, Gurmukhi, Gujarati, Tamil, Kannada, Malayalam, CJK, Hangul).
# In testing the lite model sometimes dropped one such word into Telugu/Hindi answers (e.g. a Bengali or Russian word).
_STRAY_SCRIPT = re.compile(r"[\u0400-\u04FF\u0600-\u06FF\u0980-\u09FF\u0A00-\u0AFF\u0B80-\u0BFF\u0C80-\u0DFF\u3040-\u30FF\u4E00-\u9FFF\uAC00-\uD7AF]")
_USED_TAG = re.compile(r"\[\[\s*used\s*:\s*([^\]]*)\]\]\s*$", re.IGNORECASE)


class AIAssistantService:
    """
    Mitra, SANKETIKA's AI assistant.
    - Gemini (GEMINI_MODEL, then GEMINI_FALLBACK_MODELS) is the reasoning and answering engine for every question:
      ISL, accessibility, SANKETIKA and general topics, in English, Telugu or Hindi, with follow-up context.
    - The RAG knowledge base adds SANKETIKA-specific and sourced ISL context when relevant; it never blocks an answer.
    - Unverified sign descriptions are always labelled; ISL signs are never described from Gemini's general knowledge.
    - If Gemini is unavailable, only built-in knowledge base entries are shown, and they are labelled as such.
    - Persists chat history into the existing conversation_history table.
    """

    # Used only when Gemini cannot answer (not configured, or every model failed) and no knowledge base entry matched.
    UNAVAILABLE_RESPONSE = (
        "Mitra's AI engine (Gemini) is not available right now, and the built-in knowledge base has no entry on this question, "
        "so I cannot answer it. Please try again later. For how an ISL sign is made, the ISLRTC dictionary is linked from islrtc.nic.in."
    )

    UNVERIFIED_NOTICE = (
        "Note: this sign description comes from SANKETIKA's own notes, which have not been checked against the ISLRTC dictionary. "
        "It may differ from standard ISL or from the signs used in your region. Check it in the ISLRTC dictionary (islrtc.nic.in) "
        "or with a Deaf ISL teacher."
    )

    MAX_HISTORY_TURNS = 10          # most recent turns sent to Gemini
    MAX_TURN_CHARS = 2000           # each earlier turn is shortened to this length

    SYSTEM_RULES = (
        "You are Mitra, the AI assistant inside SANKETIKA, an Indian Sign Language (ISL) accessibility platform. "
        "You specialise in ISL, Deaf and hard-of-hearing accessibility, assistive technology and the SANKETIKA app, "
        "and you also answer general questions (science, technology, programming, education, everyday topics) helpfully and accurately.\n\n"
        "HOW TO ANSWER\n"
        "1. Work out what the user wants. Use the CONVERSATION SO FAR to understand follow-up questions.\n"
        "2. KNOWLEDGE BASE ENTRIES (if any) are SANKETIKA's own context, retrieved automatically and possibly irrelevant. "
        "Use relevant ones first, especially for SANKETIKA facts and ISL facts; ignore irrelevant ones.\n"
        "3. If the entries do not cover the question, answer from your general knowledge. Never refuse only because the knowledge base has nothing.\n"
        "4. Be honest about certainty. When an important fact comes from your general knowledge rather than the entries, say so briefly "
        "(for example 'From general knowledge: ...'). If you are unsure, say so. Never invent sources, research papers, statistics, URLs, "
        "video demonstrations or SANKETIKA features. Name a source only if it is in the entries or you are certain it exists. "
        "For SANKETIKA's own features, design, accuracy or limitations, rely only on the entries; if they do not cover a detail, "
        "say you do not have that information instead of guessing.\n"
        "5. If the request is genuinely ambiguous, ask one short clarification question instead of guessing (you may list the likely options).\n"
        "6. Match length to the request: short answers for simple questions; steps, lists and examples when the user asks for detail or the topic needs it. "
        "Use Markdown (headings, bullets, bold, fenced code blocks for code); no LaTeX. No greeting or self-introduction unless the user greets you. "
        "Do not repeat earlier answers word for word.\n"
        "7. Reply in the language the user wrote in (English, Telugu or Hindi). Keep technical terms such as ISL, ASL, MediaPipe or API in English where natural. "
        "Use only the reply language's script plus English; never insert words from other languages or scripts.\n\n"
        "ISL ACCURACY (very important)\n"
        "8. ISL and ASL (American Sign Language) are different languages with different signs. Never present an ASL sign as an ISL sign.\n"
        "9. Do not describe how to make a specific ISL sign (handshape, location, movement) from your general knowledge: it cannot be verified "
        "and signs vary by region. Say that you cannot verify that sign and point the user to the ISLRTC dictionary "
        f"(linked from islrtc.nic.in; dictionary site {ISLRTC_DICTIONARY_URL}) or a Deaf ISL teacher.\n"
        "10. Entries marked UNVERIFIED are SANKETIKA notes that have not been checked against the ISLRTC dictionary. If you use one to describe a sign, "
        "put the English word UNVERIFIED next to that description (you may add a translation) and tell the user to check the ISLRTC dictionary. "
        "Never call a sign description official, standard, verified or certified.\n"
        "11. Mention a recorded ISL video only if it is listed in the entries (SANKETIKA Scenario Assist). Never claim any other video exists.\n\n"
        "SAFETY\n"
        "12. Medical, legal or financial questions: give general, cautious information, say it is not professional advice, and suggest a qualified "
        "professional. If someone describes an emergency or danger in India, first tell them to call 112 (or ask someone nearby to call). "
        "Mitra cannot contact anyone.\n\n"
        "OUTPUT FORMAT\n"
        "13. Do not mention entry numbers (such as 'Entry 1') in the answer; the app shows the sources separately.\n"
        "14. On the very last line, write [[used: N,M]] with the numbers of the knowledge base entries you actually used, or [[used: none]].\n"
    )

    def __init__(self):
        self.gemini_model = None
        self._init_gemini()

    def _init_gemini(self):
        """Initializes Google Gemini if API key is provided in backend/.env (never logs key)."""
        api_key = settings.GEMINI_API_KEY
        if GENAI_AVAILABLE and api_key and api_key.strip() and not api_key.startswith("your_"):
            try:
                genai.configure(api_key=api_key.strip())
                self.gemini_model = genai.GenerativeModel(settings.GEMINI_MODEL)
                self.active_gemini_model_name = settings.GEMINI_MODEL
                logger.info(f"AIAssistantService: Initialized Google Gemini [{settings.GEMINI_MODEL}].")
            except Exception as e:
                logger.warning(f"AIAssistantService: Failed to initialize Google Gemini: {type(e).__name__}")
                self.gemini_model = None
                self.active_gemini_model_name = None
        else:
            self.gemini_model = None
            self.active_gemini_model_name = None
            logger.info("AIAssistantService: GEMINI_API_KEY not configured. Mitra will only show built-in knowledge base entries.")

    @staticmethod
    def _fallback_model_names() -> List[str]:
        return [n.strip() for n in (settings.GEMINI_FALLBACK_MODELS or "").split(",") if n.strip()]

    @staticmethod
    def _call_model(model, prompt, options: Dict[str, Any], generation_config: Optional[Dict[str, Any]] = None):
        """One generate_content call with a hard wall-clock limit (options["timeout"], default GEMINI_TIMEOUT_SECONDS;
        raises TimeoutError)."""
        limit = float(options.get("timeout") or settings.GEMINI_TIMEOUT_SECONDS)
        kwargs = {"request_options": options}
        if generation_config:
            kwargs["generation_config"] = generation_config
        future = _GEMINI_POOL.submit(model.generate_content, prompt, **kwargs)
        try:
            return future.result(timeout=limit + 2)
        except FutureTimeout:
            future.cancel()
            raise TimeoutError(f"Gemini did not answer within {limit:.0f} s")

    def _generate_with_gemini(self, prompt, timeout: Optional[float] = None, budget: Optional[float] = None,
                              generation_config: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
        """Generates content with the active Gemini model; on failure tries GEMINI_FALLBACK_MODELS in order,
        within an overall budget of GEMINI_TOTAL_BUDGET_SECONDS. Raises the first error if every model fails,
        so the caller can fall back to the knowledge base. `prompt` may also be a list of parts (text + audio);
        `timeout` / `budget` (seconds) override the settings for callers that need to answer faster (speech);
        `generation_config` (e.g. JSON output) is passed to Gemini only when given."""
        options = {"timeout": timeout or settings.GEMINI_TIMEOUT_SECONDS}
        budget = budget or settings.GEMINI_TOTAL_BUDGET_SECONDS
        active_name = getattr(self, "active_gemini_model_name", None) or settings.GEMINI_MODEL
        started = time.monotonic()
        try:
            res = self._call_model(self.gemini_model, prompt, options, generation_config)
            text = (res.text or "").strip()
            if not text:
                raise ValueError("Gemini returned an empty answer")
            return text, active_name
        except Exception as primary_err:
            logger.warning(f"Gemini model {active_name} failed: {type(primary_err).__name__}. Trying fallback models.")
            for fallback_name in self._fallback_model_names():
                if fallback_name == active_name:
                    continue
                if time.monotonic() - started > budget:
                    logger.warning("Gemini time budget used up; not trying more fallback models.")
                    break
                try:
                    fb_model = genai.GenerativeModel(fallback_name)
                    res = self._call_model(fb_model, prompt, options, generation_config)
                    text = (res.text or "").strip()
                    if not text:
                        raise ValueError("Gemini returned an empty answer")
                    self.gemini_model = fb_model
                    self.active_gemini_model_name = fallback_name
                    logger.info(f"Gemini fallback model {fallback_name} answered; using it from now on.")
                    return text, fallback_name
                except Exception as fb_err:
                    logger.warning(f"Gemini fallback model {fallback_name} failed: {type(fb_err).__name__}.")
            raise primary_err

    def is_gemini_active(self) -> bool:
        """Returns True if live Google Gemini API is configured and active."""
        return self.gemini_model is not None

    # ------------------------------------------------------------------ helpers

    def _recent_history(self, history: List[ChatTurn]) -> List[ChatTurn]:
        turns = [t for t in (history or []) if t.content and t.content.strip()]
        return turns[-self.MAX_HISTORY_TURNS:]

    def _retrieval_query(self, query_text: str, history: List[ChatTurn], topic_hint: Optional[str]) -> str:
        """English, self-contained search text for the knowledge base.
        Telugu/Hindi questions and follow-ups ("and in Hindi?") are rewritten by Gemini first, because the embedding model is
        English-only and a follow-up alone has no topic. If that rewrite fails, the previous user question is prepended instead."""
        base = f"{topic_hint or ''} {query_text}".strip()
        previous_user = next((t.content for t in reversed(history) if t.role == "user"), None)
        needs_rewrite = bool(_INDIC_SCRIPT.search(query_text)) or (previous_user is not None and len(query_text.split()) <= 12)
        if not needs_rewrite:
            return base
        if self.is_gemini_active():
            convo = "\n".join(f"{t.role.upper()}: {t.content[:500]}" for t in history[-4:])
            prompt = (
                "Rewrite the user's LAST QUESTION as one self-contained English search query. Translate it faithfully if it is in "
                "another language, keep every topic word (for example recognition, grammar, alphabet), keep names such as SANKETIKA, "
                "ISL, ASL or Mitra unchanged, and resolve words like 'it' or 'that' using the conversation only when the last question "
                "depends on it. The output MUST be in English (Latin script), even if the question is in Hindi or Telugu. "
                "Output only the query, nothing else.\n\n"
                f"CONVERSATION:\n{convo}\n\nLAST QUESTION: {query_text}"
            )
            try:
                rewritten, _ = self._generate_with_gemini(prompt)
                rewritten = rewritten.strip().strip('"').splitlines()[0][:300]
                if _INDIC_SCRIPT.search(rewritten):
                    # Seen in testing: with a multilingual conversation the model sometimes echoed the Hindi question.
                    rewritten, _ = self._generate_with_gemini(
                        f"Translate this question into English. Output only the English translation.\n\n{query_text}")
                    rewritten = rewritten.strip().strip('"').splitlines()[0][:300]
                if rewritten:
                    # Latin-script names typed by the user (e.g. SANKETIKA) are kept even if the rewrite dropped them.
                    kept = [w for w in _LATIN_WORD.findall(query_text) if w.lower() not in rewritten.lower()]
                    logger.info(f"Mitra retrieval query rewritten ({len(query_text)} -> {len(rewritten)} chars).")
                    return " ".join([topic_hint or "", rewritten, *kept]).strip()
            except Exception as e:
                logger.warning(f"Mitra: query rewrite failed ({type(e).__name__}); using the raw question for retrieval.")
        return f"{previous_user or ''} {base}".strip()

    @staticmethod
    def _select_context(retrieved_docs: List[Dict[str, str]]) -> List[Dict[str, str]]:
        docs = list(retrieved_docs)
        if docs and docs[0].get("verification") != "unverified":
            # Best match is a sourced entry: lower-ranked unverified sign notes are only near-ties on generic words.
            docs = [d for d in docs if d.get("verification") != "unverified"]
        if any(d.get("verification") == "unverified" for d in docs):
            # An unverified sign description always travels with the list of real recorded videos.
            video_doc = next((d for d in rag_knowledge_engine.documents if d["id"] == "sanketika_verified_isl_videos"), None)
            if video_doc and video_doc not in docs:
                docs.append(video_doc)
        return docs

    def _build_prompt(self, query_text: str, history: List[ChatTurn], docs: List[Dict[str, str]]) -> str:
        if docs:
            context = "\n\n".join(
                f"[Entry {i}] {d['title']}\n"
                f"Status: {'UNVERIFIED' if d.get('verification') == 'unverified' else 'SOURCED'} | Source: {d.get('source', 'unknown')}\n"
                f"{d['content']}"
                for i, d in enumerate(docs, 1)
            )
        else:
            context = "(No knowledge base entry matched this question. Answer from general knowledge, following the rules.)"
        convo = "\n".join(f"{'USER' if t.role == 'user' else 'MITRA'}: {t.content[:self.MAX_TURN_CHARS]}" for t in history) or "(This is the first message.)"
        return (
            f"{self.SYSTEM_RULES}\n"
            f"KNOWLEDGE BASE ENTRIES:\n{context}\n\n"
            f"CONVERSATION SO FAR:\n{convo}\n\n"
            f"USER'S NEW MESSAGE: {query_text}\n\n"
            f"REPLY LANGUAGE: {reply_language(query_text)}. Write the whole answer in this language, whatever language earlier messages used.\n"
        )

    @staticmethod
    def _strip_entry_mentions(answer: str) -> str:
        """Removes references such as '(based on Entry 1)' that Gemini sometimes writes despite the prompt rule."""
        cleaned = _ENTRY_PAREN.sub("", answer)
        lines = cleaned.rstrip().split("\n")
        if lines and len(lines[-1]) <= 120 and re.search(_ENTRY_WORD, lines[-1], re.IGNORECASE):
            lines = lines[:-1]       # a trailing "Source: Entry 1" style line
        return "\n".join(lines).rstrip()

    @staticmethod
    def _split_used_tag(answer: str, n_docs: int) -> Tuple[str, Optional[List[int]]]:
        """Removes the trailing [[used: ...]] line. Returns (clean answer, used entry indexes) or (answer, None) if the tag is missing."""
        m = _USED_TAG.search(answer)
        if not m:
            return answer, None
        clean = answer[:m.start()].rstrip()
        used = sorted({int(x) - 1 for x in re.findall(r"\d+", m.group(1)) if 1 <= int(x) <= n_docs})
        return clean, used

    # ------------------------------------------------------------------ main entry point

    def ask_ai(
        self,
        req: AskAIRequest,
        db: Session,
        user_id: Optional[int] = None
    ) -> AskAIResponse:
        """
        1. Builds an English, self-contained retrieval query (rewrites Telugu/Hindi questions and follow-ups with Gemini).
        2. Retrieves relevant knowledge base entries (may be none).
        3. Gemini answers every question, using the entries as context when relevant and its general knowledge otherwise.
        4. If Gemini is unavailable: shows the best knowledge base entry (labelled), or says it cannot answer.
        5. Saves the user question and the answer to the ConversationHistory table.
        """
        query_text = req.query.strip()
        history = self._recent_history(req.history)

        retrieval_query = self._retrieval_query(query_text, history, req.topic_hint)
        retrieved_docs, _score = rag_knowledge_engine.retrieve(retrieval_query, top_k=3)
        docs = self._select_context(retrieved_docs)

        gemini_used = False
        used_docs: List[Dict[str, str]] = []
        answer_text = ""
        model_used = ""
        answer_basis = "not_answered"

        if self.is_gemini_active():
            try:
                prompt = self._build_prompt(query_text, history, docs)
                raw, model_used = self._generate_with_gemini(prompt)
                if _STRAY_SCRIPT.search(raw):
                    # One retry; keep whichever version has fewer characters from unexpected scripts.
                    logger.warning("Mitra: answer contained characters from an unexpected script; regenerating once.")
                    try:
                        retry_raw, retry_model = self._generate_with_gemini(prompt)
                        if len(_STRAY_SCRIPT.findall(retry_raw)) < len(_STRAY_SCRIPT.findall(raw)):
                            raw, model_used = retry_raw, retry_model
                    except Exception as e:
                        logger.warning(f"Mitra: regeneration failed ({type(e).__name__}); keeping the first answer.")
                answer_text, used_idx = self._split_used_tag(raw, len(docs))
                answer_text = self._strip_entry_mentions(answer_text)
                if not answer_text:
                    raise ValueError("Gemini answer was only the source tag")
                gemini_used = True
                # Missing tag: be conservative and treat every supplied entry as used.
                used_docs = [docs[i] for i in used_idx] if used_idx is not None else list(docs)
                answer_basis = "knowledge_base" if used_docs else "general_knowledge"
                if any(d.get("verification") == "unverified" for d in used_docs) and "unverified" not in answer_text.lower():
                    # Safety net: Gemini used an unverified sign description without the required label.
                    answer_text = f"{answer_text}\n\n{self.UNVERIFIED_NOTICE}"
            except Exception as e:
                logger.error(f"Gemini API generation error: {type(e).__name__}. Falling back to the knowledge base.")
                model_used = "isl_curriculum_engine (Gemini request failed)"
        else:
            model_used = "isl_curriculum_engine (GEMINI_API_KEY not configured)"

        if not gemini_used:
            if docs:
                answer_text = self._synthesize_grounded_fallback(query_text, docs)
                used_docs = [docs[0]]
                answer_basis = "knowledge_base_only"
            else:
                answer_text = self.UNAVAILABLE_RESPONSE
                model_used = "isl_curriculum_guardrail"
                answer_basis = "not_answered"

        unverified_used = any(d.get("verification") == "unverified" for d in used_docs)
        sources = [d["title"] for d in used_docs]
        source_attribution = "; ".join(dict.fromkeys(d.get("source", "") for d in used_docs if d.get("source")))
        if not source_attribution:
            source_attribution = ("Gemini general knowledge (no SANKETIKA knowledge base entry used)"
                                  if answer_basis == "general_knowledge" else "None")

        # Database persistence (user question and Mitra answer)
        conv_record = None
        try:
            db.add(ConversationHistory(user_id=user_id, sender_type="user", message=query_text, source_type="ai_chat"))
            ai_msg = ConversationHistory(user_id=user_id, sender_type="ai_assistant", message=answer_text, source_type="ai_chat")
            db.add(ai_msg)
            db.commit()
            db.refresh(ai_msg)
            conv_record = ai_msg.id
        except Exception as e:
            logger.warning(f"Failed to record AI interaction in ConversationHistory: {e}")
            db.rollback()

        return AskAIResponse(
            answer=answer_text,
            grounded=bool(used_docs),
            gemini_active=gemini_used,
            retrieved_sources=sources,
            source_attribution=source_attribution,
            unverified_content=unverified_used,
            answer_basis=answer_basis,
            model_used=model_used,
            conversation_id=conv_record,
            timestamp=datetime.utcnow()
        )

    @classmethod
    def _synthesize_grounded_fallback(cls, query: str, docs: List[Dict[str, str]]) -> str:
        """Used when Gemini is unavailable: returns the best-matching knowledge base entry word for word, with its source."""
        primary_doc = docs[0]
        explanation = (
            f"Gemini is not available right now, so here is the closest entry from SANKETIKA's built-in knowledge base.\n\n"
            f"### {primary_doc['title']}\n\n"
            f"**Source:** {primary_doc.get('source', 'unknown')}\n\n"
            f"{primary_doc['content']}"
        )
        if primary_doc.get("verification") == "unverified":
            explanation += f"\n\n{cls.UNVERIFIED_NOTICE}"
        return explanation

    # Quiz questions are built only from SOURCED knowledge base entries (Wikipedia/Zeshan grammar, ISLRTC, the 112 page,
    # SANKETIKA's own documentation and video catalog). The previous bank used the unverified sign descriptions
    # (DOCTOR, HOSPITAL, HELP, THANK YOU, vowel fingerspelling, Wh-question eyebrows) as "correct" answers; those were removed.
    _QUIZ_BANK: List[Dict[str, Any]] = [
        {"topics": {"grammar", "general"}, "source_id": "isl_vs_spoken_hindi",
         "question": "In ISL, where do question words such as WHERE or WHO usually go?",
         "options": ["At the start of the sentence", "At the end of the sentence", "Straight after the subject", "They are fingerspelled instead"],
         "answer": 1, "explanation": "Question words like WHAT or WHERE are placed at the end, e.g. BANK WHERE = 'Where is the bank?' (Wikipedia, Indo-Pakistani Sign Language, citing Zeshan 2003)."},
        {"topics": {"grammar", "general"}, "source_id": "isl_vs_spoken_hindi",
         "question": "Where does the verb (predicate) come in an ISL sentence?",
         "options": ["First", "Second, as in English", "Last (sentences are predicate-final)", "Anywhere; order is free"],
         "answer": 2, "explanation": "ISL sentences are always predicate final: the verb or main predicate comes last (Wikipedia, citing Zeshan 2003)."},
        {"topics": {"grammar"}, "source_id": "isl_vs_spoken_hindi",
         "question": "How is past or future time shown in ISL?",
         "options": ["By changing the verb's ending", "With separate signs such as before, then and after", "Only by facial expression", "ISL cannot express time"],
         "answer": 1, "explanation": "There is no temporal inflection in ISL; past, present and future are shown with signs for before, then and after (Wikipedia, citing Zeshan 2003)."},
        {"topics": {"grammar", "general", "greetings"}, "source_id": "isl_vs_spoken_hindi",
         "question": "What is the relationship between ISL and spoken Hindi?",
         "options": ["ISL is Hindi signed word by word", "ISL is a separate language with its own grammar", "ISL is a dialect of Hindi", "ISL is English signed word by word"],
         "answer": 1, "explanation": "ISL is not a manual form of Hindi or English; it is unrelated to either language and has its own grammar (Wikipedia)."},
        {"topics": {"alphabets", "general"}, "source_id": "isl_overview",
         "question": "Most ISL signers use a manual alphabet (fingerspelling) based on which system?",
         "options": ["American Sign Language fingerspelling", "British Sign Language fingerspelling", "Chinese Sign Language", "Morse code"],
         "answer": 1, "explanation": "Most signers use fingerspelling based on BSL fingerspelling (Wikipedia, Indo-Pakistani Sign Language)."},
        {"topics": {"alphabets"}, "source_id": "isl_overview",
         "question": "Some isolated groups of ISL signers use a fingerspelling alphabet based on which script?",
         "options": ["Latin", "Devanagari", "Arabic", "Tamil"],
         "answer": 1, "explanation": "Isolated groups use a Devanagari-based fingerspelling system (Wikipedia, Indo-Pakistani Sign Language)."},
        {"topics": {"alphabets"}, "source_id": "sanketika_sign_recognition",
         "question": "How many letter and digit classes can SANKETIKA's Live Hub recognise?",
         "options": ["10", "26", "36 (A-Z and 1-10)", "313"],
         "answer": 2, "explanation": "The letter/digit recogniser classifies 36 classes: A-Z and 1-10 (SANKETIKA documentation)."},
        {"topics": {"emergency", "healthcare", "general"}, "source_id": "emergency_medical_help_india",
         "question": "What is India's single emergency number for all emergencies?",
         "options": ["100", "108", "112", "911"],
         "answer": 2, "explanation": "112 is the pan-India number for all emergencies; 100, 101 and 102/108 are integrated into it (Wikipedia, 112)."},
        {"topics": {"emergency", "healthcare"}, "source_id": "emergency_medical_help_india",
         "question": "If you cannot speak on the phone in an emergency, what is a practical first step?",
         "options": ["Wait until you can speak", "Ask a person nearby to call 112 and show them a typed message", "Send an email", "Ask Mitra to call for you"],
         "answer": 1, "explanation": "Ask someone near you to call 112 and show a short typed message saying what happened and where you are. Mitra cannot call anyone."},
        {"topics": {"healthcare", "emergency"}, "source_id": "sanketika_verified_isl_videos",
         "question": "Which of these phrases has a recorded ISL video in SANKETIKA's Scenario Assist?",
         "options": ["I am suffering from fever", "Where is the X-ray room?", "I am allergic to penicillin", "Book an appointment"],
         "answer": 0, "explanation": "'I am suffering from fever' has a recorded ISL video (ISL-CSLTR / ISLVT, CC BY 4.0) in the Hospital and Pharmacy places."},
        {"topics": {"greetings", "general"}, "source_id": "isl_overview",
         "question": "Why might a greeting sign you learned differ from the one another signer uses?",
         "options": ["One of you must be wrong", "ISL has regional varieties", "ISL changes every year", "Greetings are always fingerspelled"],
         "answer": 1, "explanation": "ISL has regional varieties (e.g. Mumbai-Delhi, Kolkata, Bangalore-Chennai-Hyderabad); a sign learned in one city can differ in another (Wikipedia)."},
        {"topics": {"greetings"}, "source_id": "sanketika_verified_isl_videos",
         "question": "Which greeting has a recorded ISL video in SANKETIKA's Scenario Assist?",
         "options": ["Good night", "Hi, how are you?", "Happy birthday", "See you tomorrow"],
         "answer": 1, "explanation": "'Hi, how are you?' (and 'Nice to meet you') have recorded ISL videos in Everyday basics (ISL-CSLTR / ISLVT, CC BY 4.0)."},
        {"topics": {"greetings", "general", "grammar", "alphabets", "healthcare", "emergency"}, "source_id": "isl_overview",
         "question": "Where should you check how a specific ISL sign is made?",
         "options": ["Any ASL video", "The ISLRTC dictionary or a Deaf ISL teacher", "A Hindi dictionary", "Guess from the English word"],
         "answer": 1, "explanation": "ISLRTC (established 2015 under DEPwD) publishes the ISL dictionary, linked from islrtc.nic.in; ASL signs are different."},
    ]

    def generate_quiz(self, req: GenerateQuizRequest) -> GenerateQuizResponse:
        """
        Multiple-choice quiz (4 options each) built only from sourced knowledge base entries.
        Unknown topics get the 'general' questions. Every explanation names its source.
        """
        topic = (req.topic or "general").lower().strip()
        known = {t for q in self._QUIZ_BANK for t in q["topics"]}
        key = topic if topic in known else "general"
        picked = [q for q in self._QUIZ_BANK if key in q["topics"]][:req.num_questions]

        docs_by_id = {d["id"]: d for d in ISL_KNOWLEDGE_BASE}
        questions = [
            QuizQuestion(
                id=i + 1,
                question=q["question"],
                options=q["options"],
                correct_option_index=q["answer"],
                correct_answer=q["options"][q["answer"]],
                explanation=q["explanation"],
            )
            for i, q in enumerate(picked)
        ]
        sources_used = list(dict.fromkeys(docs_by_id[q["source_id"]]["title"] for q in picked if q["source_id"] in docs_by_id))
        title_topic = req.topic.replace("_", " ").title()
        return GenerateQuizResponse(
            quiz_title=f"ISL {title_topic} Knowledge Check",
            topic=req.topic,
            total_questions=len(questions),
            questions=questions,
            sources_used=sources_used,
        )

    @staticmethod
    def get_history(db: Session, user_id: Optional[int] = None, limit: int = 20) -> AIHistoryResponse:
        """Retrieves user's past AI learning questions and answers from ConversationHistory."""
        query = db.query(ConversationHistory).filter(ConversationHistory.source_type == "ai_chat")
        if user_id:
            query = query.filter(ConversationHistory.user_id == user_id)

        records = query.order_by(ConversationHistory.timestamp.desc()).limit(limit * 2).all()

        # Pair user queries with AI assistant replies
        interactions: List[AIInteractionHistoryItem] = []
        user_queries = [r for r in records if r.sender_type == "user"]
        ai_replies = {r.id: r for r in records if r.sender_type == "ai_assistant"}

        for u in user_queries:
            # Find matching AI response that occurred right after
            matching_ai = next(
                (r for r in records if r.sender_type == "ai_assistant" and r.timestamp >= u.timestamp),
                None
            )
            answer_text = matching_ai.message if matching_ai else "Grounded explanation provided."
            interactions.append(
                AIInteractionHistoryItem(
                    id=u.id,
                    user_id=u.user_id,
                    question=u.message,
                    answer=answer_text,
                    timestamp=u.timestamp
                )
            )

        return AIHistoryResponse(
            total=len(interactions),
            history=interactions
        )


ai_assistant_service = AIAssistantService()
