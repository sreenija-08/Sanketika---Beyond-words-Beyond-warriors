import os
from typing import Optional, List, Union
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))


class Settings(BaseSettings):
    """Application and environment configuration settings."""
    APP_NAME: str = "Sanketika Backend API"
    APP_ENV: str = "development"
    DEBUG: bool = False          # safe default; set DEBUG=true in .env for development (verbose logs, auto-reload)
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"

    # JWT & Security
    # The default below is PUBLIC (it is in the source code): anyone could forge login tokens with it. Set a private SECRET_KEY in .env (e.g. `python -c "import secrets; print(secrets.token_urlsafe(48))"`).
    SECRET_KEY: str = "sanketika_super_secret_jwt_key_2026_production_change_this"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES: int = 60

    # SMTP Email Delivery Configuration (Password Reset)
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: Optional[str] = None
    SMTP_FROM_NAME: str = "Sanketika Accessibility Platform"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    FRONTEND_URL: Optional[str] = None
    FRONTEND_BASE_URL: str = "http://localhost:3000"

    @property
    def effective_frontend_url(self) -> str:
        return (self.FRONTEND_URL or self.FRONTEND_BASE_URL or "http://localhost:3000").rstrip("/")

    # Supabase & PostgreSQL Configuration (per PDF specification)
    DATABASE_URL: str = "postgresql://postgres:sanketika_password@localhost:5432/sanketika_db"
    SUPABASE_URL: Optional[str] = "https://xyzcompany.supabase.co"
    SUPABASE_KEY: Optional[str] = None

    # Sign Recognition Engine Configuration (Scikit-learn & PyTorch per PDF specification)
    SIGN_MODEL_TYPE: str = "sklearn_random_forest"
    SIGN_MODEL_PATH: str = "models/isl_sklearn_rf.joblib"
    PYTORCH_SEQUENCE_MODEL_PATH: str = "models/isl_pytorch_gru.pt"
    ALPHABET_MODEL_PATH: str = "models/isl_alphabet_model.joblib"      # A-Z / 1-10 recogniser trained on ISLAN
    ALPHABET_CONFIDENCE_THRESHOLD: float = 0.5                          # from the leave-one-signer-out confidence table in the model metrics
    HAND_LANDMARKER_MODEL_PATH: str = "models/hand_landmarker.task"
    TWO_HAND_FEATURE_DIM: int = 128
    TEMPORAL_SEQUENCE_LENGTH: int = 30
    SIGN_CONFIDENCE_THRESHOLD: float = 0.70
    # Streaming engine policy. DEFAULT = model-only: when the trained sequence model is unsure the answer is "Sign not recognized", never a guess.
    # Evidence (PROJECT_PROGRESS.md, 2026-12-16): the geometric rules carry hard-coded per-rule scores (0.81-0.94), not probabilities, and on 272 real colour/season clips they fired a
    # built-in word on 57% of hand frames (Price 19%, Thank You 17%, No 8%, Hello 8%) although none of those clips is a built-in sign; even a >=0.90 gate still passes false Hello/Doctor/Water.
    # Replay of held-out clips: model-only 75% first-word accuracy vs hybrid 37.5%. Built-in signs stay available through the snapshot/preset path and, for streaming, per request via
    # `engine: "builtin"` on /predict-sequence. Setting this to true enables the (measured, lossy) hybrid for every request that does not say `engine: "model"`.
    SEQUENCE_GEOMETRIC_FALLBACK: bool = False
    # Rejection gates for the trained colour/season model (it has NO "not a colour sign" class, so any hand it is shown gets one of its 17 words).
    # Measured 2026-12-16 (PROJECT_PROGRESS.md): 64% of held-still ISLAN letter/digit hands produced a colour/season word, 40% of them "Brown".
    # A word is only accepted when the recent window (a) is long enough, (b) has both hands visible often enough (80% of the training frames had both),
    # and (c) contains real movement (the trained signs are gestures, not held poses). 0 / 0.0 disables a gate.
    # Defaults = the measured config "window 15 + both>=0.5 + motion>=0.012" (replay of 48 held-out clips + 140 ISLAN hands held still with 0.003 landmark jitter):
    # false words 63% -> 13%, correct first word 36/48 -> 20/48 (3 wrong, 25 none). Thresholds are NOT validated on a real webcam; tune via .env-free env vars if needed.
    # Built-in (rule-based) words: only while the hand is held still. 0 frames disables.
    SEQUENCE_BUILTIN_HOLD_FRAMES: int = 8
    SEQUENCE_BUILTIN_MAX_MOTION: float = 0.01
    SEQUENCE_MODEL_MIN_WINDOW: int = 15
    # 2026-12-16 (263-word INCLUDE model): the both-hands gate is OFF. 280 of 669 test clips are one-handed signs; with the gate on, only 2.9% of them were recognised.
    # Live replay of 669 test clips at threshold 0.7: gate 0.5 -> 26.8% correct / 3.3% wrong; gate 0.0 -> 31.4% correct / 3.7% wrong; still-hand false words 2.0% either way.
    # Evidence: backend/models/eval/m263_*.json (scripts/eval_word_model_live.py). Not signer-independent; not webcam-validated.
    SEQUENCE_MODEL_MIN_BOTH_RATIO: float = 0.0
    SEQUENCE_MODEL_MIN_MOTION: float = 0.012
    # 2026-12-17: how the trained word model decides live. "segment" = collect the whole sign while hands are up, decide ONCE when the hands are lowered
    # (SEQUENCE_SEGMENT_END_NO_HAND_FRAMES frames without a hand), on the whole sign resampled to 30 frames - exactly how the model was trained and tested.
    # "rolling" = the old rolling-window vote (measured: 0% words at the browser's ~6.5 frames/s, because a sign ends before 15 frames + 3 agreeing votes).
    SEQUENCE_MODEL_DECISION: str = "segment"
    # Frames without a hand that END a sentence (word decided at 4). 16 frames ~ 2.4 s at the browser rate, so you have time to start the next word.
    SEQUENCE_SENTENCE_PAUSE_FRAMES: int = 16
    # Live "Sentences" mode: whole-sentence model (closed set, ISL-CSLTR; scripts/train_sentence_model_v2.py).
    SENTENCE_MODEL_PATH: str = "models/isl_sentence_v2.pt"
    # Hand-free frames that END a sentence: inside ISL-CSLTR sentences a hand gap of >= 6 browser frames occurs in 0.4% of videos (>= 4: 4.1%).
    SENTENCE_SEGMENT_END_NO_HAND_FRAMES: int = 6
    SENTENCE_SEGMENT_MAX_FRAMES: int = 70        # ~10 s at the browser rate (longest training sentence ~6 s)
    SENTENCE_SEGMENT_MIN_FRAMES: int = 6
    # 4-fold over ISL-CSLTR at the browser rate (models/isl_sentence_v2_metrics.json): @0.5 24.0% right / 17.4% wrong; @0.6 20.4% / 10.3%; @0.7 15.0% / 6.0%.
    # Below the threshold the app shows the 3 closest sentences to tap (top-3 contains the right one 57% of the time).
    SENTENCE_CONFIDENCE: float = 0.6
    # Measured 2026-12-17 (scripts/eval_segment_live.py, browser rate ~6.5 frames/s, models/eval/segment_live_*.json): hands-down frames 2/3/4 -> val correct at 0.5:
    # 49.0 / 54.8 / 56.0 %. 4 (~0.6 s) chosen: short hand-detection dropouts no longer cut a sign in half. The browser sends 4 no-hand frames in words mode.
    SEQUENCE_SEGMENT_END_NO_HAND_FRAMES: int = 4
    SEQUENCE_SEGMENT_MIN_FRAMES: int = 5          # frames with a hand; shorter = "sign too short"
    SEQUENCE_SEGMENT_MAX_FRAMES: int = 45         # ~6.7 s at the browser rate; a longer segment is decided and a new one starts
    SEQUENCE_SEGMENT_CONFIDENCE: float = 0.4      # below this: "Not sure" + closest 3 guesses, no word added.
    # 2026-12-17 deployed model = isl_word_v2.pt (shape + motion, whole-sign training with webcam-like augmentation; copied to isl_pytorch_gru.pt).
    # Chosen on VAL through the live service at browser rate (models/eval/segment_live_isl_word_v2.json): 0.4 -> 71.0% correct / 6.2% wrong,
    # 0.5 -> 68.0 / 5.4, 0.6 -> 62.9 / 3.5. TEST at 0.4: 75.2% correct, 7.9% wrong, 16.9% "not sure"; still hands -> false word 1.2%.
    # Previous model (isl_include263_gru.pt) at 0.5: 55.2 / 15.8 / 29.0. Not signer-independent; not webcam-validated.
    # Teach mode / personal word model (2026-12-17). Relative paths are relative to the backend folder. Local single-device feature: the personal model
    # is fine-tuned from the base word model on the user's own webcam samples (plus INCLUDE replay so other words are not forgotten).
    WORD_MODEL_PERSONAL_PATH: str = "models/isl_word_personal.pt"
    USE_PERSONAL_WORD_MODEL: bool = True
    TEACH_DATA_DIR: str = "data/teach"
    TEACH_MIN_SAMPLES_PER_WORD: int = 3
    TEACH_TRAIN_STEPS: int = 240                   # fine-tuning steps (12 of your samples + 20 INCLUDE replay clips per step)
    TEACH_REPLAY_LANDMARKS: str = "../data/include_full/landmarks.npz"
    TEACH_REPLAY_INDEX: str = "../data/include_full/landmarks_index.json"
    TEACH_REPLAY_RECORDS: str = "../data/include_full/include_full_records.jsonl"
    # Every live word-mode sign is saved here as hand landmarks only (no video) for diagnosis; "" disables.
    SEQUENCE_LIVE_CAPTURE_DIR: str = "data/live_captures"

    # Speech Recognition Engine Configuration (Whisper)
    WHISPER_MODEL_SIZE: str = "base"
    WHISPER_DEVICE: str = "cpu"

    # Gemini Flash & RAG Knowledge Base Configuration
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    # Tried in order only if GEMINI_MODEL fails (e.g. retired or overloaded). Comma-separated.
    # gemini-3.5-flash was dropped as a backup on 2026-12-18: it took 29-31 s per answer, beyond the 30 s timeout.
    GEMINI_FALLBACK_MODELS: str = "gemini-flash-lite-latest,gemini-3.1-flash-lite"
    GEMINI_TIMEOUT_SECONDS: float = 30.0
    # Hard limit for one Mitra answer across the main and fallback models (no new model is tried after this).
    GEMINI_TOTAL_BUDGET_SECONDS: float = 45.0
    # Sentence polishing of recognised signs via Gemini (external, paid API). OFF until the owner explicitly approves Gemini use (2026-12-17).
    SENTENCE_GEMINI_POLISH_ENABLED: bool = False

    # Universal Translator. Google Cloud Translation (Basic, v2) is used when GOOGLE_TRANSLATE_API_KEY is set
    # (a Google Cloud API key with the Cloud Translation API enabled; the Gemini key does NOT give this access).
    # TRANSLATION_ENGINE: "auto" = Google if its key is set, otherwise Gemini; "google" or "gemini" = only that one.
    GOOGLE_TRANSLATE_API_KEY: Optional[str] = None
    TRANSLATION_ENGINE: str = "auto"
    TRANSLATION_TIMEOUT_SECONDS: float = 20.0
    # Whisper model for the translator's speech input (better Telugu/Hindi than "base"). Loaded on first use from
    # WHISPER_MODEL_DIR (default backend/models/whisper); never downloaded by the app. Missing -> WHISPER_MODEL_SIZE.
    TRANSLATOR_WHISPER_MODEL_SIZE: str = "small"
    WHISPER_MODEL_DIR: Optional[str] = None
    # Offline Telugu/Hindi voices for the translator (Meta MMS-TTS, CC-BY-NC-4.0): <dir>/mms-tts-tel, <dir>/mms-tts-hin.
    # Default backend/models/tts. Never downloaded by the app; a missing voice is reported as unavailable.
    TTS_MODEL_DIR: Optional[str] = None
    # Spoken languages the translator transcribes with Gemini instead of Whisper (comma separated). Whisper turns
    # Telugu speech into nonsense; Gemini transcribed it accurately in tests. The recording is sent to Google.
    TRANSLATOR_GEMINI_SPEECH_LANGUAGES: str = "te,hi"
    TRANSLATOR_WARMUP: bool = True          # load language-id + Telugu/Hindi voices in the background when the page opens
    TRANSLATOR_SPEECH_TIMEOUT_SECONDS: float = 20.0   # one Gemini transcription attempt
    TRANSLATOR_SPEECH_BUDGET_SECONDS: float = 28.0    # all attempts (primary + fallback models) for one recording
    TTS_SPEAKING_RATE: float = 0.9          # a little slower than the voices' default: clearer in listening tests
    CHROMA_PERSIST_DIRECTORY: str = "data/chroma_db"
    RAG_SIMILARITY_THRESHOLD: float = 0.20
    # Documents scoring more than this below the best match are not given to Gemini as context.
    RAG_RELATIVE_MARGIN: float = 0.12

    # CORS Configuration
    ALLOWED_ORIGINS: Union[str, List[str]] = (
        "http://localhost:3000,http://127.0.0.1:3000,http://[::1]:3000,"
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080"
    )

    @property
    def cors_origins(self) -> List[str]:
        if isinstance(self.ALLOWED_ORIGINS, list):
            return self.ALLOWED_ORIGINS
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]

    model_config = SettingsConfigDict(
        env_file=_BACKEND_ENV_PATH,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


PUBLIC_DEFAULT_SECRET_KEY = Settings.model_fields["SECRET_KEY"].default


def security_findings(s: "Settings") -> List[str]:
    """Insecure-configuration findings for startup (never includes secret values)."""
    findings: List[str] = []
    if s.SECRET_KEY == PUBLIC_DEFAULT_SECRET_KEY:
        findings.append("SECRET_KEY is the public default from the source code: login tokens can be forged. Set a private SECRET_KEY in .env.")
    elif len(s.SECRET_KEY) < 32:
        findings.append("SECRET_KEY is shorter than 32 characters.")
    if s.DEBUG:
        findings.append("DEBUG is on (verbose logs, auto-reload); turn it off outside development.")
    return findings


def enforce_security(s: "Settings") -> List[str]:
    """Returns the findings; in a production environment an insecure SECRET_KEY stops the server from starting instead of running with forgeable tokens."""
    findings = security_findings(s)
    if s.APP_ENV.strip().lower() in ("production", "prod") and any(f.startswith("SECRET_KEY") for f in findings):
        raise RuntimeError("Refusing to start in production: " + " ".join(f for f in findings if f.startswith("SECRET_KEY")))
    return findings


settings = Settings()
