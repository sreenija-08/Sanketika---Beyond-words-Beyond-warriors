import hashlib
import json
import math
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings
from app.core.logging import logger

# Safe optional imports for ChromaDB and Sentence Transformers
try:
    import chromadb
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.info("ChromaDB library not installed. Vector search will use built-in TF-IDF vector space engine.")

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.info("SentenceTransformers not installed. Vector embeddings will use built-in semantic vectorizer.")


# =====================================================================
# ISL KNOWLEDGE BASE
# Two kinds of entries (field "verification"):
#  - "unverified": the original 10 sign-description notes below. They used to name sources such as
#    "ISLRTC Healthcare & Hospital Accessibility Guide", but no such document could be traced, and several
#    descriptions (HELP, THANK YOU, PLEASE, SORRY, WATER, YES, NO) closely match American Sign Language signs.
#    They are kept so Mitra can still describe them, but every answer that uses them must say they are unverified.
#  - "sourced": facts read from a cited public page or from SANKETIKA's own code/data (SOURCED_KNOWLEDGE below).
# =====================================================================

UNVERIFIED_SOURCE = "SANKETIKA project notes (not checked against the ISLRTC dictionary)"

ISL_KNOWLEDGE_BASE: List[Dict[str, str]] = [
    {
        "id": "isl_alphabets_fingerspelling",
        "title": "ISL Two-Handed Fingerspelling & Manual Alphabet (A-Z)",
        "category": "alphabets",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Indian Sign Language (ISL) uses a distinctive two-handed fingerspelling alphabet derived from British Sign Language (BSL), "
            "making it fundamentally different from American Sign Language (ASL) which is single-handed. "
            "Key Rules for ISL Fingerspelling:\n"
            "1. Base & Pen Principle: The non-dominant hand acts as the base (or paper), while the dominant hand acts as the pen/indicator.\n"
            "2. Vowels (A, E, I, O, U): Signed by pointing the dominant index finger to the fingertips of the non-dominant open hand in order: "
            "Thumb is A, Index is E, Middle is I, Ring is O, and Pinky is U.\n"
            "3. Consonants: Formed using two-handed shapes. For example, 'B' is formed by joining the index and thumb of both hands in circles touching each other (mimicking glasses). "
            "'D' is formed by touching dominant index and thumb to non-dominant vertical index finger.\n"
            "4. Usage: Fingerspelling is strictly reserved for proper nouns (people's names, cities) or technical terms lacking an established sign."
        )
    },
    {
        "id": "isl_numbers_counting",
        "title": "ISL Numerical Signs & Counting (1 to 10+)",
        "category": "numbers",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Counting and numerals in Indian Sign Language:\n"
            "1. Numbers 1 to 5: Displayed with the palm facing inward towards the signer's chest, raising fingers in order (Index=1, Index+Middle=2, etc.).\n"
            "2. Numbers 6 to 9: Executed using two hands. Non-dominant hand holds an open palm facing forward, while dominant fingers tap to represent digits.\n"
            "3. Number 10: Dominant hand forms a closed fist with thumb upright, shaking gently sideways, or displaying both open palms (5 + 5).\n"
            "4. Money / Currency: Signed by rubbing the dominant thumb against index finger (mimicking counting rupee notes) followed by the number."
        )
    },
    {
        "id": "isl_greetings_courtesies",
        "title": "ISL Greetings, Introductions & Polite Expressions",
        "category": "greetings",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Daily polite interaction signs in Indian Sign Language:\n"
            "1. HELLO / NAMASTE: Palms pressed together at chest height (traditional Namaste) accompanied by a respectful slight bow, "
            "or open dominant hand waving gently at eye level with a warm, friendly smile.\n"
            "2. THANK YOU (Dhanyavaad): no checked ISL description. The description that used to be here matched the American Sign Language (ASL) sign, so it was removed. "
            "Real ISL recordings in SANKETIKA: the word 'Thank you' on the Word Sign Practice page (INCLUDE dataset) and the "
            "'Thank you so much' video in Scenario Assist (ISL-CSLTR corpus).\n"
            "3. PLEASE (Kripaya): Open palm makes a gentle clockwise circular rubbing motion flat over the center of the chest (heart).\n"
            "4. SORRY (Maaf kijiye): Closed fist makes small circular rubbing motions over the chest, accompanied by an apologetic facial expression.\n"
            "5. WELCOME: Both open palms facing upward at waist height, sweeping inward toward the body."
        )
    },
    {
        "id": "isl_healthcare_medical",
        "title": "ISL Healthcare, Medical & Clinical Terminology",
        "category": "healthcare",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Standardized healthcare terminology in Indian Sign Language:\n"
            "1. DOCTOR: no checked ISL description and no ISL recording in SANKETIKA yet. The description that used to be here matched the American Sign Language (ASL) sign, so it was removed. Check the ISLRTC dictionary.\n"
            "2. HOSPITAL: A compound sign combining MEDICINE (rubbing thumb and index together) followed by BUILDING (flat open hands outlining a triangular roof and vertical walls).\n"
            "3. MEDICINE / PHARMACY: Rubbing dominant thumb and index finger together near chest height, mimicking holding a tablet/pill.\n"
            "4. PAIN: Closed fists with extended index fingers pointing directly towards the affected body part (e.g. head, chest, stomach), "
            "twisting inward in a sharp wincing motion paired with a furrowed, pained facial expression.\n"
            "5. EMERGENCY: Shaking the letter 'E' handshape briskly side-to-side, or signing URGENT with sharp downward chop.\n"
            "6. INJECTION / VACCINE: Mimicking an injection syringe into the non-dominant upper arm or bicep using thumb and index fingers."
        )
    },
    {
        "id": "isl_emergency_safety",
        "title": "ISL Emergency, Safety, Police & Urgent Assistance Signs",
        "category": "emergency",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Critical emergency and safety signs in Indian Sign Language:\n"
            "1. HELP (Madad): no checked ISL description. The description that used to be here matched the American Sign Language (ASL) sign, so it was removed. "
            "Real ISL recording in SANKETIKA: the 'Help me' video in Scenario Assist (ISL-CSLTR corpus).\n"
            "2. POLICE: Dominant index and middle fingers tap twice onto the right shoulder seam where a police officer's rank insignia badge rests.\n"
            "3. FIRE (Aag): Fingers of both hands held palms facing signer at chest level, wiggling fingers rapidly while moving hands upward to mimic rising flames, with an alarmed expression.\n"
            "4. DANGER (Khatra): Both arms crossed over the chest in an 'X' shape, followed by opening hands outward sharply with an alert, wide-eyed facial expression.\n"
            "5. AMBULANCE: Right hand held above the head making a circular flashing beacon gesture while mouthing the siren."
        )
    },
    {
        "id": "isl_grammar_nmm",
        "title": "ISL Grammar: Non-Manual Markers (NMMs) and Facial Expressions",
        "category": "grammar",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Non-Manual Markers (NMMs) are essential grammatical markers in ISL produced by the face, head, and upper torso:\n"
            "1. Wh-Questions (Who, What, Where, When, Why, How): The eyebrows are distinctly furrowed (pulled down together), "
            "eyes narrowed, and the head tilted slightly to the side.\n"
            "2. Polar (Yes/No) Questions: Eyebrows are raised high, eyes widened, and the head tilted slightly forward toward the listener.\n"
            "3. Negation: Side-to-side headshake executed simultaneously while signing 'NO', 'NOT', or 'NEVER'.\n"
            "4. Mouth Morphemes: Mouth movements qualify adverbs and size. Puffing cheeks indicates large bulk; pressed lips indicate precision or difficulty."
        )
    },
    {
        "id": "isl_grammar_topic_comment",
        "title": "ISL Syntax: Topic-Comment Word Order and Spatial Indexing",
        "category": "grammar",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Word order and spatial grammar in Indian Sign Language:\n"
            "1. Topic-Comment Structure: ISL does NOT follow English Subject-Verb-Object (SVO) order. "
            "The topic (the entity or context established) is signed first, and the comment (the action, description, or question about it) follows.\n"
            "Example: 'Where is the hospital?' is structured in ISL as: [ HOSPITAL / WHERE / (furrowed eyebrows) ].\n"
            "Example: 'The doctor gave medicine' is structured as: [ DOCTOR / MEDICINE / GIVE ].\n"
            "2. Spatial Indexing (Loci): The signer designates imaginary points in the 3D space in front of them to represent people, places, or objects. "
            "Pointing back to that locus refers to that entity throughout the conversation without re-spelling."
        )
    },
    {
        "id": "isl_daily_vocabulary_food_water",
        "title": "ISL Daily Living Vocabulary: Food, Water, Family, Time",
        "category": "daily_life",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Essential daily living signs in Indian Sign Language:\n"
            "1. WATER (Paani): no checked ISL description. The description that used to be here matched the American Sign Language (ASL) sign, so it was removed. "
            "Real ISL recordings in SANKETIKA: the 'I need water' and 'Bring water for me' videos in Scenario Assist (ISL-CSLTR corpus).\n"
            "2. FOOD / EAT (Khana): Pinch fingertips of dominant hand together facing the mouth, tapping toward the open mouth twice.\n"
            "3. TIME (Samay): Dominant index finger taps the top of the non-dominant wrist twice, pointing to where a wristwatch is worn.\n"
            "4. YES: Closed fist held at shoulder height nodding up and down from the wrist, mimicking a head nod.\n"
            "5. NO: Extended index and middle fingers snap shut against the thumb, or index finger shakes side-to-side horizontally."
        )
    },
    {
        "id": "isl_transit_travel",
        "title": "ISL Public Transit, Railway & Travel Navigation Vocabulary",
        "category": "transit",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Public transportation signs in Indian Sign Language:\n"
            "1. TRAIN: Extended index fingers of both hands held horizontally, sliding one over the other in forward chugging motion along a track.\n"
            "2. TICKET: Bent index and thumb of non-dominant hand forming a card slot, while dominant index punches into it.\n"
            "3. PLATFORM: Flat horizontal palm representing platform base, with opposite hand indicating platform numeral.\n"
            "4. DELAY / WAIT: Open hand facing listener shaking side to side, followed by clock gesture."
        )
    },
    {
        "id": "isl_shopping_commerce",
        "title": "ISL Shopping, UPI, Payment & Retail Commerce Signs",
        "category": "shopping",
        "source": UNVERIFIED_SOURCE,
        "verification": "unverified",
        "content": (
            "Retail and shopping signs in Indian Sign Language:\n"
            "1. PRICE / COST: Dominant thumb rubbing against the side of the index finger mimicking counting rupee notes.\n"
            "2. UPI / QR CODE: Left hand held upright mimicking a counter QR stand, while right hand mimics holding a smartphone and pointing camera at it.\n"
            "3. BILL / RECEIPT: Flat hand tracing a rectangular receipt paper vertically downward.\n"
            "4. EXPENSIVE: Sign for PRICE followed by flinging open hand outward and down with wide eyes."
        )
    }
]


