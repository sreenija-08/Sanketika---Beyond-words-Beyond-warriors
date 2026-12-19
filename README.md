# Sanketika (संकेतिका) — Indian Sign Language two-way accessibility platform

> **Vision:** *"One shared device. Two-way communication."*
> **Audience:** Deaf, hard-of-hearing and speech-impaired people talking with hearing people at hospitals, shops, transit desks and classrooms.

Facts about data and models live in [`DATASET_STATUS.md`](DATASET_STATUS.md); the running log is [`PROJECT_PROGRESS.md`](PROJECT_PROGRESS.md); the demo script is [`DEMO_GUIDE.md`](DEMO_GUIDE.md); the webcam checklist is [`WEBCAM_TEST_PROCEDURE.md`](WEBCAM_TEST_PROCEDURE.md). If this file disagrees with them, they win.

## What is built (verified 2026-12-16)

| Module | State |
|---|---|
| Welcome, login, register, forgot/reset password | Working (JWT login, bcrypt-hashed passwords). Password-reset e-mail needs SMTP settings, which are not configured. |
| Live Hub: letter / digit recognition | Working. RBF-SVM on ISLAN, 36 classes (A–Z, 1–10). |
| Live Hub: colour / season word recognition | Working as a **pilot**: BiGRU + attention, 17 classes from the INCLUDE dataset. |
| Live Hub: built-in signs (Hello, Namaste, Thank You, Help, Doctor, Hospital, Water, Yes, No, Price, Book, Police) | Rule-based geometry, not a trained model. Used for the sample gestures and the optional `builtin` streaming engine. |
| Snapshot recognition | Working (server extracts hand landmarks from a captured frame). |
| Live streaming recognition | Working in Chrome; **needs internet** to load the MediaPipe hand tracker. Default engine is the trained model only. |
| Sentences | **Not continuous translation.** Words are recognised one at a time; 27 hand-written rules turn a few 1–2 word sequences into sentences. No sentence-level model was trained. |
| Speech | *Record Voice* uses Chrome's built-in recogniser (needs internet). A local Whisper (`base`) + FFmpeg service exists and passed a text-to-speech → speech-to-text round trip, but the screen does not call it. Text-to-speech works locally. |
| AI assistant "Mitra" | Gemini-first assistant (`gemini-3.5-flash-lite`, tested 2026-12-18): answers ISL, accessibility, SANKETIKA and general questions in English, Telugu and Hindi, with follow-up context. An 18-entry knowledge base adds context (8 sourced entries + 10 sign-description notes that are **unverified** and labelled in every answer); Mitra never describes an ISL sign from general knowledge. Each answer says whether it used the knowledge base or general knowledge. No live web search. |
| Academy | 7 modules (alphabet, numbers, vocabulary, phrases, grammar, practice, quizzes) built only from sourced ISL recordings (ISLAN, INCLUDE, ISL60, ISL-CSLTR, ISLVT); unavailable signs are listed, never invented. Six server-graded quizzes, every attempt and answer saved per user; separate My Progress page (lesson completion vs quiz accuracy). |
| Learning Analytics | Every figure is computed from the signed-in user's saved attempts, quizzes and lessons; empty accounts show dashes. |
| Scenarios | Phrase cards with text-to-speech. The "sign guide" window shows phrases only; **no demonstration videos are bundled**. |
| Community, Admin | **Do not exist.** |

## Measured results (and what they do not mean)

| Model | Result | Caveat |
|---|---|---|
| Letter / digit (ISLAN) | **74.2% ± 7.5** on a signer never seen in training (leave-one-signer-out over 6 signers; majority baseline 3.5%) | Photos, not webcam video; M/N and similar shapes are confused. Confidence ≥ 0.5 gives 73% coverage at 86.6% accuracy. |
| Colour / season words (INCLUDE pilot) | **85.4%** on 48 held-out clips (majority baseline 8.3%); 75% first-word in the live-pipeline replay | **Not signer-independent** (INCLUDE has no signer IDs); tiny test set; 17 words only. Known confusions: Blue↔Orange, Grey→Black, Pink→White. |
| Built-in rules | Scores are fixed constants, not probabilities | Fired a false word on about 57% of hand frames of 272 real colour/season clips, so streaming does not use them by default. |

Webcam performance is **unmeasured** (all browser tests so far used a synthetic camera). The old claims "98%+ accuracy", "sub-120 ms latency", "60 FPS", "100% on-device" and "18 MB offline model" were never measured and are not made here.

## Technology
- **Backend:** FastAPI, SQLAlchemy, Alembic, JWT (HS256), bcrypt (Python 3.12 in `backend/.venv312`). Database: Supabase PostgreSQL in normal mode; local SQLite for tests and offline mode.
- **Recognition:** MediaPipe Hands (browser tracker from a CDN; server-side extractor with `hand_landmarker.task`), PyTorch BiGRU + attention (words), scikit-learn RBF-SVM (letters/digits).
- **Speech / AI:** Whisper (`base`) with FFmpeg, pyttsx3 text-to-speech, ChromaDB + sentence-transformer retrieval, Gemini (optional).
- **Frontend:** React 18, Vite, Tailwind CSS, Recharts. Languages: English, Telugu, Hindi.

## Run it
```powershell
E:\sanketika\backend\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir E:\sanketika\backend
npm --prefix E:\sanketika\frontend run dev
```
Open `http://localhost:3000`. Offline demo database (Supabase untouched): `E:\sanketika\backend\.venv312\Scripts\python.exe E:\sanketika\backend\run_offline.py --reset`.
Tests: `cd E:\sanketika\backend` then `.\.venv312\Scripts\python.exe -m pytest -q`. Frontend build: `npm --prefix E:\sanketika\frontend run build`.

Configuration is read from `backend\.env` (never committed; `.env.example` is the template). Set `APP_ENV=production` on a deployed machine: the server then refuses to start with a weak or public secret key.

## Datasets and licences
Only two datasets were used: **ISLAN** (alphabet/digits, CC BY 4.0) and a 3-shard **pilot of INCLUDE** (colours and seasons, CC BY 4.0). Nothing else has been downloaded. Several other datasets are non-commercial or gated. See `DATASET_STATUS.md` before publishing any data or trained weights.

## Design tokens
| Token | Hex | Purpose |
|---|---|---|
| Sanketika Teal 500 / 600 | `#0D9488` / `#0F766E` | Primary accent, active states |
| Sky Blue 500 / 600 | `#0284C7` / `#0369A1` | Voice and audio elements |
| Slate 900 | `#0F172A` | Camera canvas, dark surfaces |
| Rose 600 | `#E11D48` | Live and emergency badges |
| High-contrast yellow / black | `#FACC15` / `#000000` | High-contrast mode |

## Known limits
Colour/season vocabulary only; continuous sentence translation not implemented; physical webcam and real-microphone testing pending; Gemini untested; the root `index.html`, the pitch deck and the preview PDFs describe the original prototype and were not edited, so they may still contain unmeasured numbers.
