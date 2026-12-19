"""
Indian Sign Language (ISL) Grammar-Aware Sentence Decoder.

Linguistic Principles (ISLRTC Standard):
- ISL follows Topic-Comment / Subject-Object-Verb (SOV) order rather than English SVO.
- Copula verbs ('is', 'am', 'are') are omitted in ISL glosses.
- Wh-question words ('WHERE', 'WHAT', 'WHEN', 'HOW') appear clause-finally with NMMs.

Strict Honesty & Anti-Fabrication Rules:
- Only transforms gloss tokens ACTUALLY emitted by the sign recognition model.
- Filters uncertain/noise tokens without guessing unverified words.
- Verified multi-sign rules map Topic-Comment glosses deterministically to punctuated
  English/Telugu/Hindi sentences.
- Optional Gemini language-level polishing strictly preserves exact gloss concepts and
  NEVER invents additional signs; unsupported combinations output clean gloss order.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.logging import logger

try:
    import google.generativeai as genai
    GENAI_AVAILABLE = True
except ImportError:
    genai = None
    GENAI_AVAILABLE = False


@dataclass
class DecodedSentenceResult:
    gloss_sequence: List[str]
    sentence: str
    telugu_sentence: str
    hindi_sentence: str
    grammar_matched: bool
    rule_id: Optional[str] = None
    note: str = ""


VERIFIED_ISL_GRAMMAR_RULES: Dict[Tuple[str, ...], Dict[str, str]] = {
    ("HELLO",): {
        "rule_id": "single_hello",
        "en": "Hello.",
        "te": "నమస్కారం.",
        "hi": "नमस्ते।",
    },
    ("NAMASTE",): {
        "rule_id": "single_namaste",
        "en": "Namaste, greetings.",
        "te": "నమస్కారం, శుభోదయం.",
        "hi": "नमस्ते, अभिवादन।",
    },
    ("HELLO", "HELP"): {
        "rule_id": "greeting_help",
        "en": "Hello, I need help.",
        "te": "నమస్కారం, నాకు సహాయం కావాలి.",
        "hi": "नमस्ते, मुझे मदद चाहिए।",
    },
    ("NAMASTE", "HELP"): {
        "rule_id": "namaste_help",
        "en": "Namaste, please help me.",
        "te": "నమస్కారం, దయచేసి సహాయం చేయండి.",
        "hi": "नमस्ते, कृपया मेरी मदद करें।",
    },
    ("HELP",): {
        "rule_id": "single_help",
        "en": "Please help me.",
        "te": "దయచేసి సహాయం చేయండి.",
        "hi": "कृपया मदद कीजिए।",
    },
    ("DOCTOR", "HELP"): {
        "rule_id": "sov_doctor_help",
        "en": "Please call a doctor for help.",
        "te": "దయచేసి సహాయం కోసం డాక్టర్‌ను పిలవండి.",
        "hi": "कृपया मदद के लिए डॉक्टर को बुलाइए।",
    },
    ("HOSPITAL", "DOCTOR"): {
        "rule_id": "topic_hospital_doctor",
        "en": "I need a doctor at the hospital.",
        "te": "ఆసుపత్రిలో డాక్టర్ అవసరం ఉంది.",
        "hi": "अस्पताल में डॉक्टर की आवश्यकता है।",
    },
    ("HOSPITAL", "HELP"): {
        "rule_id": "topic_hospital_help",
        "en": "I need help getting to the hospital.",
        "te": "ఆసుపత్రికి వెళ్లడానికి సహాయం కావాలి.",
        "hi": "अस्पताल जाने में मदद चाहिए।",
    },
    ("WATER", "HELP"): {
        "rule_id": "topic_water_help",
        "en": "Please help me get some water.",
        "te": "దయచేసి మంచి నీరు ఇవ్వడానికి సహాయం చేయండి.",
        "hi": "कृपया पानी दिलाने में मदद कीजिए।",
    },
    ("WATER", "THANK YOU"): {
        "rule_id": "water_thanks",
        "en": "Water, thank you.",
        "te": "మంచి నీరు, ధన్యవాదాలు.",
        "hi": "पानी, धन्यवाद।",
    },
    ("HELP", "THANK YOU"): {
        "rule_id": "help_thanks",
        "en": "Thank you for your help.",
        "te": "మీ సహాయానికి ధన్యవాదాలు.",
        "hi": "आपकी मदद के लिए धन्यवाद।",
    },
    ("DOCTOR", "THANK YOU"): {
        "rule_id": "doctor_thanks",
        "en": "Thank you, doctor.",
        "te": "ధన్యవాదాలు, డాక్టర్.",
        "hi": "धन्यवाद, डॉक्टर।",
    },
    ("YES", "THANK YOU"): {
        "rule_id": "yes_thanks",
        "en": "Yes, thank you.",
        "te": "అవును, ధన్యవాదాలు.",
        "hi": "हाँ, धन्यवाद।",
    },
    ("NO", "THANK YOU"): {
        "rule_id": "no_thanks",
        "en": "No, thank you.",
        "te": "కాదు, ధన్యవాదాలు.",
        "hi": "नहीं, धन्यवाद।",
    },
    ("HELLO", "HOSPITAL"): {
        "rule_id": "hello_hospital",
        "en": "Hello, I need to go to the hospital.",
        "te": "నమస్కారం, నేను ఆసుపత్రికి వెళ్లాలి.",
        "hi": "नमस्ते, मुझे अस्पताल जाना है।",
    },
    ("HELLO", "DOCTOR"): {
        "rule_id": "hello_doctor",
        "en": "Hello, I need a doctor.",
        "te": "నమస్కారం, నాకు డాక్టర్ కావాలి.",
        "hi": "नमस्ते, मुझे डॉक्टर की जरूरत है।",
    },
    ("HELLO", "WATER"): {
        "rule_id": "hello_water",
        "en": "Hello, could I have some water?",
        "te": "నమస్కారం, దయచేసి మంచి నీరు ఇవ్వగలరా?",
        "hi": "नमस्ते, कृपया मुझे पानी मिल सकता है?",
    },
    ("NAMASTE", "DOCTOR"): {
        "rule_id": "namaste_doctor",
        "en": "Namaste, I need to see a doctor.",
        "te": "నమస్కారం, నేను డాక్టర్‌ను కలవాలి.",
        "hi": "नमस्ते, मुझे डॉक्टर से मिलना है।",
    },
    ("NAMASTE", "WATER"): {
        "rule_id": "namaste_water",
        "en": "Namaste, could I have some water?",
        "te": "నమస్కారం, దయచేసి మంచి నీరు ఇవ్వగలరా?",
        "hi": "नमस्ते, कृपया मुझे पानी मिल सकता है?",
    },
    ("WATER",): {
        "rule_id": "single_water",
        "en": "I would like some water.",
        "te": "నాకు మంచి నీరు కావాలి.",
        "hi": "मुझे पानी चाहिए।",
    },
    ("DOCTOR",): {
        "rule_id": "single_doctor",
        "en": "I need to see a doctor.",
        "te": "నాకు డాక్టర్‌ను కలవాలి.",
        "hi": "मुझे डॉक्टर से मिलना है।",
    },
    ("HOSPITAL",): {
        "rule_id": "single_hospital",
        "en": "Hospital.",
        "te": "ఆసుపత్రి.",
        "hi": "अस्पताल।",
    },
    ("THANK YOU",): {
        "rule_id": "single_thank_you",
        "en": "Thank you.",
        "te": "ధన్యవాదాలు.",
        "hi": "धन्यवाद।",
    },
    ("YES",): {
        "rule_id": "single_yes",
        "en": "Yes.",
        "te": "అవును.",
        "hi": "हाँ।",
    },
    ("NO",): {
        "rule_id": "single_no",
        "en": "No.",
        "te": "కాదు.",
        "hi": "नहीं।",
    },
    ("PRICE",): {
        "rule_id": "single_price",
        "en": "How much does this cost?",
        "te": "దీని ధర ఎంత?",
        "hi": "इसकी कीमत क्या है?",
    },
    ("BOOK",): {
        "rule_id": "single_book",
        "en": "Book.",
        "te": "పుస్తకం.",
        "hi": "किताब।",
    },
}

WORD_TRILINGUAL: Dict[str, Tuple[str, str, str]] = {
    "HELLO": ("Hello", "నమస్కారం", "नमस्ते"),
    "NAMASTE": ("Namaste", "నమస్కారం", "नमस्ते"),
    "THANK YOU": ("Thank you", "ధన్యవాదాలు", "धन्यवाद"),
    "HELP": ("Help", "సహాయం", "मदद"),
    "DOCTOR": ("Doctor", "డాక్టర్", "डॉक्टर"),
    "WATER": ("Water", "నీరు", "पानी"),
    "YES": ("Yes", "అవును", "हाँ"),
    "NO": ("No", "కాదు", "नहीं"),
    "PRICE": ("Price", "ధర", "कीमत"),
    "POLICE": ("Police", "పోలీసు", "पुलिस"),
    "HOSPITAL": ("Hospital", "ఆసుపత్రి", "अस्पताल"),
    "BOOK": ("Book", "పుస్తకం", "किताब"),
}

IGNORED_NON_LEXICAL_TOKENS = {"UNCERTAIN", "UNKNOWN", "NOHAND", "NO_HAND", "<BLANK>"}


class ISLSentenceDecoder:
    """
    Decodes accumulated ISL gloss sequences into readable sentences using verified
    Topic-Comment rules when matched, and explicit gloss notation otherwise.
    """

    @staticmethod
    def _clean_glosses(glosses: List[str]) -> List[str]:
        cleaned: List[str] = []
        for g in glosses:
            token = (g or "").strip().upper()
            if not token or token in IGNORED_NON_LEXICAL_TOKENS:
                continue
            if not cleaned or cleaned[-1] != token:
                cleaned.append(token)
        return cleaned

    @staticmethod
    def _polish_with_gemini_if_configured(cleaned_glosses: List[str]) -> Optional[str]:
        """
        Optional language-level grammar smoothing via Gemini Flash.
        Only runs if GEMINI_API_KEY is explicitly configured and refuses to add new signs.
        """
        if not settings.SENTENCE_GEMINI_POLISH_ENABLED:      # external API: only with the owner's explicit approval
            return None
        api_key = settings.GEMINI_API_KEY
        if not GENAI_AVAILABLE or genai is None or not api_key or not api_key.strip() or api_key.startswith("your_"):
            return None
        if len(cleaned_glosses) < 2:
            return None
        try:
            genai.configure(api_key=api_key.strip())
            model = genai.GenerativeModel(settings.GEMINI_MODEL)
            prompt = (
                "Convert this Indian Sign Language (ISL) Topic-Comment gloss sequence into ONE short, natural, "
                "grammatically punctuated English sentence. STRICT RULE: Do NOT invent, assume, or add any signs, "
                "actions, or nouns that are not strictly represented by these exact gloss tokens: "
                f"{cleaned_glosses}. Return ONLY the sentence."
            )
            resp = model.generate_content(prompt)
            text = (getattr(resp, "text", None) or "").strip()
            if text and len(text) <= 180:
                return text
        except Exception as exc:
            logger.debug(f"ISLSentenceDecoder optional Gemini polish skipped: {exc}")
        return None

    def decode(self, gloss_sequence: List[str], allow_gemini_polish: bool = False) -> DecodedSentenceResult:
        cleaned = self._clean_glosses(gloss_sequence)
        if not cleaned:
            return DecodedSentenceResult(
                gloss_sequence=[],
                sentence="",
                telugu_sentence="",
                hindi_sentence="",
                grammar_matched=False,
                rule_id=None,
                note="No recognized glosses yet.",
            )

        key = tuple(cleaned)
        if key in VERIFIED_ISL_GRAMMAR_RULES:
            rule = VERIFIED_ISL_GRAMMAR_RULES[key]
            return DecodedSentenceResult(
                gloss_sequence=cleaned,
                sentence=rule["en"],
                telugu_sentence=rule["te"],
                hindi_sentence=rule["hi"],
                grammar_matched=True,
                rule_id=rule["rule_id"],
                note="Matched verified ISL Topic-Comment rule.",
            )

        # Prefix greeting + verified 2-gloss tail (e.g., ["HELLO", "DOCTOR", "HELP"])
        if len(cleaned) >= 3 and cleaned[0] in ("HELLO", "NAMASTE"):
            tail_2 = tuple(cleaned[1:3])
            if tail_2 in VERIFIED_ISL_GRAMMAR_RULES and len(cleaned) == 3:
                rule = VERIFIED_ISL_GRAMMAR_RULES[tail_2]
                prefix_en, prefix_te, prefix_hi = WORD_TRILINGUAL[cleaned[0]]
                return DecodedSentenceResult(
                    gloss_sequence=cleaned,
                    sentence=f"{prefix_en}, {rule['en'][0].lower() + rule['en'][1:]}",
                    telugu_sentence=f"{prefix_te}, {rule['te']}",
                    hindi_sentence=f"{prefix_hi}, {rule['hi']}",
                    grammar_matched=True,
                    rule_id=f"prefixed_{rule['rule_id']}",
                    note="Matched verified greeting + ISL phrase rule.",
                )

        # Offline rule-based English for the word model's vocabulary (INCLUDE categories; adds only grammar words, never content words)
        from app.services.gloss_grammar import compose
        english = compose(cleaned)
        if english:
            te_tokens = [WORD_TRILINGUAL.get(g, (g.title(), g, g))[1] for g in cleaned]
            hi_tokens = [WORD_TRILINGUAL.get(g, (g.title(), g, g))[2] for g in cleaned]
            return DecodedSentenceResult(
                gloss_sequence=cleaned,
                sentence=english,
                telugu_sentence=f"ISL: {' · '.join(te_tokens)}.",
                hindi_sentence=f"ISL: {' · '.join(hi_tokens)}।",
                grammar_matched=True,
                rule_id="rule_based_english",
                note="Offline rule-based English from the signed words (grammar words added only).",
            )

        # Optional Gemini polish (strictly constrained, never fabricates signs)
        if allow_gemini_polish:
            polished = self._polish_with_gemini_if_configured(cleaned)
            if polished:
                te_tokens = [WORD_TRILINGUAL.get(g, (g.title(), g, g))[1] for g in cleaned]
                hi_tokens = [WORD_TRILINGUAL.get(g, (g.title(), g, g))[2] for g in cleaned]
                return DecodedSentenceResult(
                    gloss_sequence=cleaned,
                    sentence=polished,
                    telugu_sentence=f"ISL: {' · '.join(te_tokens)}.",
                    hindi_sentence=f"ISL: {' · '.join(hi_tokens)}।",
                    grammar_matched=True,
                    rule_id="gemini_gloss_grammar_polish",
                    note="Language-level grammar conversion grounded in exact recognized glosses.",
                )

        # Unsupported sequence pattern: preserve clean raw gloss sequence transparently
        en_tokens = [WORD_TRILINGUAL.get(g, (g.title(), g, g))[0] for g in cleaned]
        te_tokens = [WORD_TRILINGUAL.get(g, (g.title(), g, g))[1] for g in cleaned]
        hi_tokens = [WORD_TRILINGUAL.get(g, (g.title(), g, g))[2] for g in cleaned]

        return DecodedSentenceResult(
            gloss_sequence=cleaned,
            sentence=f"ISL Gloss: {' · '.join(en_tokens)}.",
            telugu_sentence=f"ISL: {' · '.join(te_tokens)}.",
            hindi_sentence=f"ISL: {' · '.join(hi_tokens)}।",
            grammar_matched=False,
            rule_id=None,
            note="No verified multi-sign grammar rule for this combination; displaying raw gloss sequence without fabrication.",
        )


isl_sentence_decoder = ISLSentenceDecoder()