WIKI_IPSL = "Wikipedia: Indo-Pakistani Sign Language (en.wikipedia.org/wiki/Indo-Pakistani_Sign_Language)"
ISLRTC_SITE = "ISLRTC website (islrtc.nic.in, About Us page)"
SANKETIKA_DOCS = "SANKETIKA project documentation and code (README.md, DATASET_STATUS.md, PROJECT_PROGRESS.md)"

SOURCED_KNOWLEDGE: List[Dict[str, str]] = [
    {
        "id": "isl_overview",
        "title": "What Indian Sign Language (ISL) is",
        "category": "about_isl",
        "source": f"{WIKI_IPSL}; {ISLRTC_SITE}",
        "verification": "sourced",
        "content": (
            "What is Indian Sign Language? Indian Sign Language (ISL) is the sign language used by deaf people in India. "
            "Wikipedia describes it (under the name Indo-Pakistani Sign Language) as the predominant sign language in the Indian subcontinent, "
            "used by at least 15 million deaf signers.\n"
            "1. It is a visual language with its own grammar. Wikipedia notes that, despite a common assumption, it is not a manual "
            "representation of spoken English or Hindi and is unrelated to either language.\n"
            "2. It has regional varieties. Wikipedia lists varieties such as Mumbai-Delhi, Kolkata and Bangalore-Chennai-Hyderabad, and one study "
            "found Delhi signs different enough from Bengal signs to impede mutual intelligibility. A sign learned in one city can differ in another.\n"
            "3. Some elements come from British Sign Language (BSL). Most signers use fingerspelling based on BSL fingerspelling; "
            "isolated groups use a Devanagari-based fingerspelling system.\n"
            "4. ISLRTC (Indian Sign Language Research and Training Centre) was established on 28 September 2015 under the Department of "
            "Empowerment of Persons with Disabilities, Ministry of Social Justice and Empowerment, Government of India, to promote and develop "
            "sign language and the training of teachers and interpreters. Its website islrtc.nic.in links to its ISL dictionary and YouTube channel, "
            "which are the reference to check how a sign is made.\n"
            "5. ISLRTC's About Us page states that the 2011 Census counted about 50 lakh deaf persons in India and that India has fewer than 300 certified interpreters."
        ),
    },
    {
        "id": "isl_vs_spoken_hindi",
        "title": "How ISL differs from spoken Hindi and English (grammar)",
        "category": "about_isl",
        "source": f"{WIKI_IPSL} (Grammar section, citing Zeshan 2003)",
        "verification": "sourced",
        "content": (
            "Difference between Indian Sign Language and spoken Hindi or English:\n"
            "1. Channel: ISL is seen, not heard. It uses the hands, face, body and the space in front of the signer. "
            "Hindi and English are spoken languages carried by sound (and written in a script).\n"
            "2. Separate language: ISL is not Hindi or English made with the hands; it is unrelated to either language and has its own grammar.\n"
            "3. Word order: ISL sentences are always predicate final (the verb or main predicate comes last). Temporal expressions usually come first, "
            "and a functional particle always follows the predicate.\n"
            "4. Questions: question words like WHAT or WHERE are placed at the end of the sentence, for example BANK WHERE = 'Where is the bank?' "
            "and SICK WHO = 'Who is sick?'.\n"
            "5. Tense: there is no temporal inflection (verbs do not change for tense). Past, present and future are shown with signs for before, then and after.\n"
            "6. Space: the use of space is a crucial feature; grammatical relations are shown with directional signs rather than word endings.\n"
            "7. Non-manual features: mouth pattern, mouth gesture, facial expression, body posture, head position and eye gaze carry meaning."
        ),
    },
    {
        "id": "sanketika_about",
        "title": "What SANKETIKA is and what it does (purpose of the app)",
        "category": "sanketika",
        "source": SANKETIKA_DOCS,
        "verification": "sourced",
        "content": (
            "Purpose of SANKETIKA: SANKETIKA (संकेतिका) is a two-way Indian Sign Language accessibility platform with the vision "
            "'One shared device. Two-way communication.' It helps Deaf, hard-of-hearing and speech-impaired people talk with hearing people "
            "at hospitals, shops, transit desks and classrooms.\n"
            "1. Live Hub: the camera recognises ISL letters and digits (36 classes) and single ISL words (313 words), one word at a time. "
            "A hearing person's speech is turned into text, and typed text can be spoken aloud (text-to-speech).\n"
            "2. Scenario Assist: ready-made phrases for places such as hospital, pharmacy, police station, railway station and bank, "
            "with text-to-speech. Some phrases have real recorded ISL videos from published datasets (CC BY 4.0); the others say that no verified video is available.\n"
            "3. Mitra: this AI learning assistant, which answers questions about ISL and SANKETIKA from its knowledge base.\n"
            "4. Academy (flashcards and quizzes with saved scores) and Learning Analytics (progress computed from the user's saved attempts).\n"
            "Honest limits: it is not continuous sentence translation; sentences are built word by word with a small set of grammar rules. "
            "The recognition models have been tested on held-out dataset clips but not yet validated on real webcams."
        ),
    },
    {
        "id": "sanketika_sign_recognition",
        "title": "How SANKETIKA recognises signs from the camera (two-handed sign recognition)",
        "category": "sanketika",
        "source": SANKETIKA_DOCS,
        "verification": "sourced",
        "content": (
            "How two-handed sign recognition works in SANKETIKA:\n"
            "1. Hand tracking: in the browser, Google MediaPipe Hands finds up to two hands in each camera frame and gives 21 landmarks "
            "(x, y, z points on the wrist and finger joints) per hand. The tracker is loaded from the internet.\n"
            "2. Two hands in one vector: each frame becomes 128 numbers: 63 for the left hand (21 x 3), 63 for the right hand, and 2 flags "
            "saying which hands are present. Because both hands are in the same vector, the model can learn how the two hands move relative to each other.\n"
            "3. Word segments: a word starts when the hands come up and ends when they are lowered. The frames of that segment are resampled to "
            "30 evenly spaced frames, and motion features are added.\n"
            "4. Word model: a BiGRU (bidirectional recurrent neural network) with attention reads the sequence and gives a probability for each of "
            "313 words. If the best probability is below 0.4, no word is added: the app says it is not sure and shows the 3 closest guesses.\n"
            "5. Letters and digits: a single frame is classified by an RBF-SVM into 36 classes (A-Z, 1-10), trained on the ISLAN dataset.\n"
            "6. Measured accuracy: words 90.6% top-1 on held-out dataset clips (not signer-independent); letters and digits 74.2% on a signer never "
            "seen in training. Real webcam accuracy has not been measured yet."
        ),
    },
    {
        "id": "emergency_medical_help_india",
        "title": "Getting emergency medical help in India (practical steps, 112)",
        "category": "emergency",
        "source": "Wikipedia: 112 (emergency telephone number), India entry; SANKETIKA Scenario Assist",
        "verification": "sourced",
        "content": (
            "What to do if you need emergency medical assistance:\n"
            "1. In India, 112 is the single emergency number for all emergencies. The older numbers 100 (police), 101 (fire and rescue) and "
            "102/108 (ambulance) are integrated into 112.\n"
            "2. If you cannot speak on the phone, ask a person near you to call 112 for you, and show them a short typed message on your phone "
            "with what happened and where you are.\n"
            "3. In SANKETIKA, Scenario Assist has Hospital and Police phrases that can be spoken aloud with text-to-speech, for example to tell staff "
            "that you need help. Recorded ISL videos exist for 'Help me', 'I got hurt', 'I am suffering from fever' and 'Grandfather is sick'.\n"
            "4. Mitra cannot call emergency services or a doctor and cannot give medical diagnoses."
        ),
    },
    {
        "id": "sanketika_architecture_usage",
        "title": "SANKETIKA architecture, technologies and how to use the app",
        "category": "sanketika",
        "source": SANKETIKA_DOCS,
        "verification": "sourced",
        "content": (
            "SANKETIKA technology stack and architecture:\n"
            "1. Frontend: React 18, Vite, Tailwind CSS and Recharts, with English, Telugu and Hindi interface text. Backend: FastAPI with SQLAlchemy "
            "and Alembic, JWT login (HS256) and bcrypt-hashed passwords. Database: Supabase PostgreSQL (SQLite for tests and offline mode).\n"
            "2. Recognition: MediaPipe Hands for hand landmarks (in the browser, and a server-side extractor for snapshots), a PyTorch BiGRU with "
            "attention for words, and a scikit-learn RBF-SVM for letters and digits.\n"
            "3. Speech and AI: Whisper (base) with FFmpeg for speech-to-text, pyttsx3 and the browser for text-to-speech, ChromaDB with a "
            "sentence-transformer model (all-MiniLM-L6-v2) for knowledge retrieval, and Google Gemini for Mitra's answers.\n"
            "How to use it (sidebar): Dashboard; Live Communication Hub (press Start Recognition to sign to the camera in Letter / Digit or word "
            "mode, Start Recording to turn a hearing person's speech into text, and Speak Text to read typed text aloud); Scenario Assist "
            "(choose a place, then a phrase to speak it or open its sign guide); Mitra AI Assistant; ISL Academy with Vocabulary Flashcards and "
            "Quizzes; Word Sign Practice and Sentence Practice pages; Learning Analytics; Profile. The camera tracker needs an internet connection."
        ),
    },
    {
        "id": "sanketika_limits_future",
        "title": "SANKETIKA current limitations and remaining work (future improvements)",
        "category": "sanketika",
        "source": SANKETIKA_DOCS,
        "verification": "sourced",
        "content": (
            "Current limitations of SANKETIKA and work that remains (as recorded in the project documentation):\n"
            "1. No continuous sign language translation: words are recognised one at a time, and a small set of grammar rules builds sentences; "
            "no sentence-level model is deployed for live use.\n"
            "2. Accuracy has been measured on held-out dataset clips, not on real webcams; the word model is not signer-independent "
            "(the datasets have no signer IDs or few signers).\n"
            "3. Only some Scenario Assist phrases have recorded ISL videos; Mitra's ten built-in sign descriptions are unverified and need checking "
            "against the ISLRTC dictionary.\n"
            "4. The camera hand tracker is loaded from the internet. Password-reset e-mail needs SMTP settings.\n"
            "Remaining work recorded by the project: webcam validation with real signers, signer-independent evaluation, more verified ISL "
            "videos and sign descriptions, a continuous sentence model, and migrating Mitra to Google's newer google-genai SDK."
        ),
    },
]


def _video_catalog_document() -> Optional[Dict[str, str]]:
    """One entry listing the real recorded ISL sentence videos shipped with Scenario Assist (backend/app/data/isl_video_catalog.json)."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "isl_video_catalog.json")
    try:
        with open(path, encoding="utf-8") as fh:
            catalog = json.load(fh)
    except Exception as e:
        logger.warning(f"RAGKnowledgeEngine: ISL video catalog not loaded ({type(e).__name__}).")
        return None
    lines = []
    for v in catalog.get("videos", []):
        places = sorted({p for ph in v.get("phrases", []) for p in ph.get("places", [])})
        lines.append(f"- \"{v['signed_sentence']}\" (Scenario Assist places: {', '.join(places)})")
    if not lines:
        return None
    return {
        "id": "sanketika_verified_isl_videos",
        "title": "Recorded ISL videos you can watch in SANKETIKA (how to sign hello, help, thank you and other phrases)",
        "category": "sanketika",
        "source": "ISL-CSLTR and ISLVT datasets (CC BY 4.0), shipped in SANKETIKA Scenario Assist",
        "verification": "sourced",
        "content": (
            "To see how a phrase is really signed, watch a recorded ISL video instead of relying on a text description. "
            f"SANKETIKA Scenario Assist includes {len(lines)} recorded ISL sentence videos from published research datasets (CC BY 4.0). "
            "Open Scenario Assist, choose the place, find the phrase and open its sign guide. Videos available:\n" + "\n".join(lines)
        ),
    }


_catalog_doc = _video_catalog_document()
ISL_KNOWLEDGE_BASE.extend(SOURCED_KNOWLEDGE + ([_catalog_doc] if _catalog_doc else []))


# =====================================================================
# RAG VECTOR RETRIEVAL ENGINE
# =====================================================================

class RAGKnowledgeEngine:
    """
    RAG Vector Store & Semantic Retrieval Engine:
    - Indexes ISL knowledge base using ChromaDB and SentenceTransformers when available.
    - Implements high-accuracy semantic vector space cosine similarity fallback.
    - Enforces similarity threshold: returns empty match if query is irrelevant or outside ISL scope.
    """

    def __init__(self):
        self.documents = list(ISL_KNOWLEDGE_BASE)
        self.chroma_client = None
        self.chroma_collection = None
        self.embedder = None
        self._init_vector_store()

    def _resolve_chroma_dir(self) -> str:
        raw_dir = settings.CHROMA_PERSIST_DIRECTORY
        if os.path.isabs(raw_dir):
            return raw_dir
        backend_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        return os.path.join(backend_root, raw_dir)

    def _init_vector_store(self):
        """Initializes ChromaDB collection with cosine distance or vector fallback."""
        if CHROMADB_AVAILABLE and SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                chroma_dir = self._resolve_chroma_dir()
                os.makedirs(chroma_dir, exist_ok=True)
                self.chroma_client = chromadb.PersistentClient(path=chroma_dir)
                try:
                    self.embedder = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
                except Exception:
                    self.embedder = SentenceTransformer("all-MiniLM-L6-v2")

                col_name = "sanketika_isl_knowledge"
                texts = [f"{doc['title']}\n{doc['content']}" for doc in self.documents]
                # Fingerprint of the indexed text: the index is rebuilt whenever any entry changes, not only when the count changes.
                kb_hash = hashlib.sha256("\n\n".join(f"{d['id']}\n{t}" for d, t in zip(self.documents, texts)).encode("utf-8")).hexdigest()[:16]
                collection_meta = {"hnsw:space": "cosine", "kb_hash": kb_hash}
                existing = self.chroma_client.get_or_create_collection(name=col_name, metadata=collection_meta)
                # Rebuild if the metric is not cosine (legacy collections used L2) or the knowledge text changed
                if (not existing.metadata or existing.metadata.get("hnsw:space") != "cosine"
                        or existing.metadata.get("kb_hash") != kb_hash or existing.count() != len(self.documents)):
                    self.chroma_client.delete_collection(col_name)
                    existing = self.chroma_client.get_or_create_collection(name=col_name, metadata=collection_meta)
                self.chroma_collection = existing

                # Populate collection if empty
                if self.chroma_collection.count() == 0:
                    ids = [doc["id"] for doc in self.documents]
                    metadatas = [
                        {"title": doc["title"], "category": doc["category"], "source": doc["source"]}
                        for doc in self.documents
                    ]
                    embeddings = self.embedder.encode(texts, normalize_embeddings=True).tolist()
                    self.chroma_collection.add(
                        ids=ids,
                        documents=texts,
                        embeddings=embeddings,
                        metadatas=metadatas,
                    )
                logger.info(
                    f"RAGKnowledgeEngine: ChromaDB cosine collection initialized "
                    f"({self.chroma_collection.count()} ISL documents indexed)."
                )
            except Exception as e:
                logger.warning(f"RAGKnowledgeEngine: ChromaDB initialization error: {e}. Using vector fallback.")
                self.chroma_collection = None

    def add_document(self, doc: Dict[str, str]):
        """Dynamically adds or updates an ISL learning document in the knowledge base."""
        self.documents.append(doc)
        if self.chroma_collection and self.embedder:
            try:
                text = f"{doc['title']}\n{doc['content']}"
                emb = self.embedder.encode([text]).tolist()
                self.chroma_collection.add(
                    ids=[doc["id"]],
                    documents=[text],
                    embeddings=emb,
                    metadatas=[{"title": doc["title"], "category": doc.get("category", "general"), "source": doc.get("source", "ISLRTC")}]
                )
            except Exception as e:
                logger.error(f"Failed to add document to ChromaDB: {e}")

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return [w.lower() for w in re.findall(r"\w+", text) if len(w) > 2]

    def _fallback_vector_search(self, query: str, top_k: int = 3) -> List[Tuple[Dict[str, str], float]]:
        """
        High-precision TF-IDF & semantic token cosine similarity vector space model.
        Used as reliable standalone engine or fallback.
        """
        q_tokens = self._tokenize(query)
        if not q_tokens:
            return []

        # Build term frequencies for query
        q_vec: Dict[str, float] = {}
        for t in q_tokens:
            q_vec[t] = q_vec.get(t, 0.0) + 1.0

        q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

        results = []
        for doc in self.documents:
            full_text = f"{doc['title']} {doc['category']} {doc['content']}".lower()
            d_tokens = self._tokenize(full_text)
            d_vec: Dict[str, float] = {}
            for t in d_tokens:
                d_vec[t] = d_vec.get(t, 0.0) + 1.0

            d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0

            # Cosine similarity dot product
            dot = sum(q_vec.get(t, 0.0) * d_vec.get(t, 0.0) for t in q_vec)
            cosine_sim = dot / (q_norm * d_norm)

            # Boost only on domain-specific keywords (avoid boosting generic words like 'isl'/'sign')
            generic_words = {"isl", "sign", "signs", "indian", "language", "what", "when", "where", "which"}
            for t in q_tokens:
                if t not in generic_words and len(t) > 2 and t in doc["title"].lower():
                    cosine_sim += 0.20

            results.append((doc, cosine_sim))

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def retrieve(self, query: str, top_k: int = 3) -> Tuple[List[Dict[str, str]], float]:
        """
        Retrieves relevant ISL curriculum documents matching query.
        Returns: (matched_documents, top_similarity_score)
        If top score is below RAG_SIMILARITY_THRESHOLD, returns empty list (unavailable topic).
        """
        threshold = settings.RAG_SIMILARITY_THRESHOLD
        doc_by_id = {d["id"]: d for d in self.documents}

        # 1. Try ChromaDB cosine similarity if available
        if self.chroma_collection and self.embedder:
            try:
                q_emb = self.embedder.encode([query], normalize_embeddings=True).tolist()
                chroma_res = self.chroma_collection.query(
                    query_embeddings=q_emb,
                    n_results=min(top_k, len(self.documents)),
                )
                if chroma_res and chroma_res["ids"] and len(chroma_res["ids"][0]) > 0:
                    matched_ids = chroma_res["ids"][0]
                    distances = chroma_res["distances"][0] if chroma_res.get("distances") else []
                    is_cosine = bool(self.chroma_collection.metadata and self.chroma_collection.metadata.get("hnsw:space") == "cosine")

                    generic_words = {
                        "isl", "sign", "signs", "indian", "language", "what", "when", "where",
                        "which", "how", "does", "explain", "mean", "meaning", "used", "using"
                    }
                    q_terms = {t for t in self._tokenize(query) if t not in generic_words and len(t) > 2}

                    scored_docs: List[Tuple[Dict[str, str], float]] = []
                    for idx, doc_id in enumerate(matched_ids):
                        dist = float(distances[idx]) if idx < len(distances) else 1.0
                        sim = max(0.0, 1.0 - dist) if is_cosine else max(0.0, 1.0 - (dist / 2.0))
                        doc = doc_by_id.get(doc_id)
                        if doc and sim >= threshold:
                            # Whole-word matches only (substring matching counted e.g. "hin" inside "machine").
                            doc_tokens = set(self._tokenize(f"{doc['title']} {doc['category']} {doc['content']}"))
                            exact_hits = len(q_terms & doc_tokens)
                            # Hybrid score preserves semantic threshold gate while breaking dense ties toward exact ISL concepts
                            hybrid_score = sim + min(0.30, 0.12 * exact_hits)
                            scored_docs.append((doc, hybrid_score))

                    if scored_docs:
                        scored_docs.sort(key=lambda x: x[1], reverse=True)
                        return self._keep_close_to_top(scored_docs), round(scored_docs[0][1], 3)

                    top_raw_sim = 0.0
                    if distances:
                        d0 = float(distances[0])
                        top_raw_sim = max(0.0, 1.0 - d0) if is_cosine else max(0.0, 1.0 - (d0 / 2.0))
                    return [], round(top_raw_sim, 3)
            except Exception as e:
                logger.warning(f"ChromaDB query failed: {e}. Using vector fallback.")

        # 2. Vector space cosine similarity fallback
        ranked = self._fallback_vector_search(query, top_k=top_k)
        if not ranked:
            return [], 0.0

        top_score = ranked[0][1]
        if top_score < threshold:
            # Query is outside the scope of verified ISL knowledge
            return [], round(top_score, 3)

        matched_docs = self._keep_close_to_top([(doc, score) for doc, score in ranked if score >= threshold])
        return matched_docs, round(top_score, 3)

    @staticmethod
    def _keep_close_to_top(scored_docs: List[Tuple[Dict[str, str], float]]) -> List[Dict[str, str]]:
        """Keeps only documents scoring within RAG_RELATIVE_MARGIN of the best one, so weakly related entries
        (e.g. transit vocabulary for "What is ISL?") are not handed to Gemini as context."""
        if not scored_docs:
            return []
        best = scored_docs[0][1]
        return [d for d, s in scored_docs if s >= best - settings.RAG_RELATIVE_MARGIN]


rag_knowledge_engine = RAGKnowledgeEngine()
