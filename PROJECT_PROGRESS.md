# SANKETIKA — Project progress (maintained by Claude)

Last updated: 2026-12-16 (hackathon: 2026-12-18)

> **Current status (2026-12-16, after the full synchronization pass):** Phases 5-7 are integrated. Authoritative facts: `DATASET_STATUS.md` (datasets), `README.md` (capabilities), `DEMO_GUIDE.md` (demo), `WEBCAM_TEST_PROCEDURE.md` (owner's physical-webcam test, **not yet performed**). Details of the pass are in the last section of this file ("Full project synchronization"). The older dated sections below are a history log; where they disagree with the files above, the files above win.
> **Open and waiting for the owner:** (1) approval for one Gemini test with the configured key; (2) the physical webcam test; (3) the location of the "685 ISL-CSLTR NPZ files" (not found); (4) whether to require sign-in on `/ai-assistant/ask-ai` and `/generate-quiz`; (5) whether to delete `backend/.env.bak-20261216`.

## Baseline found by read-only inspection (2026-12-15)
| Area | State |
|---|---|
| Frontend | React 18 + Vite + Tailwind. Pages: landing, login, register, forgot/reset password. Protected: Live Hub, Scenarios, Academy, Assistant, analytics. `npm run build` OK (one chunk > 500 kB, a warning only). |
| Backend | FastAPI + SQLAlchemy (+ Alembic). Auth with JWT and password recovery, sign recognition, speech-to-text, AI assistant, videos, lessons, progress, quizzes, practice, conversations. **36 existing tests pass** (before my changes). |
| Recognition engine | **No trained model is active.** Active static engine: `heuristic_geometric` (rule-based hand geometry). The only saved model `models/isl_sklearn_rf.joblib` is a legacy 63-feature, 9-class model and is rejected by the 128-feature pipeline. No temporal model (`isl_pytorch_gru.pt` missing). `backend/data/isl_dataset/` holds only a README (no samples). MediaPipe HandLandmarker model is present. |
| AI assistant / RAG | Gemini + a local ChromaDB knowledge base and a fallback search exist, with 36 backend tests covering assistant, speech and auth. A Gemini key is configured (not displayed). Live Gemini calls were **not** run in this inspection. |
| Frontend ↔ backend wiring | Live Hub → `/api/predict-*`; Assistant → `/api/ai-assistant/*`; Academy quiz → `/api/ai-assistant/generate-quiz`. Lessons, progress, practice and conversation-history endpoints exist but the UI did not call them. |
| Database | `DATABASE_URL` is set in `backend/.env` (value not read). The default in `config.py` is a PostgreSQL URL containing a placeholder password. A local `sanketika_dev.db` also exists. |

## Completed in this session
1. Read-only inspection of the project, baseline tests and build.
2. **Academy quiz results are saved per signed-in user** (`POST /api/v1/quizzes/results`) and the last five scores are shown; the UI keeps its existing look (one small status line and a "Recent scores" row). Works anonymously too (the quiz still runs; it says the score was not saved).

## Files created or modified
- `frontend/src/services/api.js`: added `submitQuizResult`, `getMyQuizResults` (additive).
- `frontend/src/components/IslAcademy.jsx`: saves the score after "Submit & Check Score", shows save status and recent scores.
- `backend/tests/test_quiz_results.py`: new integration test (auth required, validation, round trip, per-user isolation, cleanup).
- `PROJECT_PROGRESS.md`: this file.
- Rebuilt `frontend/dist` (build output) and the ChromaDB SQLite file was touched by the normal test run.

## Tests
| Suite | Result |
|---|---|
| Backend baseline (`backend/tests`) | 36 passed, 0 failed |
| New `test_quiz_results.py` | 1 passed |
| Frontend production build | OK (3.8–7.7 s) |
| Full backend suite after the change | **37 passed, 0 failed** |
| Backend smoke test (`uvicorn` on 127.0.0.1:8000) | `/health` healthy with database connected; `/api/sign-recognition/status` reports engine `heuristic_geometric`; `/docs` 200. Server stopped afterwards. |

## Model metrics (measured, see the 2026-12-16 milestone below)
INCLUDE pilot word model (Colours + Seasons, 17 classes), official split, NOT signer-independent. Details and caveats below; nothing else has been measured. The README claims (98%+ accuracy, 18 MB offline model, sub-120 ms latency) are still **not backed by any measurement**.

## Known limitations / risks
- Recognition is rule-based over a small vocabulary until a model is trained on real data.
- `config.py` has a default database URL with an embedded password (placeholder) and the repo holds `.env` with real keys: do not commit or share it (Phase 7 security item). I have not opened or displayed any secret.
- Two stale API modules exist (`api/quiz.py`, `api/learning.py`) that are not registered.
- The `AiAssistant` and `LiveHub` code paths call the backend with `/api/...` while the structured REST routes use `/api/v1/...`; both exist.

## Blockers (need the owner)
1. ~~ISLAN download approval~~ **Approved 2026-12-15.** In progress: `cloud_datasets/local_islan/download_islan.py` (stdlib, https only, redirects limited to Mendeley/Amazon hosts, `.part` files, size + SHA-256 check before the final name, nothing extracted). Report: `E:\sanketika\data\islan\islan_download_report_{A,B}.json`.
2. Now unblocked (Run 2 passed): approval to extract and process the INCLUDE shards on Kaggle for word-level recognition. Only Seasons and Colours categories are downloaded, so word recognition would cover only those classes unless more shards are approved.

## Next automatic tasks (without waiting)
1. ~~Re-run the full backend suite~~ done (37 passed). Nothing is committed.
2. Wire lesson progress and practice attempts from the Academy and Live Hub to the existing endpoints.
3. When ISLAN finishes: read the zips' structure (members read in memory, not extracted to disk), build the importer (images/videos → the existing 128-feature `.npz` format with signer IDs), train with a signer-independent split and report real metrics.
4. Security and config review for Phase 7 (secrets handling, CORS, default credentials) and a demo checklist.


## Update 2026-12-15 (late)

### Important findings
- **The tests ran against the live Supabase PostgreSQL database** (host `aws-1-ap-northeast-1.pooler.supabase.com`), not a local one: the baseline run, my quiz test and the practice test all created users and rows there and deleted them again. The Supabase connection from this laptop is currently timing out, which also made the suite hang for ~8 minutes. I could not check the database for leftovers (`recovery_test_*`, `quiz_test_*`, `practice_test_*` users, quiz/practice rows) because it is unreachable. **Action for the owner: check the users table for those test addresses when the DB is reachable.**
- **The assistant test also called the real Gemini API** (the key is configured) in earlier runs, an external service I had not approved.
- **Fixed:** `backend/tests/conftest.py` now points every test at a throw-away local SQLite file and blanks `GEMINI_API_KEY`, and asserts the engine is SQLite. My two new tests now delete only the exact emails they created (not a pattern).
- **Security (not changed, needs owner decision):** the JWT signing key in use equals the public default in `config.py` (anyone with the source can forge tokens); `DEBUG` defaults to True; there is no git repository or `.gitignore`.
- **Demo-claim risks:** the Academy header text "Certified ISLRTC Curriculum" and "4 Core Lessons Completed" is hard-coded; sentence results use a fixed 0.92 confidence.

### Completed
- Quiz results saved per user (API + Academy UI + test).
- Practice attempts: the Live Hub saves each recognised snapshot sign (real confidence, signed-in users only); the Academy shows a "Live practice" summary; `tests/test_practice_attempts.py`.
- `backend/scripts/train_include_landmarks.py` (+ `tests/test_train_include_landmarks.py`, synthetic data, mechanics only): clean records and official splits only, majority/RandomForest/BiGRU compared on validation, test scored once, mandatory "not signer-independent" disclosure, checkpoint in the app's format.
- Gate B Run 2: PASS (see side track). 3A-4 extraction notebook, runner and wrapper built and tested offline (25/25, 33/33, real-hand check).

### Tests (isolated SQLite, no external calls)
| Suite | Result |
|---|---|
| Backend `tests` | **39 passed, 0 failed** (84 s) |
| Frontend production build | OK |

### Blockers
1. **3A-4 launch needs the Kaggle token on the clipboard.** The clipboard held a long pasted message instead; the safe check rejected it and nothing was sent.
2. Supabase unreachable from this laptop (network/DNS); the demo needs a working DB or the SQLite fallback.

### Next automatic tasks
- After 3A-4: verify the seven outputs, inspect data quality, train/evaluate, integrate if the metrics justify it.
- ISLAN finishing (resuming after an outage); then verify SHA-256.
- Phase 7 hardening proposal (secret-key guard, DEBUG default, .gitignore), speech/TTS end-to-end check, demo script.


## Milestone 2026-12-16: 3A-4 extraction PASS, first trained model integrated

### 3A-4 landmark extraction (Kaggle): PASS, verified here
All 7 files fetched; checksums OK; verdict 15/15 checks; the three shards re-verified on Kaggle (size + MD5 = Zenodo); 307 of 307 video clips processed, 0 failures; 0 secret hits; only numbers kept (no frame/video/image). MediaPipe model SHA-256 verified. Elapsed 690 s. Report folder: `cloud_datasets/stage3a_reports/kaggle_3a4/fetched_20261216T042608Z/`.

### Data inspection
- 307 clips = 85 Seasons + 222 Colours; 272 are `clean`, 35 quarantined (cross-split or conflicting labels) and excluded.
- 17 word classes (Black, Blue, Brown, Colour, Ex. Monsoon, Fall, Green, Grey, Orange, Pink, Red, Season, Spring, Summer, White, Winter, Yellow). Used: train 204 / val 20 / test 48 (official split). Class sizes are small: 7-15 train clips per class; test has 1 clip for Fall, Red, Summer, White.
- Hands detected in 100% of clips; on average 84.7% of sampled frames contain a hand.
- **Genuinely ready? Only for a pilot.** Good enough for a 17-word demo model; far too small for general ISL recognition. No signer IDs, so no signer-independent evaluation is possible.

### Model results (test split, 48 clips, official split, NOT signer-independent)
| Model | Test accuracy |
|---|---|
| Majority baseline | 8.3% |
| RandomForest on clip statistics | 87.5% |
| BiGRU + attention (the one installed) | 85.4% (macro-F1 0.76); by frames visible: 10 frames 56%, 20 frames 90%, 32 frames 88% |
Chance is about 6%. With 48 test clips one clip is 2 points, so differences of a few points are noise. The validation split has only 20 clips.
**Live-pipeline replay** (held-out clips fed frame by frame through `sequence_service`, the real default code path): first recognised word correct for 36/48 = 75%, most frequent word correct 39/48 = 81%, 6 clips produced no word. An earlier model trained on whole clips only scored 27% / 44% here, which is why training now uses live-style partial windows. Because that choice was made after looking at the test clips, treat these numbers as slightly optimistic. Files: `backend/models/isl_include_gru_metrics.json`, `isl_include_live_replay_app_default.json`.

### Integration
- `backend/models/isl_pytorch_gru.pt` (copy of `isl_include_gru.pt`) is now loaded by the app as the streaming sequence engine; `/api/sign-recognition/status` lists its 17 words in the new `sequence_vocabulary` field.
- **Trade-off (owner decision):** with the model loaded, streaming mode recognises the 17 colour/season words and no longer the built-in geometric signs (Hello, Namaste, Help, ...), because the rule-based classifier always answers with some built-in word (fixed 0.84-0.94 rule scores, not probabilities) and was measured to add false words (replay accuracy falls to 38%/63% with it on). The snapshot "verify" button and sample presets still use the geometric engine. Setting `SEQUENCE_GEOMETRIC_FALLBACK=true` re-enables the hybrid. To go back to the old behaviour entirely, move `models/isl_pytorch_gru.pt` away.
- Frontend: Telugu/Hindi display and speech entries added for 16 of the 17 words ("Ex. Monsoon" is shown in English).
- Not tested in a real browser with a real camera yet (no camera/browser run in this session).

### Tests
Backend: **41 passed, 0 failed** (isolated SQLite, no external calls). Includes the model-integration tests and the training-script mechanics test. Frontend production build OK. 3A-4 offline suites: 25/25 and 33/33.

### Other
- ISLAN download is resuming slowly after network outages (partial files kept); nothing verified yet.
- Still open from before: the Supabase database was unreachable from this laptop and may contain leftover test users from earlier test runs (check `recovery_test_*`, `quiz_test_*`, `practice_test_*`); JWT key equals the public default; DEBUG on by default; no git/.gitignore; hard-coded Academy claims.

### Next automatic tasks
1. ISLAN verify -> alphabet importer and training (Track A) when the download completes.
2. Speech-to-text / TTS end-to-end check, lesson progress wiring.
3. Phase 7: security hardening proposal, demo script, deployment notes.


## Milestone 2026-12-16 (b): ISLAN alphabet/digit recogniser (Track A) trained, integrated, tested

### Download + data
ISLAN (Mendeley rc349j45m5, CC BY 4.0) fully downloaded and SHA-256 verified (Alphabets.zip, Numbers.zip, Multi-Signers.zip, 4 label CSVs). Nothing was unpacked to disk; images are read from the zip in memory.
- `Multi-Signers.zip` is the only archive with signer IDs (6 signers). `Alphabets.zip` and `Numbers.zip` are byte-identical copies of images already inside it (CRC32+size: 299/300 and 50/50), so they are NOT used again (would double-count).
- 351 images; 350 labelled via the official CSV (120 of them via a strict rule for files renamed `X(1).jpg`, accepted only when the zip has no file with the CSV's exact name; every CSV image row ends up used exactly once; one unmatched image dropped). 346 have a detectable hand. 36 classes: A-Z and 1-10, 5-12 images per class. 24 videos (J, Z motion signs) skipped.
- Finding: photos have arbitrary orientation (some signers' pictures are rotated 90 degrees). Fixed with an in-plane orientation normalisation (`app/utils/orientation.py`: mean wrist-to-middle-knuckle direction rotated to point up, using the real photo aspect ratio).

### Model (signer-independent evaluation: leave-one-signer-out over 6 signers)
| Variant | Mean held-out-signer accuracy |
|---|---|
| Majority baseline | 3.5% |
| Without orientation normalisation (RBF-SVM) | 54.6% (one signer 2%, another 34%) |
| With orientation normalisation + mirror augmentation, RandomForest | 71.8% |
| **same, RBF-SVM (shipped)** | **74.2% +/- 7.5** (per held-out signer 61%-83%) |
| same, MLP | 69.7% |
Confidence is usable: accepting only answers with probability >= 0.5 keeps 73% of images at 86.6% accuracy; >= 0.8 keeps 31% at 95%. Threshold 0.5 is used (`ALPHABET_CONFIDENCE_THRESHOLD`).
Caveats: only 6 signers / ~10 images per class; studio-style photos, so webcam accuracy is likely lower and is **not yet measured**; the winner among 3 candidates is slightly optimistic; the live left/right hand-slot convention is assumed to match the photos; J and Z are motion signs, only snapshots are covered. Files: `backend/models/isl_alphabet_model.joblib`, `isl_alphabet_model_metrics.json`.

### Integration (additive; word engines unchanged)
- Backend: `app/services/alphabet_service.py`, `POST /api/predict-alphabet` (landmarks) and `POST /api/predict-alphabet-frame` (camera frame; uses the true image aspect), status fields `alphabet_model_loaded` / `alphabet_vocabulary`, config `ALPHABET_MODEL_PATH`, `ALPHABET_CONFIDENCE_THRESHOLD`. Recognised answers are logged as practice attempts for signed-in users, like the other endpoints.
- Frontend: a "Letter / Digit" button beside "Capture Snapshot" in Live (additive; uses the frame endpoint). Also fixed my own earlier bug that would have recorded every recognised sign twice as a practice attempt (the backend already records it); the frontend `recordPracticeAttempt` call was removed.
- Tests: backend **48 passed** (7 new alphabet tests: orientation invariance, endpoint contract, rotated-input invariance through the API, and a check that the inference path reproduces the training pipeline). Frontend build OK. Real ISLAN photos (portrait, landscape, sideways, upright) sent through the HTTP frame endpoint returned the right letter, but those images are in the training set, so this verifies the plumbing only, not accuracy.

### Speech check (2026-12-16)
`/api/speech/status`: real Whisper `base` model loaded, FFmpeg available (not mock). Round trip through the real endpoints on a throwaway DB: `/api/speech/synthesize` (pyttsx3 -> MP3, 3.2 s) -> `/api/speech-to-text` returned exactly "Doctor, please help me. I need water." (confidence 0.79, `is_mock` false, transcript stored in conversation history). Limits: a synthetic voice, not a human microphone; English only; browser SpeechRecognition/speechSynthesis paths in the frontend were not exercised (no browser/mic in this session).

### Still open (needs the owner or later work)
1. Decide whether the INCLUDE word model stays the default streaming engine (current) or the hybrid fallback is enabled (`SEQUENCE_GEOMETRIC_FALLBACK=true`).
2. Check the Supabase users table for leftover test rows (`recovery_test_*`, `quiz_test_*`, `practice_test_*`); Supabase was unreachable from this laptop earlier, a demo-day risk (an SQLite fallback or a working DB is needed).
3. Approve changing the JWT `SECRET_KEY` (currently equals the public default) and `DEBUG` default; both touch configuration/`.env`.
4. Not done yet: lesson progress wiring (progress API is lesson_id-based, frontend flashcards are static), live Gemini/RAG check (needs approval to call Gemini with the key), real browser + camera end-to-end run, demo script/checklist, deployment notes, `.gitignore`/git init, 750 kB frontend chunk.

### Decision 2026-12-16: hybrid streaming is the default
Owner chose hybrid: `SEQUENCE_GEOMETRIC_FALLBACK` now defaults to **true** (`app/core/config.py`). The INCLUDE model answers first; the rule-based engine answers when the model is unsure, so Hello/Namaste/Help etc. keep working in streaming mode. Measured cost on held-out INCLUDE colour/season clips (live replay): first emitted word correct 37.5% (model-only 75%), most frequent word 62.5% (model-only 81%), because the geometric rules always return some built-in word. Set `SEQUENCE_GEOMETRIC_FALLBACK=false` for model-only streaming. Backend tests: 48 passed.


## FINAL HACKATHON VERIFICATION (2026-12-16)

### A. Streaming strategy (decision from measured evidence; supersedes the earlier "hybrid default")
- Geometric engine: its scores are constants hard-coded per rule (0.81-0.94 in `sign_service.py`), not probabilities; no validation data exists for them.
- Measured on 272 real colour/season clips (7,371 hand frames, none of them built-in signs): the geometric engine fired a built-in word on **57% of frames** (Price 19%, Thank You 17%, No 8%, Hello 8%, Yes 2%, Doctor 1%). Confidence cannot separate these: false Hello reached 0.93, Doctor 0.92, Water 0.91, Help 0.90. A >=0.90 gate would also silently drop Thank You, Price, No, Yes and Book entirely.
- Live-pipeline replay of the 48 held-out clips (first emitted word / most frequent word): model-only **75% / 81%**; hybrid 37.5% / 62.5%; hybrid gated by geometric score >=0.85: 48% / 69%; >=0.90 or >=0.93: 75% / 81% (identical to model-only, but those cut-offs sit exactly on the rule constants and were picked after seeing the test clips, so they are not adopted).
- **Default is now model-only** (`SEQUENCE_GEOMETRIC_FALLBACK=False`): when the model is unsure the API/UI says "Sign not recognized. Hold the sign steady and try again." No geometric guess.
- Built-in signs are preserved: (1) snapshot/preset/predict-sign path unchanged; (2) streaming per request with `engine: "builtin"` (original rule-based path) or `"model"`; (3) opt-in hybrid via `SEQUENCE_GEOMETRIC_FALLBACK=true`; (4) browser switch with no UI change: `localStorage.setItem('sanketika_stream_engine','builtin'|'model')`. Built-in recall on REAL hands is unmeasured (no real recordings exist); only synthetic gestures were tested.
- Tests added (all pass): default is model-only and never calls the geometric engine; hybrid confident fallback emits; hybrid uncertain fallback emits nothing; `engine=model` overrides hybrid; real model answers only from its vocabulary; `engine=builtin` streams Namaste then Help through the real geometric engine with the model loaded; snapshot path still recognises Namaste.

### B. Verification evidence
| Item | Result | Kind of evidence |
|---|---|---|
| Backend tests | **63 passed** (isolated SQLite) | automated |
| Frontend build | OK (main chunk 757 kB, unchanged warning) | automated |
| Letter/Digit in a real browser (Browser pane, logged in through the real login form, Live Hub, local SQLite backend) | B -> "Sign: B (93%)" and the message appears in the conversation; M photo -> N (76%), a **miss** (M/N are similar signs; M not in top-3). Same frame sent straight to the endpoint gave the same answer | real browser, **synthetic camera** (a hand photo as the camera stream), images are in the model's training set; NOT a physical webcam |
| Physical webcam | **NOT VERIFIED**: camera permission is blocked in the automated browser; a person must test with Chrome | - |
| Resolution check (in-sample, 173 images) | 95.4% original, 93.1% live-like 640 px JPEG, 94.2% upscaled: small drop, no pipeline change needed | script |
| Streaming in the browser | tracker found both hands; model-only default showed "Sign not recognized" for an out-of-vocabulary photo; `builtin` and `model` switches changed `sequence_mode` / message as designed (default and model = pytorch_gru, builtin = temporal_smoothed_static) | real browser, synthetic camera |
| Built-in words (UI sample gestures) | Hello 89%, Namaste 94%, Doctor 92%, Hospital 91%, Water 91%, Help 93%, Yes 89%, Thank You 88%: all correct | real browser, synthetic landmark presets (not real hands) |
| Duplicate practice logging fix | one Letter/Digit click = 1 attempt; sample presets are no longer logged as practice (count unchanged 11 -> 11 after a preset click) | real browser |
| Speech | real Whisper `base` + FFmpeg; TTS -> STT round trip exact (synthetic voice, English) | automated script; no human microphone/browser speech test |
| Supabase | **reachable** (read-only `SELECT`s only, nothing written/deleted): 3 users, 1 quiz result, 2 practice attempts, 123 conversation rows, 1 lesson; **0 leftover test users**. One earlier attempt failed with "server closed the connection" (transient); the laptop network is intermittent | live read-only check |
| Gemini | **NOT TESTED** (needs the owner's approval to call it with the configured key) | - |
| Offline mode | `backend/run_offline.py` (local SQLite, Supabase untouched) ran the whole browser test above | real browser |
| Offline without internet | NOT run with internet off. By code inspection: browser hand tracking loads from the jsdelivr CDN, so streaming needs internet (warm-up caches it); Letter/Digit, snapshot, presets, Whisper/TTS, Academy do not | code inspection |

### C. Security
- Found: effective JWT `SECRET_KEY` **equals the public default in the source code** (forgeable tokens); `DEBUG` on; `APP_ENV=development`.
- Changed (code only, `.env` untouched): `DEBUG` code default is now false; startup guard `enforce_security` logs a warning for a public/short key or DEBUG, and **refuses to start when `APP_ENV` is production** with a public/short key. 6 tests added; findings never print secret values.
- NOT changed, needs owner approval: rotating `SECRET_KEY` in `.env` (will log out existing sessions) and setting `DEBUG=false`/`APP_ENV` for the demo machine. Other open risks: no git/.gitignore, `.env` holds live secrets, CORS allows only localhost origins (fine for local demo, must be set for a public deployment), hard-coded "Certified ISLRTC" wording on several screens (unverified claim), README accuracy claims unmeasured, `app/models/learning_progress.py` is a stale broken duplicate (unused).

### D. Lesson progress
Academy flashcards are static and have no lesson IDs; seeding lessons would write to the production database, so it was not done. Instead: new read-only `GET /api/v1/progress/summary` (quizzes, best/last score, signs practised, lesson rows) with a test; the Academy header badge now shows the real numbers ("N quizzes saved · M signs practised", or "Sign in to track your progress") instead of the invented "4 Core Lessons Completed". Verified in the browser ("0 quizzes saved · 10 signs practised" before the preset fix).

### E. Deliverables
`DEMO_GUIDE.md` (demo flow, what not to claim, backup plans), `backend/run_offline.py`, `.claude/launch.json`.


## JWT secret rotation + DEBUG off (2026-12-16, owner-approved)
**Result: done and verified.** Nothing about the secret value is recorded anywhere in this file, logs or transcripts.
- **Backup:** `backend/.env.bak-20261216` (byte-identical to the original by SHA-256, access restricted to the owner's Windows account only). It contains the OLD secret and all other keys: keep it private, delete it once you are happy.
- **Change:** `.env` edited at byte level; exactly two lines changed: `SECRET_KEY` (new 86-character cryptographically random value, `secrets.token_urlsafe(64)`) and `DEBUG=False`. All other lines byte-identical, same line count, CRLF line endings preserved. `DATABASE_URL`, Supabase, Gemini and every other variable untouched.
- **Effective settings now:** secret differs from the public default, length 86, `DEBUG=False`, `APP_ENV=development`; the startup security guard reports no findings.
- **Verification** (real backend process, isolated local SQLite database via `run_offline.py`, so no Supabase data was read, written or deleted):
  | Check | Result |
  |---|---|
  | Backend starts, `/health` | healthy |
  | Before rotation: register / login / protected route / no token | 201 / 200 / 200 / 401 |
  | After rotation: token issued under the OLD secret on a protected route | **401 (rejected)** |
  | Existing user logs in with the new secret, token differs from the old one | 200 |
  | New token on protected route | 200 |
  | No token / garbage token / tampered signature | 401 / 401 / 401 |
  | Fresh registration, login, protected route with its token | 201 / 200 / 200 |
  | Backend test suite with the rotated `.env` | 63 passed |
- **Leak scan** (7,658 files incl. project, tool logs and session transcripts): the new secret appears only in `backend/.env`.
- **Git:** no repository exists yet (nothing was ever tracked). Added `E:\sanketika\.gitignore`; verified in a throwaway repo that `.env`, `backend/.env`, `.env.bak*` and local `*.db` are ignored while `.env.example` and source files stay tracked. When you run `git init`, `.env` will not be included.
- **Consequence for the owner:** every login token issued before this change is now invalid, so anyone signed in (including your own browser sessions) must log in again. Real Supabase accounts were not tested with real passwords (not available); the same code path was verified on the local database.
- **Cleanup:** test servers stopped, local test database and scratch credential/token files deleted.
- **Still open:** Gemini live test (needs approval), physical-webcam test, "Certified ISLRTC" wording, set `APP_ENV=production` on the deployed machine (the startup guard then also refuses weak secrets), and CORS origins for any public deployment.


## Full project synchronization (2026-12-16, owner's final instruction)

Rules kept: JWT secret not rotated again; `.env` not touched or printed; `.env.bak-20261216` kept; no download, no training, no Supabase writes, no Gemini call; the 10 hash-protected Kaggle scripts are unchanged (10/10 hashes match).

### 1. Datasets (full detail in `DATASET_STATUS.md`)
- Only **ISLAN** (downloaded, 7/7 SHA-256 re-verified, processed, trained, evaluated) and a **3-shard INCLUDE pilot** (downloaded on Kaggle, verified, 307/307 clips extracted, 272 clean clips trained) were ever used. iSign, OpenHands (both), ISL-CSLTR: listed only. CISLR, FDMSE-ISL, "Mendeley multimodal" and "ISH-NEWS": not in the registry; identities of the last two are my inference and need the owner's confirmation.
- **The "685 ISL-CSLTR NPZ files" do not exist on this machine** (searched `E:\sanketika`, `E:\`, `D:\`; only 2 real `.npz` outputs exist: INCLUDE 307 clips, ISLAN 350 images). Not quoted anywhere.
- Checksums re-verified: all manifests match except `kernel-metadata.json` (edited after hashing; a build file) and 4 Kaggle-only shard entries.
- Duplicates: ISLAN `Alphabets.zip`/`Numbers.zip` duplicate `Multi-Signers.zip` (read once; the zip also holds 351 macOS `._*` metadata files that are ignored); INCLUDE metadata has 5,250 rows but 4,257 unique paths, 424 cross-split, 47 label conflicts (35 clips quarantined).

### 2. Recognition paths (all verified through the real HTTP API on the offline backend)
| Path | Evidence |
|---|---|
| A. Letters/digits (ISLAN) | real photo of B -> B 93% through `/predict-alphabet-frame`; garbage image rejected; 74.2% leave-one-signer-out (earlier) |
| B. Colour/season (INCLUDE) | `engine=model` -> `pytorch_gru`; 85.4% test (48 clips, not signer-independent); 75% first-word live replay |
| C. Built-in geometric | open palm -> Hello (snapshot and `engine=builtin` streaming, `temporal_smoothed_static`) |
| D. Sequence / sentence | words one at a time; 27 hand-written gloss rules (max 2 glosses); **no sentence model; continuous translation is NOT implemented** |
| E. Snapshot | `/predict-sign`, `/predict-alphabet-frame` verified |
| F. Live streaming | default = model-only (`pytorch_gru`); `builtin` and `model` engines independent; out-of-vocabulary hands never become a built-in word by default |
- Known confusions (live replay, 48 clips): Blue->Orange x2, Orange->Blue, Grey->Black x2, Pink->White, 6 clips with no word.
- **Model-missing fallback tested:** with the word model removed, streaming falls back to the rules and labels itself `temporal_smoothed_static`.
- Model-only stays the default (no new evidence to change it).

### 3. Real bugs and misleading content found and fixed
1. **Privacy bug (important):** `GET /api/ai-assistant/history` returned the newest AI chats of *all users* to signed-out callers or callers with an invalid token. Now returns an empty list unless the token is valid. Regression test added. Supabase holds 123 chat rows (119 without a user): the data was exposed to unauthenticated callers on any reachable server; no evidence of misuse was looked for.
2. **Invented numbers** on the Learning Analytics page (streak 7, 291 signs, 92.4% confidence, 14/20 lessons, 89% "Certified by ISLRTC", weekly and per-domain "accuracy" charts): replaced with values computed from the signed-in user's data (progress summary + up to 100 recent attempts); same layout; empty states for new accounts. Verified in the browser with real data (mean confidence 88% = mean of the 5 saved attempts; best quiz 75%).
3. **Invented confidence defaults** in Live Hub (`?? 0.90`, `0.95`, `0.96`, `1.0`) removed; a missing score now shows "Typed / no model score".
4. **Fake transcription:** when a browser had no speech recogniser, Live Hub inserted a canned sentence as if a person had spoken. Removed; an honest message is shown; speech-recogniser errors are now shown too.
5. **Unverified claims** removed: "Certified ISLRTC curriculum", "Verified ISL demonstration", "Source: ISLRTC Video Archive", "RAG Verified", "Certified by ISLRTC". No demonstration video files exist; the modal says so.
6. Render-blocking CDN scripts in `index.html` are now `defer`red; a failed hand-tracker load now shows a message instead of failing silently.
7. `backend/pytest.ini` added: a plain `pytest` also collected `backend/scripts/test_gemini_rag.py` (a manual script that uses the real Gemini key and database). In that run the `tests/` conftest had already blanked the key and switched to SQLite (confirmed: the script's query row is in the SQLite test DB; Supabase unchanged at 123 rows, newest 2026-12-15), so **no Gemini call and no Supabase write happened**, but only because of load order. Now impossible by default.

### 4. API / security verification
- New `tests/test_api_contract.py` (6 tests): every endpoint called by `frontend/src/services/api.js` exists in the backend OpenAPI with the right method; protected routes reject missing, garbage, tampered, `alg=none` and expired tokens; passwords stored as bcrypt; CORS allows localhost and refuses unknown origins; exactly one attempt per recognised request and none when signed out; AI-history privacy.
- Effective configuration (booleans only): `DEBUG=False`, private 86-character `SECRET_KEY` (not the public default), startup security findings: none, `APP_ENV=development` (set `production` on the deployed machine), CORS = localhost origins only, database = PostgreSQL (Supabase), Gemini key present.
- No hardcoded secrets in source: scan found only the deliberately public default in `config.py` (flagged by the startup guard) and an unused Supabase client file with a placeholder fallback. `.env.example` holds placeholders. `.gitignore` covers `.env*`, the backup, `*.db`, datasets.
- **Not changed (needs owner decision):** `/api/ai-assistant/ask-ai` and `/generate-quiz` accept signed-out callers; with a Gemini key on a public server this can spend quota. `start_backend.bat` uses `--host 0.0.0.0 --reload`.
- Supabase read-only: reachable; 3 users, 123 chat rows; unchanged after all of today's work.
- No Community or Admin modules exist. The Academy flashcards are a fixed list and are **not** wired to database lessons (the lesson endpoints exist but the frontend never calls them): documented, not faked.
- Speech: Record Voice uses Chrome's built-in recogniser (online); the local Whisper service (verified with synthetic audio) is not called by any screen. Real microphone: UNVERIFIED.
- Gemini: **pending approval**; never called. Local RAG: Chroma collection active with 10 entries, retrieval returns relevant entries; their ISLRTC/ministry attributions are not independently verified.

### 5. Final automated verification
| Check | Result |
|---|---|
| Backend suite | **69 passed**, 0 failed, 0 skipped (baseline 63; +5 contract tests, +1 AI-history privacy test). Run on isolated SQLite. |
| Frontend production build | OK (main chunk ~760 kB, same size warning as before) |
| Backend start-up | healthy; takes ~40 s to load models (wait before opening the frontend; opening it earlier produced a 500 from the dev proxy) |
| Live smoke over HTTP (offline DB, Supabase untouched) | **25/25 checks passed**: connectivity incl. Vite proxy, register/login/wrong password/tampered token, status, alphabet photo, built-in snapshot, `engine` model/builtin/default, summary empty state, one letter = one attempt, 36 streamed frames = one attempt, quiz save, speech status, text-to-speech |
| Browser pass (Browser pane, synthetic camera not used) | landing, register, Live Hub, Scenarios, Academy, Assistant, Learning Analytics load; the dashboard shows real numbers; no application errors after the fixes (React Router future-flag warnings only) |
- Gemini was not called in any of these (the smoke test skips `ask-ai`).
- Cleaned up: preview servers stopped, offline database and temp files deleted.

### 6. Still not verified
Physical webcam (procedure ready); real microphone; Gemini; a real disconnected-network run; real Supabase account login (no passwords); built-in sign recall on real hands; signer-independent word accuracy; the pitch deck, preview PDFs and root `index.html` prototype were not inspected for old claims (README's 98% / 60 FPS / 18 MB claims were removed from README only).

## Real-webcam failure fix (2026-12-16, urgent)

**Report:** physical webcam in Chrome showed "Sequence service error (An internal server error occurred.)", "1 Hand Active" and a word "BROWN" that was not a real recognition.

### Exact root cause (from the backend log, not guessed)
1. **Sequence service error.** `POST /api/predict-sequence` raised `psycopg2.OperationalError: could not translate host name "aws-1-ap-northeast-1.pooler.supabase.com"` (DNS failure) / "server closed the connection unexpectedly". Every recognition route depended on `get_optional_current_user` (a Supabase user lookup) and `get_db`, i.e. **every camera frame made a database round trip**. With the DB unreachable, 15 requests failed after 2.5-41 s and the generic handler turned them into "An internal server error occurred". Even when healthy each frame cost ~0.5-1.7 s.
2. **"BROWN".** Two causes: (a) the INCLUDE GRU has no "not a colour sign" class, so any hand gets one of 17 words above the 0.70 threshold: measured **64% of held-still ISLAN letter/digit hands produced a colour/season word, 40% of those "Brown"**; (b) on a service error the UI kept the previous `currentSign` on screen.
3. **Hand-slot bug found while auditing.** MediaPipe-JS's `Left/Right` label is the opposite of the server/training slot (32/32 upright single-hand photos). The app corrected it only while the *Mirror* button was on, but the frame fed to MediaPipe is always the raw camera buffer, so toggling Mirror silently swapped the slots (colour model: 0/48 correct with slots swapped). Now always swapped.

### Fixes
* `backend/app/api/deps.py`: new `get_optional_user_id` (JWT signature/expiry only, **no DB**). `backend/app/api/sign_recognition.py`: all five recognition endpoints no longer take `get_db`; practice attempts are saved by a best-effort background task (`_save_attempt`, own session, errors only logged). `backend/app/database/session.py`: `connect_timeout=5` for Postgres.
* `PredictSignRequest.aspect` (optional): the live Letter/Digit path now sends the real video width/height (was always 4:3).
* **Mode separation** (frontend `LiveHub.jsx`, selector left of Start Recognition; same look): *Colour / Season* -> `engine:"model"`; *Built-in words* -> `engine:"builtin"`; *Letter / Digit* -> `/api/predict-alphabet` with browser landmarks and a 3-in-a-row vote. Switching mode clears the buffer. Letter mode cannot emit a colour or built-in word; each mode answers only from its own vocabulary.
* UI no longer keeps a stale word on `error`/`unreachable`.
* **Rejection gates** (`config.py`, `sequence_service.py`): colour model only answers when the last 15 frames have both hands in >=50% of frames and mean motion >=0.012 (`SEQUENCE_MODEL_MIN_*`); built-in words only after the hand was held still for 8 frames with motion <=0.01 (`SEQUENCE_BUILTIN_*`).
* No model, dataset, `.env`, JWT secret, Supabase row or Gemini call was touched.

### Measurements (recorded landmark data through the live pipeline; NOT a live camera)
| Check | Result |
|---|---|
| Colour model, 48 held-out clips, both hands, before gates | 36 correct / 6 wrong / 6 none |
| right hand only / left only / dominant only / slots swapped | 22 / 6 / 13 / 0 correct (needs both hands, correct slots) |
| Held-still ISLAN hands, before gates | 64% produced a colour word (Brown 138, Orange 37, Colour 24 ...), median emitted confidence 0.83 |
| Gate grid (TRUE correct / false words on held hands): none 36 / 63%; window15 23 / 63%; +both>=0.5 20 / 21%; +motion>=0.012 **20 / 13%**; +motion>=0.02 18 / 3% | chosen: window15 + both>=0.5 + motion>=0.012 (trade-off, thresholds unvalidated on a real webcam) |
| Built-in engine on 272 real colour clips | 87% of clips emitted a (false) built-in word; with hold-still gate 1% (0.01) / 12% (0.015) / 28% (0.02); held open palm still gives Hello up to landmark jitter ~0.004 |
| HTTP through the Vite proxy after restart (48 clips, frame by frame) | 0 HTTP errors, median latency **20 ms** (was 500-1700 ms); correct 20 / wrong 3 / none 25 |
| HTTP, Letter/Digit with true aspect, 58 ISLAN hands | 58/58 correct, **but these images were in the training set** (leave-one-signer-out accuracy is 74%) |
| HTTP, 24 held-up hands in Colour mode | 5 produced a word (those with two hands visible); not zero |
| No hands / malformed hand | 200, `no_hand`, no sign |

### Tests
Backend **77 passed** (69 + 8 new in `tests/test_webcam_pipeline.py`: recognition with the DB unreachable, attempt saved in the background, aspect validation, Letter/Digit never returns colour/built-in words, held hand rejected, gate logic, built-in hold gate, hand drop-out). `tests/test_sequence_model_integration.py` built-in streaming test now feeds 10 frames (hold gate). Frontend `npm run build` OK.

### One-hand / two-hand audit
Browser sends `left_hand`/`right_hand` as separate 21-point arrays; server builds the 128-D vector (126 landmarks + 2 presence flags), identical to training. A missing hand is zero-filled with its presence flag off (not fabricated). Training data: 246 of 307 clips predominantly two-handed, 43 right-only, 4 left-only. **The colour model therefore effectively needs both hands**; one-handed accuracy was 22/48 and the new gate rejects one-handed input in Colour mode. Fixing that needs one-hand colour data or retraining, which was not done (not proven necessary for the demo; say the word to plan it).

### Still NOT verified
Real webcam (user must run `WEBCAM_TEST_PROCEDURE.md`), real microphone, Gemini (approval pending), thresholds on real hand jitter, built-in word recall on real hands, sentence translation (no model: 27 fixed rules).

## Registration / login / password-recovery audit (2026-12-16, urgent)

**Report:** an account registered ~30 minutes earlier answered "Invalid email or password."; Forgot Password said "SMTP Configuration Required".

### Findings (read-only against the real Supabase database; no user row was created, changed or deleted)
* The running backend uses Supabase project `lgmkemnlunvpcfiboaxl` (pooler `aws-1-ap-northeast-1`, database `postgres`, PostgreSQL 17.12, schema at alembic `0002_password_reset`). Frontend (Vite proxy `/api` -> 127.0.0.1:8000) and backend use the same API; one backend process listens on 8000.
* `public.users` has **3 rows** (ids 1-3, created 2026-12-10/11, all bcrypt, none created in the last 5 days). **The newly registered account does not exist in this database.**
* Sequence `users_id_seq` was at **14** with ids 4-14 inserted-then-deleted earlier (table stats: 14 inserts, 11 deletes); a rolled-back or failed insert still consumes a sequence value, so *no insert of any kind* happened for the new sign-up. The next id offered to my rollback probe was 15.
* Neither backend log (old process 11:52-14:03, new process from 14:04) contains a single `/api/auth/register` request, and the Vite log shows no proxy failures. Four `login` 401s at 14:12-14:13 are consistent with an account that does not exist. **So the sign-up request never reached this backend/database;** the app only shows "Account created" after a 201, which is only sent after `db.commit()` (and the test suite now proves a second connection sees the row).
* Not determinable from the machine: where that sign-up went (another browser profile/URL/device, or the page was not at http://localhost:3000). I need the exact URL, time and the message shown.
* Production schema accepts the registration insert: a probe inside a transaction (insert -> flush -> read back -> **rollback**) succeeded and left 3 users.

### Real defects found and fixed
1. **Silent weak password hash** (`core/security.py`): passwords longer than 72 bytes made bcrypt throw, and the code quietly stored `sha256(password + SECRET_KEY[:16])` instead. Those accounts were not bcrypt, had no per-user salt, and **would stop logging in the moment the JWT secret was rotated** (it was rotated today). Now: bcrypt for <=72 bytes (all existing accounts unchanged), `bcrypt_sha256` for longer, **no fallback** (hashing failure raises), legacy `sha256$` hashes still verifiable but never created; passwords capped at 128 characters (register, profile, reset).
2. **Registration races/outages** (`auth_service.py`, `main.py`): a duplicate caught by the unique index at commit used to become a 500; now a clean "already exists" 422; commit failures roll back; a database outage now returns **503 "The database is temporarily unreachable, so nothing was saved"** instead of the generic 500. `/health` also reports the database dialect.
3. **Frontend messages** (`api.js`, `ForgotPasswordPage.jsx`): validation errors show the real reason ("Name: String should have at least 2 characters") instead of "Input validation error occurred."; a registration timeout says the outcome is unknown and to try logging in first; the Forgot page only shows "SMTP Configuration Required" for an SMTP error (a database 503 shows "Service Temporarily Unavailable"). Layout and styling untouched.
4. Earlier today (webcam fix): recognition no longer needs the database; the connect timeout is 5 s.

### Password recovery
**Blocked: `backend/.env` has no SMTP_* values** (booleans checked, nothing printed). The reset logic (hashed single-use token, 30-minute expiry, reuse refused, password update, old sessions invalidated) passes the existing lifecycle test against a local SMTP test server, but **no real email has been delivered, so recovery is NOT verified.** Setup steps and the exact variables are in `SMTP_SETUP.md`. I did not touch `.env` or the `.env.bak-20261216` backup.

### Tests
Backend **91 passed** (77 + 14 new in `tests/test_auth_registration.py`: commit-before-201 visible from a second session, duplicate (case-insensitive) rejection, login/wrong password/unknown email indistinguishable, protected route valid/missing/garbage/expired/forged tokens, 73-byte/200-char/Hindi passwords bcrypt-hashed and still logging in after a JWT-secret change, no weak fallback, **login in a freshly started process after a restart**, database outage -> 503 honest message, racing duplicate -> clean error, health). Existing `test_auth_recovery.py` (full reset lifecycle with a local SMTP trap) still passes. Frontend build OK. All on isolated SQLite; the real-database checks above were read-only (plus the rolled-back probe).
HTTP smoke on the live servers: health healthy/postgresql, login unknown -> 401, `/me` without/with garbage token -> 401, bad register -> 422, forgot-password -> 503 SMTP message.

### Not done / needs the owner
* A real registration -> restart -> login round trip on the real database needs one throw-away account written to Supabase; not done without your OK.
* Logging in with your existing accounts needs their passwords; not attempted.
* SMTP credentials; a real reset email.

### Owner-approved live round trip (2026-12-16)
One throw-away account (`authcheck.<timestamp>@sanketika.ai`, id **16**, name "Auth Check") was registered through http://localhost:3000 against the real Supabase database: register 201 (~2.4 s) -> duplicate register refused (422 "already exists") -> login 200 -> wrong password 401 -> protected `/me` 200 -> row confirmed in Supabase (1 row, bcrypt hash, token_version 1, created 2026-12-16 09:02 UTC) -> **backend restarted** -> login 200 and `/me` 200 again. Users now: 4 (ids 1-3 untouched, 16 = test account; id 15 was consumed by the rolled-back probe). The test account was **not deleted**; the generated password was kept only in a scratch file that has been removed, so the account cannot be used again by anyone, but it can be deleted on your word.

## Existing-account login audit (2026-12-16)
**Question:** do older accounts fail because of the recent hashing/secret changes? **Answer: no.** Read-only audit of `public.users` (no hash, password or full e-mail printed): ids 1, 2, 3 (created 2026-12-10/11) all hold standard **bcrypt `$2b$`, cost 12**, valid structure, 0 of 5 hashes (incl. the two accounts created today) use the old `sha256$` format, so **no hash depends on SECRET_KEY** and the JWT rotation could not have broken them (bcrypt never sees the secret; the secret only signs session tokens, so old browser sessions simply had to log in again). E-mails are all lower-case/trimmed; the table has no status/verified/disabled column. The verifier path for `$2b$` hashes is identical to the one that logs in accounts 16 and 17 today.
* Logs: at 14:12-14:13 and 14:40 there were 401s ("Invalid email or password") for logins; the server could not say why because it did not record the reason. **Real accounts 16 (my approved test) and 17 (registered by the owner at 14:41) log in successfully**, including after restarts. For ids 1-3 the remaining explanations are a wrong/forgotten password or an e-mail that is not the registered one; I cannot test them without the password, and I did not guess or retry any password.
* Changes: login now (a) logs `reason=unknown_email` or `reason=password_mismatch user_id=N hash_scheme=...` server-side (never the e-mail or password; the client still gets the same generic message), and (b) after a **verified** correct password, upgrades a legacy `sha256$` or outdated hash to bcrypt with the same password (a wrong password never writes anything; a legacy hash made with a different secret is refused, not bypassed). No existing row was modified (the three real hashes need no upgrade).
* New owner-run tool `backend/scripts/reset_user_password.py` (hidden prompt, shows masked account, requires typing YES, updates one row's hash + token_version) for accounts whose password is forgotten while SMTP is unavailable. Claude did not run it.
* Tests: backend **96 passed** (19 in `test_auth_registration.py`, including old-style bcrypt hash login with a rotated secret and no rewrite, legacy sha256 upgrade only after a correct password, wrong-secret legacy refused, log reasons without e-mail, reset tool changes one account only after YES). Frontend build OK. Servers restarted and left running.

## 2026-12-16 — Dataset training round: full INCLUDE (prepared) and ISL Hand Gesture (tested, not adopted)

**Full INCLUDE (263 words) — built, offline-tested, NOT yet launched (needs the owner's Kaggle token).**
- New files only, in `cloud_datasets/stage3a5/`; the 10 hash-protected scripts were re-checked: all OK.
- 4 private CPU-only Kaggle notebooks cover the 41 remaining Zenodo shards (52.78 GB, CC BY 4.0). The 3 pilot shards from 3A-4 are not redone.
- Each notebook downloads a shard from Zenodo with Range requests, checks size and MD5, runs the SAME per-clip code as 3A-4 (embedded verbatim: 32 frames, same MediaPipe model and SHA-256, same Left/Right slots), saves only numbers (`lm_<shard>.npz`) and deletes the shard. It stops before Kaggle's 12 h limit.
- Fetching uses an anchored pattern (only `lm_*.npz` plus small reports).
- Offline test `stage3a5/offline_tests/run_payload_test.py`, against a local fake server: 13/13 PASS. It covers MD5-mismatch refusal, retry after HTTP 500, temp cleanup, allowlisted outputs, and landmark numbers identical to the 3A-4 extractor.
- Launch: `stage3a5/run_stage3a5_include_full_on_kaggle.ps1 -ConfirmExtraction -FromClipboardNow -Username sreenijateeparthi`.
- Estimated 3–4 h if Zenodo is as fast as in 3A-3 run 2; much slower if as slow as run 1. Not measured yet.
- INCLUDE has no signer IDs, so any word score is NOT signer-independent.

**ISL Hand Gesture Dataset (Mendeley 10.17632/n34wm8sb3x.1, NIT Rourkela, CC BY 4.0).**
- Downloaded 611,559,893 B; the SHA-256 matches the published value. 26 letters, 546–561 images each (14,347 total). Unpacked to `data/isl_hand_gesture/extracted/`.
- What the data is: one signer, one red curtain, 300×400 tight crops, one-handed letter shapes. The images look like consecutive video frames, so they are near-duplicates.
- Detection: at the app's settings, MediaPipe found a hand in only about 4% of images. A fallback (50% replicate padding, detection confidence 0.3, coordinates mapped back; checked visually on overlays) raised this to 4,105 / 14,347 (3,620 via the fallback).
- Coverage by letter is very uneven: L, M, Q, V and W have 0; D, E, F, K, O, P, R, U and X have fewer than 15.
- Script: `backend/scripts/extract_isl_hand_gesture_landmarks.py`; output `data/isl_hand_gesture/isl_hand_gesture_landmarks.npz` plus a report.
- Fair test: `backend/scripts/train_letters_with_isl_hand_gesture.py`, leave-one-ISLAN-signer-out, RBF-SVM, with the new data used for training only. Report: `backend/models/isl_alphabet_ihg_experiment.json`.

| Arm | All | One-handed | Two-handed |
|---|---|---|---|
| A: ISLAN only (current model) | 73.1% | 73.8% | 72.7% |
| B: + ISL Hand Gesture, 40 per letter | 72.9% | 73.3% | 74.7% |
| B: + ISL Hand Gesture, 120 per letter | 73.0% | 72.7% | 77.3% |
| C: ISL Hand Gesture only → ISLAN letters | 15.9% | 21.3% | 6.4% |

- **Verdict:** no real gain. The save rule (at least +1 point overall, no loss on two-handed letters) was not met, so `models/isl_alphabet_model.joblib` is UNCHANGED (file dated 10:21).
- Arm C shows that a model trained on one signer barely transfers to new people.
- Arm A gives 73.1% here vs the recorded 74.2% only because of random-seed differences; all arms share the same folds.

## 2026-12-16 evening — Full INCLUDE extracted and 263-word model trained; sentence datasets downloaded

**Kaggle Stage 3A-5:**
- Pushed at 19:37; all 4 parts finished by 20:59.
- All 4 verdicts PASS: 41/41 shards, 992 + 967 + 1,055 + 963 = 3,977 clips. Zenodo was fast.
- The first fetch crashed on a non-cp1252 byte in the Kaggle CLI reply. Fixed in `stage3a5_kaggle_run.py` with its own UTF-8 call wrapper; the shared helper and the protected scripts are unchanged (hashes OK). A `-FetchOnly` rerun fetched everything.
- The owner pasted a token into chat once. It was NOT used; the owner was advised to revoke it and copy a new one to the clipboard.

**Merge (`stage3a5/merge_include_full.py`):**
- 4,284 clips from 44 shards, IDs unique; 4,282 OK and 2 with no hands.
- Records use the same quarantine rule as the pilot. 464 videos were quarantined: cross-split (424) or conflicting labels (47).
- 27 "Extra" clips are not in the official label list.
- Usable: 3,793 clean clips covering 262 words — train 2,865 / val 259 / test 669.
- Output: `data/include_full/`.

**263-word model:**
- `models/isl_include263_gru.pt` plus `_metrics.json`. This is NOT yet deployed; the app still uses the 17-word model.
- The model was chosen on validation.

| | Test accuracy (669 clips) | Macro-F1 |
|---|---|---|
| Majority baseline | 0.4% | — |
| RandomForest | 72.7% | 0.694 |
| **BiGRU (chosen)** | **74.1%** | 0.691 |

- With only part of the sign visible: 10 frames → 32%, 20 frames → 73%, all 32 → 76%.
- Of the 239 words with test clips: 131 are perfect and 22 score 0.
- **Not signer-independent:** INCLUDE has no signer IDs.
- **Not a webcam result.**

**Sentence datasets (all CC BY 4.0):**
- **ISLVT** (Mendeley 98mzk82wbb):
  - 153/153 files SHA-256-verified.
  - 152 videos → `data/islvt/islvt_landmarks.npz` (96 frames each, all OK, 98% of frames with hands).
  - Labels in `islvt_labels.json`: 78 sentences with English, Marathi and ISL gloss. One signer.
- **ISL-CSLTR** (Mendeley kcmpdxky7p):
  - 8.9 GB zip; the SHA-256 matches.
  - 687 sentence videos unpacked to `data/isl_csltr/extracted/`.
  - Landmark extraction is running.
- New scripts:
  - `backend/scripts/download_ranged.py`
  - `backend/scripts/download_mendeley_files.py`
  - `backend/scripts/extract_sentence_video_landmarks.py` (Stage 3A-4 per-clip code, unchanged; 96 frames).
- **ISL-CSLTR landmarks done:**
  - All 687 videos OK (96 frames each) → `data/isl_csltr/isl_csltr_landmarks.npz`.
  - Median 73% of frames with hands; 623 videos have at least 50% of frames with hands. Median length 3.8 s.
  - Labels in `isl_csltr_labels.json`: 101 sentence folders, most with 6–8 videos (2 folders have 1 video, 1 has 3).
  - 401 files are named with camera numbers (MVI_xxxx) or a single word rather than the sentence. They are flagged, and their label comes from the folder.
  - All five datasets now have landmarks on disk.

## 2026-12-16 late — Fixed-sentence model (ISL-CSLTR + ISLVT): trained, results WEAK, not deployed

- **Script:** `backend/scripts/train_sentence_model.py`.
- **Method:** closed-set recognition; the model can only output a trained sentence.
- **Features:** the same 254-D per-frame features as the word model, 64 frames, with mirror and timing augmentation.
- **Data:** ISL-CSLTR, 98 sentences with at least 4 videos (682 videos). Dropped for having fewer than 4 videos: "i dont agree", "no need to worry dont worry", "what have you planned for your career". ISLVT: 78 sentences (152 videos). The two datasets share no sentences.
- **Labels checked:** 338 ISL-CSLTR files are named after a single word (e.g. `room.MP4`) but have full-sentence durations (median 4.1 s vs 3.0 s), so the folder label is correct.
- **Evaluation:** stratified 4-fold over ISL-CSLTR videos. NOT signer-independent: the 7 signers are not identified per video.

| Arm | Top-1 | Top-5 |
|---|---|---|
| Chance | 0.6% (1/176) / 1.0% (1/98) | — |
| RandomForest | 12.6% | 34.2% |
| **BiGRU, ISL-CSLTR only** | **25.1%** | **48.4%** |
| BiGRU + ISLVT in training | 22.3% | 45.2% |

- **Confidence (BiGRU):**
  - at ≥ 0.5, it answers 30% of the time and is right 48% of those times;
  - at ≥ 0.7, it answers 15% of the time and is right 59% of those times.
- **ISLVT cross-view** (train on one camera angle, test on the other; same signer, same performance): 3.1%. ISLVT cannot be recognised from a different camera angle, and adding it hurts ISL-CSLTR. ISLVT was therefore left out of the final model.
- **Final model:** `models/isl_sentence_gru.pt`, ISL-CSLTR only, 98 sentences. Its matching estimate is the 25.1% / 48.4% row. **Not wired into the app.**
- **Verdict:** far below the 74% of the word model. About 7 videos per sentence is too little. It is not good enough to present as working sentence recognition. At most it could be shown as an experimental "top-5 suggestions" feature, clearly labelled.

## 2026-12-16 ~23:30 — 263-word INCLUDE model wired into the app (word mode)

- **Model switched:** `backend/models/isl_pytorch_gru.pt`, the file `.env` points to, is now a copy of `isl_include263_gru.pt` (262 words). The 17-word colour/season model is kept as `isl_pytorch_gru.17words_backup.pt`. To roll back, copy the backup over `isl_pytorch_gru.pt`. `.env` was not edited; its threshold of 0.7 is kept.
- **Gate changed:** `SEQUENCE_MODEL_MIN_BOTH_RATIO` 0.5 → 0.0 in `config.py` (two-hands gate off). 280 of 669 test clips are one-handed signs.
- **Measured through the real live pipeline:** `scripts/eval_word_model_live.py`; results in `backend/models/eval/*.json`. 669 test clips streamed frame by frame, plus 350 still ISLAN hands with jitter.

| Setting | Correct first word | Wrong | None | One-handed correct | Still-hand false words |
|---|---|---|---|---|---|
| Old 17-word model, 0.7, gate 0.5 | 3.0% | 21.8% | 75% | 0% | 3.2% |
| 263 model, 0.7, gate 0.5 | 26.8% | 3.3% | 70% | 2.9% | 2.0% |
| **263 model, 0.7, gate 0.0 (deployed)** | **31.4%** | **3.7%** | 65% | 9.3% | **2.0%** |
| 263 model, 0.5, gate 0.0 | 36.8% | 6.9% | 56% | 12.5% | 4.1% |

- **Gap to offline:** the live first-word figure (31%) is far below the offline whole-clip 74%. The live pipeline often stays silent (65% "no word"), and one-handed signs remain weak. Possible next improvement: decide at the end of a sign (pause) instead of on rolling windows. Not done.
- **Frontend:** the mode button is now "Words (262)". Words without a Telugu/Hindi entry show in English; only the 17 colour/season words have translations.
- **Checks:** backend tests 96 passed; frontend build OK. The app with the real `.env` loads 262 words, threshold 0.7, gate 0.0.
- **NOT webcam-validated.** INCLUDE evaluation is not signer-independent.

## 2026-12-17 ~04:10 — Diagnosis: where word recognition fails (scripts/eval_own_videos.py)

Same INCLUDE test clips, same deployed model, three ways (results in `backend/models/eval/own_videos_include_check_*.json`):

| Way | 10 chosen words (35 clips) | All 262 words (669 clips) |
|---|---|---|
| A whole clip (= training/test) | 100% | 74.1% (top-3 89.4%) |
| A mirrored | 17% | 14.2% |
| B live pipeline, 32 frames (~13 frames/s) | 31.4% (63% no word) | 31.4% (65% no word) |
| **C live pipeline at browser rate (~6.5 frames/s)** | **0% (100% no word)** | **0% (100% no word)** |

- **Live pipeline is the main fault.** The browser sends one frame every 150 ms or more (LiveHub.jsx), about 6.7 frames/s. Training saw about 12.9 frames/s (32 frames over a median 2.48 s sign). At the browser rate a median sign gives about 16 frames. The live rules need 15 frames before the first guess, then 3 agreeing guesses of at least 0.7, so a word is almost never emitted. The transition-motion reset is not the cause (it fires on 5% of frames at 13/s and 8% at 6.5/s).
- **The model is not the main fault:** whole-clip 74% / top-3 89% on held-out clips. The Random Forest gets 72.7%, so the ceiling is the data and features: about 11 training clips per word, hands only, INCLUDE signers only.
- **Mirroring matters:** a flipped video drops to about 14%. Recordings must not be mirrored.
- **Still open:** the new-signer gap. Test with `python -I scripts/eval_own_videos.py --videos <folder>` on the user's own recordings of the 10 words: Mother, School, Doctor, Medicine, Telephone, Cat, How are you, sick, Kitchen, Chair.

## 2026-12-17 ~05:00 — Live word mode fixed: one decision per whole sign ("segment" mode)

- **Change:** `app/services/sequence_service.py` collects the whole sign while the hands are up. After 4 frames without a hand (about 0.6 s, "hands lowered") it resamples the sign to 30 frames and decides ONCE, the same way the model was trained and tested. Below 0.5 confidence it answers "Not sure. Closest: A x%, B y%, C z%" and adds no word. Signs shorter than 5 hand frames, or with no movement, give no word. A sign longer than 45 frames is decided and a new one starts.
- **Settings** in `config.py` (no `.env` change): `SEQUENCE_MODEL_DECISION="segment"` (`"rolling"` = old behaviour, for rollback), `SEQUENCE_SEGMENT_END_NO_HAND_FRAMES=4`, `SEQUENCE_SEGMENT_CONFIDENCE=0.5`, `SEQUENCE_SEGMENT_MIN_FRAMES=5`, `SEQUENCE_SEGMENT_MAX_FRAMES=45`. Added `PyTorchSequenceClassifier.predict_top_k`. Backups of the previous versions are in the session scratchpad.
- **Frontend (`LiveHub.jsx`, words mode only):** sends 4 no-hand frames (was 2); keeps the last word or "Not sure" message on screen while the hands are down; the mode tooltip says "Sign ONE word, then lower your hands out of view".
- **Measured** at the browser rate (~6.5 frames/s, `scripts/eval_segment_live.py`, `backend/models/eval/segment_live_*.json`). Threshold chosen on val:

| Live mode, browser rate | Correct | Wrong | No word / not sure | Still hands → false word |
|---|---|---|---|---|
| Old rolling vote (before) | 0% | 0% | 100% | — |
| **Whole sign, end 4, threshold 0.5 (TEST)** | **55.2%** | 15.8% | 29.0% | 3.8% |
| Whole sign, end 4, threshold 0.5 (VAL) | 56.0% | 10.8% | 33.2% | |

- **Gap to whole-clip 74%:** the remaining loss is from hand-detection dropouts splitting signs and from leading frames that are not used. The model ceiling itself is data/features.
- **Tests:** 101 passed (5 new segment tests; old rolling tests pinned to `"rolling"`). Frontend build OK.
- **NOT webcam-validated. Not signer-independent.** The new-signer test (`scripts/eval_own_videos.py --videos <folder>`) is still waiting for the user's recordings.

## 2026-12-17 — Word practice guide

- `frontend/public/sign-practice.html` (served at `/sign-practice.html`) shows animated hand skeletons of how the INCLUDE signers made 17 reliable words, 2 train examples each: Pant, sick, Camera, Paper, Marriage, Energy, cool, warm, Medicine, Telephone, How are you, Cat, Clock, Job, School, tall, Radio. It is mirrored by default and has a half-speed option.
- Built by `backend/scripts/export_sign_guide.py` from `sign_guide_template.html`. It stores hand landmarks only (x, y), no video frames or faces. The words are the ones right on every val and test clip, ranked by lowest confidence.
- INCLUDE licence is reported as CC BY-NC-SA 4.0 (non-commercial; not confirmed on the Zenodo page). Fine for a non-commercial demo; check before any commercial use.

## 2026-12-17 ~05:45 — Word model v2 (shape + motion), Teach mode, live captures

**Why "Telephone → Religion":** the v1 features keep only each hand's shape (wrist-relative, size-normalised). The model could not see where a hand is, how it moves, or the two hands' relation. Telephone and Religion differ mainly in position (median wrist height 0.75 vs 0.44).

**New model `models/isl_word_v2.pt`, deployed as `isl_pytorch_gru.pt`:**
- Features: v1 shape (254) plus motion (8) = wrist position relative to the sign's centre, divided by hand size, and wrist velocity, per hand (`app/ml/motion_features.py`, shared by training and live).
- Trained for whole-sign decisions with webcam-like augmentation: half frame rate, boundary cuts, hand dropouts, rotation and scale (`scripts/train_word_model_v2.py`). Fair comparison arm: `isl_word_v1aug.pt` (same training, shape only).

| | Old (isl_include263_gru) | v1 shape, new training | **v2 shape + motion** |
|---|---|---|---|
| Whole-sign test top-1 / top-3 | 74.1 / 89.4 | 87.3 / 94.9 | **87.9 / 96.1** |
| Whole-sign test at half frame rate | — | 83.4 | **84.6** |
| VAL top-1 | 74.5 | 85.7 | 85.3 |
| LIVE browser rate, VAL @0.4 (ok/wrong) | — | 72.2 / 7.3 | 71.0 / 6.2 |
| LIVE browser rate, VAL @0.5 | 56.0 / 10.8 (end 4) | 68.3 / 3.9 | 68.0 / 5.4 |
| Still hands → false word @0.5 | 3.8% | 2.3% | **1.2%** |

- v2 was chosen on VAL live results (tie on accuracy, fewer false words, better at stricter thresholds). Threshold set to 0.4 on VAL.
- **TEST live at browser rate @0.4: 75.2% correct, 7.9% wrong, 16.9% not sure** (was 55.2 / 15.8 / 29.0 this morning, 0% before the segment fix). 89 of 243 test words are right on every val+test clip (54 before).
- Not signer-independent. Not webcam-validated.

**Teach mode (personal model):**
- In words mode, the panel lets you pick a word, press "Start teaching", and sign it about 5 times. Each sign is saved to `backend/data/teach/<word>/` (hand landmarks only).
- "Train" fine-tunes the base model in the background (240 steps: 12 personal + 20 INCLUDE replay clips per step). The newest sample of each word is held out; before/after results and INCLUDE val before/after are shown.
- The model is saved to `models/isl_word_personal.pt` and loaded at start-up only if its base SHA-256 matches. "Use original model" resets it.
- API: GET `/api/sign-recognition/teach`, POST `.../teach/train`, POST `.../teach/reset-model`, DELETE `.../teach/samples/{word}`.
- This is a single-device feature with no per-user separation. Do not expose it publicly without auth.

**Live captures:** every decided word-mode sign is saved to `backend/data/live_captures/` (landmarks, aspect, top-3, outcome) for diagnosis. Disable with `SEQUENCE_LIVE_CAPTURE_DIR=""`.

**Other changes:**
- The response has `candidates` (top-3) and `teach_saved`; the request takes `aspect` and `teach_label`.
- The practice page has been rebuilt with 21 reliable words for v2.
- Tests: 106 passed (new `tests/test_teach_mode.py`; conftest isolates capture/teach dirs). Frontend build OK.
- End-to-end over HTTP: a Teach sample was saved, listed and deleted (test data removed).
- The Teach panel UI was not visually checked (the live page needs sign-in).

## 2026-12-17 ~06:20 — Sentences: word-by-word grammar, whole-sentence model v2, Sentences mode

**Owner's request:** the app must recognise words AND sentences. (No dataset covers "any" ISL sentence; what is covered is listed below.)

**1. Sentences from words (Words mode), offline, `app/services/gloss_grammar.py`:**
- Word roles come from the INCLUDE category of each of the 262 words (`app/ml/word_categories.json`).
- ISL Topic-Comment glosses become English by adding only grammar words: is/am/are/was/will be, a/an/the, at/in, and.
  - Examples: MOTHER SICK → "Mother is sick."; SON SCHOOL TOMORROW → "Son will be at the school tomorrow."; GOOD MORNING I TEACHER → "Good morning. I am a teacher."; THANK YOU DOCTOR → "Thank you, doctor."
  - Uncovered combinations show the plain gloss ("ISL Gloss: Mother · Telephone."); nothing is guessed.
- English only (no Telugu/Hindi translations exist for the new words).
- A sentence now ends after 16 hand-free frames (~2.4 s, `SEQUENCE_SENTENCE_PAUSE_FRAMES`; was 8 ≈ 1.2 s, too short between words).
- Tests: `tests/test_gloss_grammar.py` (25), including a check that no content word is ever added.

**2. Gemini switched off for sentence polishing:**
- The live path called `decode(..., allow_gemini_polish=True)`, and a key is configured, so unmatched 2+ word sentences could have been sent to Gemini without the owner's approval.
- New `SENTENCE_GEMINI_POLISH_ENABLED=False` (config) blocks it. It stays off until the owner approves.

**3. Sentence model v2 (`scripts/train_sentence_model_v2.py`, `models/isl_sentence_v2.pt`):**
- 98 ISL-CSLTR sentences, 682 videos; motion features; real aspect per video (`data/isl_csltr/isl_csltr_aspect.json`: 492 at 16:9, 195 at 3:4).
- Trained at webcam-like frame rates. Stratified 4-fold over videos, NOT signer-independent.

| | top-1 | top-3 | top-5 |
|---|---|---|---|
| v1 (old, full rate) | 25.1% | — | 48.4% |
| v2 from scratch, browser rate | **37.5%** | 57.2% | 65.1% |
| v2 starting from the word model, browser rate | 37.4% | 56.6% | 65.0% |

- Browser-rate confidence: @0.5 24.0% right / 17.4% wrong; **@0.6 20.4% / 10.3% (chosen)**; @0.7 15.0% / 6.0%.
- The final model is the scratch arm trained on all 682 videos.
- Verdict: better than v1 but still weak (about 7 videos per sentence). The app therefore shows the top-3 guesses for the signer to tap.

**4. Sentences mode in the live app:**
- New mode button "Sentences" (engine `sentence`): sign the whole sentence, lower the hands; the decision comes after 6 hand-free frames.
  - Inside ISL-CSLTR sentences a gap of ≥6 browser frames occurs in 0.4% of videos (≥4: 4.1%).
- Above 0.6 the sentence goes to the conversation and is spoken. Below, "Not sure" plus 3 tap buttons; after a decision, the other guesses stay tappable to correct it.
- `SentencePanel` lists the 98 sentences (searchable) and shows the measured accuracy.
- `GET /api/sign-recognition/sentences`.
- Practice page `frontend/public/sentence-practice.html`: hand animations, 2 per sentence, hand landmarks only.
- Files: `app/services/sentence_model_service.py`, `sequence_service._finish_sentence`, config `SENTENCE_*`, schema engine `"sentence"`, `components/SentencePanel.jsx`, `LiveHub.jsx`, `api.js getSentenceList`, `scripts/export_sentence_guide.py`.

**Verification:**
- Backend 137 passed (new `tests/test_sentence_mode.py`, 6). Frontend build OK.
- Over HTTP through the frontend proxy, 4 ISL-CSLTR videos sent at browser rate were each decided once with top-3. They were training videos, so this checks the wiring only, not accuracy. The test captures were removed.
- **Not webcam-validated. Not signer-independent.**

## 2026-12-17 ~06:45 — Practice-page fix; new dataset found; Kaggle stage 3A-6 ready

**Fix:** the practice pages (sentences and words) could show a blank box.
- The animation clock could start a few ms ahead of the browser's frame time, so the first frame index was -1. The script threw, and the drawing loop stopped for good.
- Fixed in `scripts/sign_guide_template.html`: the clock never goes negative, a missing frame is skipped, and the box is capped at 70% of the window height (the portrait 3:4 videos were 1013 px tall).
- Both pages were rebuilt and checked in the browser: the hands animate and there are no errors.

**Dataset search (licences checked):**

| Dataset | What it is | Licence / access | Decision |
|---|---|---|---|
| **prasadshet/indian-sign-language-video-dataset** (Kaggle) | 60 ISL word signs × 60 videos (4 contributors) + 30 still-sign videos; 3,691 files, 3.48 GB | **MIT** | **Use.** About 60 videos per word vs ~15 in INCLUDE. Needs a Kaggle account to download. |
| FDMSE-ISL (RKMVERI) | 2,002 words, 40,033 videos, 20 deaf signers | research use **on request** only | Best possible data; the owner would have to request access. |
| CISLR (HF Exploration-Lab) | 4,765 words, ~1.5 videos/word | gated (accept conditions + account) | Too few videos per word to help recognition. |
| ISLTranslate / iSign | 30k+ news sentences, open-vocabulary translation | CC BY-NC | Needs GPU seq2seq; published scores are very low. Not useful for reliable predictions. |
| manojkumarcs28 "ISL Video and Text" (Kaggle) | = ISLVT | — | Already on disk. |

**Stage 3A-6 (new, `cloud_datasets/stage3a6/`):**
- `stage3a6_payload.py`, `stage3a6_kaggle_run.py`, `run_stage3a6_isl60_on_kaggle.ps1`.
- The dataset is attached inside 2 private CPU Kaggle notebooks (`dataset_sources`), so no video comes to this PC. The same Stage 3A-4 per-clip code is embedded verbatim (32 frames, MediaPipe, SHA-checked model).
- Only `lm_p*_*.npz` and small reports are fetched, with an anchored pattern.
- The protected scripts are only imported or dot-sourced, not modified.
- Build check OK. The notebook code was run offline on 3 local videos: 3/3 OK, only numbers in the output, verdict PARTIAL (test mode flagged, as designed).
- **Waiting for the owner:** copy the Kaggle token to the clipboard and run the launcher. Claude never handles the token.

## 2026-12-17 07:25 — Paused at the owner's request (local only)

- Stage 3A-6 Kaggle notebooks were pushed at 06:42 (token accepted via the clipboard helper, clipboard cleared; Claude never saw it). Both were RUNNING at 07:23.
  - The local poller was stopped (Ctrl-C). The notebooks keep running on Kaggle.
- Backend (8000) and frontend (3001) stopped; nothing of Claude's is running.
- **To resume:**
  1. Copy the Kaggle token, then run `cloud_datasets\stage3a6\run_stage3a6_isl60_on_kaggle.ps1 -ConfirmExtraction -FromClipboardNow -FetchOnly -Username sreenijateeparthi`. This polls and fetches without pushing again.
  2. `python -I backend/scripts/merge_isl60.py`.
  3. `python -I backend/scripts/train_word_model_v2.py --arm v2 --extra E:/sanketika/data/isl60/isl60_landmarks.npz --out models/isl_word_v3.pt`.
  4. Compare with v2 (INCLUDE test 87.9%) before deploying. Both scripts were tested with fake data.

## 2026-12-17 ~09:20 — Word model v3 deployed: INCLUDE + ISL60 (314 classes = 313 words + "Still")

**Data:** Stage 3A-6 on Kaggle, ALL_PARTS_PASS.
- 3,691/3,691 videos OK; only numbers fetched (53 MB); checksums verified.
- `scripts/merge_isl60.py` → `data/isl60/` (report in `isl60_report.json`).
- The dataset nests `Video_Dataset/Video_Dataset/<word>/`. Each word has 20 real recordings, each also as left/right TILTED copies.
  - The split is by recording (70/15/15). Tilted copies are kept in train only. "Sample Videos" (copies) are excluded.
  - Result: 61 classes, 1,210 recordings; train 2,538 / val 182 / test 182 (originals only).
- 9 words are shared with INCLUDE (Hello, Thank you, Good Morning, Good afternoon, Key, Man, Temple, Wife, clean); 52 are new (incl. "Still" = hands still, no sign).
- NOT signer-independent (4 contributors, no IDs).

**Model `models/isl_word_v3.pt`** (same training as v2, `--extra`). Deployed as `isl_pytorch_gru.pt` (sha 2bacbece…); the previous model is `isl_word_v2.pt` (sha ee8a57e4…).

| | v2 | **v3** |
|---|---|---|
| Whole-sign test top-1 (all) | 87.9% (669) | **90.6%** (851) |
| INCLUDE test only | 87.9% | **88.2%** |
| ISL60 test only | — | 99.5% (181/182) |
| Test top-3 / half frame rate | 96.1 / 84.6 | **96.6 / 88.5** |
| LIVE browser rate, INCLUDE val @0.4 (ok/wrong) | 71.0 / 6.2 | **74.5 / 6.2** |
| LIVE browser rate, INCLUDE test @0.4 | 75.2 / 7.9 | **77.1 / 5.5** |
| LIVE browser rate, ISL60 test @0.4 | — | 98.4 / 0.5 |
| Still hands → false word @0.4 | — | 2.0% |

- The threshold stays at 0.4: same val wrong-rate as v2, more right answers.
- ISL60 numbers are optimistic (same 4 people in train and test, same sessions).

**App:**
- "Still" is never emitted (answer "No sign - hands were held still") and is hidden from the Teach list.
- The Words button shows the server's word count (313).
- Grammar knows the new words. Categories are assigned by meaning and marked as such in `word_categories.json` (`extra_categories`):
  - verbs in SOV: I TEA DRINK → "I drink tea."; TEA DRINK → "Drink tea."; HE SCHOOL COME TOMORROW → "He will come to the school tomorrow.";
  - ailments: MOTHER FEVER → "Mother has a fever.";
  - "What is your name?"; Karnataka → "in Karnataka".
- Practice page now has 36 words, including 15 new ones; real durations come from the Kaggle index.
- `scripts/eval_segment_live.py --extra` reports ISL60 clips separately.

**Verification:**
- 151 backend tests passed (+ grammar 39); frontend build OK.
- Over HTTP through the frontend: the app reports 313 words; held-out ISL60 test clips Hello / What is your Name / Fever streamed in one session were recognised (0.92 / 0.95 / 0.96). The sentence completed. Test captures were removed.
- Not webcam-validated.

## 2026-12-17 ~17:00 — Authenticated dashboard redesign: royal-purple identity + left sidebar

**Goal:** make the signed-in app match the landing page; the horizontal top navigation is replaced by a left sidebar. This is a UI-only change: no backend, API, database, auth or JWT changes.

**Inspected first**
- Routes (`src/App.jsx`): `/hub`, `/scenarios`, `/assistant`, `/academy`, `/analytics`, `/profile`, all behind `ProtectedRoute`; public: `/`, `/login`, `/register`, `/forgot-password`, `/reset-password`.
- No admin role, Admin Panel, Community, Accessibility-settings page, or separate Alphabet/Numbers/Topic-lesson pages exist, so none were added to the sidebar. Letters/digits are a mode inside the Live Hub.
- Landing/auth palette (`src/index.css`): `#17002e #240046 #3C096C #9D4EDD #C77DFF #E0AAFF #D8B4E2`. These exact values are reused.

**Changes (frontend only)**
- New `src/components/layout/`:
  - `navItems.js`: sidebar groups and active-state rules.
  - `Sidebar.jsx`: purple gradient, groups, Lucide icons, active pill + indicator bar, hover states, scrollable, user card, Logout.
  - `AppLayout.jsx`: minimal header with breadcrumb/title, EN/తెలుగు/हिन्दी, high-contrast toggle and avatar/name; collapsible sidebar (saved in localStorage; tablet starts collapsed); mobile drawer with menu button, backdrop, Escape and close-on-navigate; skip link.
- New route `/dashboard` (`src/pages/DashboardPage.jsx`, protected):
  - welcome with the user's name and a platform description;
  - an "at a glance" glass card;
  - progress stats, recent quiz scores and recently practised signs, all from `GET /api/v1/progress/summary` and `/api/v1/quizzes/results/me`. Nothing is hard-coded; there is an explicit message when data is unavailable;
  - module cards and quick links to the Live Hub, ISL Academy and Mitra AI.
- Sidebar groups:
  - **Core Workspace:** Dashboard, Live Communication Hub, Scenario Assist, Mitra AI Assistant.
  - **Learning Studio:** ISL Academy, Vocabulary Flashcards (`/academy#flashcards`), Quizzes (`/academy#quiz`), Progress (`/dashboard#progress`), Word Sign Practice and Sentence Practice (existing static pages, open in a new tab), Learning Analytics.
  - **Account:** Profile, Logout.
- `tailwind.config.js`: `teal`, `sky` and `cyan` are remapped to a royal-purple scale (plus a `royal` alias), so every module's accents turn purple without touching module logic. They were never used on the public pages (checked: 0 uses). Emerald/green/amber/rose stay as status colours.
- `IslAcademy.jsx`: section ids `flashcards`/`quiz`; the header and category badge changed from emerald to purple.
- `LiveHub.jsx`: Start Recognition and Send Sentence buttons changed from emerald to purple.
- `App.jsx`: uses `AppLayout`, adds `/dashboard`, purple Profile card. `Navbar.jsx` is no longer used (file kept).
- `LoginPage.jsx`: one line, the default post-login target `/hub` → `/dashboard`. A `from` route still wins; the design is unchanged.
- `index.css`: scoped `.sidebar-scroll` scrollbar only.
- `vite.config.js`: the proxy target can be overridden with `SANKETIKA_API_TARGET` (default unchanged, `127.0.0.1:8000`).

**Verification**
- `npm run build` OK.
- An isolated copy (backend on port 8010 with a throw-away SQLite database, frontend on 3005, throw-away test user) was run in the browser pane. Supabase was not used.
  - Login goes to `/dashboard`.
  - All 7 protected routes render inside the new layout; the sidebar active item and breadcrumb are correct, including `#quiz`.
  - Collapse/expand works.
  - Tablet (768) starts collapsed.
  - Mobile (375): drawer opens and closes on navigation; no horizontal overflow on the dashboard or Hub.
  - Telugu switch and high-contrast mode work.
  - Logout returns to `/` and clears the token.
  - When logged out, `/dashboard`, `/hub`, `/scenarios`, `/assistant`, `/academy`, `/analytics` and `/profile` all redirect to `/login`.
  - No console errors.
  - The test servers and database were removed afterwards.
- `LandingPage.jsx`, `RegisterPage.jsx`, `ForgotPasswordPage.jsx` and `ResetPasswordPage.jsx` are byte-identical to before.
- Not verified: the user's real account and real data, which were not used for testing.
- Note: edits made with Python on Windows saved several source files with CRLF line endings. This is harmless and was not mass-converted, because the original endings of other files are unknown.

## 2026-12-17 — Gmail SMTP password recovery (status)
- `backend/.env` was set by the user (values never printed). `FRONTEND_URL` is now `http://192.168.0.4:3001`, so links open on the phone too. The frontend dev server listens on all interfaces, and the user added a Windows firewall rule for TCP 3001 (local subnet).
- Gmail SMTP login OK (STARTTLS, code 235).
- One reset email was sent to the user-approved address at 16:31 IST; the user confirmed it arrived in the Gmail inbox.
- Tokens are stored hashed with 30-minute lifetimes; a newer request cancels older links (observed: 3 requests → only the newest valid).
- **Not yet verified:** password actually changed through the link and login with the new password. The first links pointed to `localhost` and could not open on the phone.

## 2026-12-17 ~17:30 — Hearing Voice Input: user-controlled Start / Stop recording

**Before:** a single "Record Voice" button used the browser's built-in SpeechRecognition, which sends audio to Google and stops on its own. It did not use the project's Whisper endpoint. The text box started with a hard-coded fake transcript ("Hello, how can I help you today?"), and `speechToText()` returned a fake transcript ("Could not connect to speech service.") when the network failed.

**Now** (frontend only; the backend endpoint `POST /api/speech-to-text` (Whisper base + FFmpeg) is reused unchanged):
- **Two buttons.** Start Recording opens the mic (`getUserMedia`) and records with `MediaRecorder` (`audio/webm;codecs=opus`, falling back to ogg/mp4). Stop Recording stops the recorder and the mic tracks immediately.
- **No automatic stop.** Recording ends only when the user presses Stop; there is no time limit or silence cut-off.
- **Complete recording.** Chunks are collected every second, and on Stop all of them are joined into one Blob. Only then is that Blob uploaded once, with the matching file extension and the current UI language as the Whisper hint.
- **UI states:**

  | State | Start | Stop | Shown |
  |---|---|---|---|
  | Idle | on | off | — |
  | Waiting for permission | off | off | — |
  | Recording | off | on | red pulsing dot, "Recording...", mm:ss timer |
  | Processing | off | off | spinner |
  | Completed | on | off | real transcript, Whisper confidence; the turn is added to the Conversation Stream |

- **Handled with clear messages:**
  - permission denied;
  - no microphone, or microphone busy;
  - insecure page (http on a LAN address: browsers block the mic there);
  - unsupported browser or format;
  - empty or too-short (<0.5 s) recording, which is not uploaded;
  - Whisper "no speech";
  - network failure;
  - server/decoder errors (a short message; raw FFmpeg output goes only to the console);
  - test-mode (`is_mock`) responses, which are refused, not shown.
- Only one session at a time; repeated clicks open the mic once.
- Leaving the page while recording discards the audio (no upload) and releases the mic.
- Files: `frontend/src/components/LiveHub.jsx`, `frontend/src/services/api.js` (the only caller of `speechToText`).

**Verification** (isolated copy: backend 8010 on a throw-away SQLite DB with the real Whisper model loaded, frontend 3005, throw-away test user; real Postgres not touched). The browser pane has no real microphone, so the mic was replaced by a Web-Audio stream playing a locally generated (pyttsx3) 7.5 s English speech clip. MediaRecorder, the upload and Whisper were all real.
- **Idle:** Start enabled, Stop disabled.
- **Recording:** Start disabled, Stop enabled, "Recording... 00:02", and 0 uploads while recording.
- **Stop:** mic track "ended" immediately; processing shows both buttons disabled.
- **Upload:** exactly 1 file, `mic_recording.webm`, 112,790 bytes. It decodes to 7.5 s, which is the full clip.
- **Transcript shown:** "Hello doctor. I have a fever and a headache since yesterday. Please help me find the pharmacy." (Whisper confidence 84%; the backend log shows `engine whisper_model, Mock: False`). It was added to the Conversation Stream, and the UI returned to idle.
- **Permission denied:** message shown, idle, no upload.
- **Triple click:** one `getUserMedia` call.
- **Empty and 0.2 s recordings:** "empty or too short" notice, no upload.
- **Silent audio:** uploaded; Whisper reported no speech; notice shown, no fake message.
- **Network failure:** "Could not reach the speech service" message.
- **Corrupt audio:** backend 422; short "could not be decoded" message.
- **Leaving the page mid-recording:** mic ended, 0 uploads.
- `pytest` 152 passed; `npm run build` OK.
- **Real microphone:** the user tested their own voice at `http://localhost:3001/hub` on 2026-12-17 and confirmed it works.
- **Known limit:** on the phone via `http://192.168.0.4:3001` the browser blocks microphone access because the page is not https. The UI says so.
- **Pre-existing backend behaviour, not changed:** 422 responses for undecodable audio include FFmpeg's full output, including a server temp path, in the API error message.

## 2026-12-17 ~17:55 — Live Hub: transcript playback + separate Text-to-Speech Output box

**Inspected first**
- Speech-to-text was already Whisper (`POST /api/speech-to-text`) via the Start/Stop recorder from the previous entry; it is reused unchanged.
- Existing TTS:
  - the browser `speechSynthesis` (`speakText` in LiveHub, used by sign recognition and the Conversation Stream);
  - the backend `POST /api/speech/synthesize` (pyttsx3). The backend ignores the requested language, and this PC has only two English SAPI voices (David, Zira), so it cannot speak Telugu or Hindi.
- **Decision:** the browser engine is primary (per-language voice, instant stop). The backend endpoint is the fallback only when the browser has no speech engine, and only for English. No new API or speech engine was created.

**Changes (frontend only; no backend, auth or DB changes)**
- **New `frontend/src/services/speechPlayback.js`**, one shared player:
  - voice choice per language (prefers xx-IN, then the default voice);
  - script-based language detection (Telugu / Devanagari / otherwise English);
  - text split into sentence-sized pieces in order with all punctuation kept (long single utterances get cut off in some browsers);
  - only one playback at a time: a new one stops the old, and the old owner shows "Stopped";
  - a clear error when no voice exists for the language; the server fallback.
- **`frontend/src/services/api.js`:** new `synthesizeSpeech()` wrapper for the existing `/api/speech/synthesize`, with real error messages.
- **`frontend/src/components/LiveHub.jsx`:**
  - **Hearing Voice Input:** Speak Text / Stop Speaking under the transcript. Playback uses the language Whisper detected and never starts automatically. The status line shows Recording / Processing / Transcription completed / Error. Starting a recording stops any playback first, so the mic does not record it.
  - **New Text-to-Speech Output box** below it, same card style:
    - textarea with "Type what you want to communicate..." and a 3000-character counter;
    - voice language selector: Auto (from text) / English / Telugu / Hindi;
    - Speak Text (disabled when empty or whitespace), Stop Speaking, Clear Text (clears only this box);
    - status pill: Ready / Speaking / Stopped / Completed / Error, with the voice used;
    - a line showing which of the three languages this browser can speak.
  - The existing `speakText` helper now stops through the shared player (one-line change), so the boxes show "Stopped" when a sign or chat message interrupts them.
  - The voice card header now wraps on narrow screens.

**Verification**
- **Setup:** an isolated copy (backend 8010 on a throw-away SQLite DB with the real Whisper model, frontend 3005, throw-away test user). The microphone was simulated with locally generated pyttsx3 speech clips; MediaRecorder, upload and Whisper were real. The browser pane's speech engine was real; utterances were logged.
- **Short recording (2.4 s):** 1 upload, 2.4 s of audio; transcript "Good morning, thank you."
- **Long recording (27.7 s):** 1 upload (422 KB, 27.7 s); transcript word for word, all 5 sentences.
- **Nothing is spoken automatically** after transcription (0 utterances).
- **Transcript playback:** 6 pieces, in order, joined = the transcript exactly (en voice). Stop → engine silent in about 50 ms, "Stopped". Replay ran to "Finished speaking" (28 s).
- **Typed text:**
  - Speak is disabled when empty or whitespace-only; typing speaks nothing.
  - A multi-line message with !, :, ?, 10:30 and quotes was spoken in 4 pieces with punctuation kept.
  - Stop → silent in about 30 ms, "Stopped". Edit → "Ready"; replay → "Completed".
- **One playback at a time:** typed box speaking, then transcript Speak → typed box "Stopped", transcript "Speaking". Starting a recording while speaking stops playback.
- **Clear Text:** empties only the typed box; the transcript is unchanged.
- **Languages in the browser pane:** only English voices (Microsoft David/Mark/Zira), so Telugu and Hindi text (auto-detected or selected) show "No Telugu/Hindi voice is installed…" (Error). English works.
- **Server fallback** (browser engine hidden): English → 1 call to `/api/speech/synthesize`, played, "Completed". Stop mid-playback → "Stopped". Network failure → "Could not reach the speech service". Telugu → "server voice supports English only".
- **Errors:** mic permission denied and the recording network failure each show a message; the status reads "Error…" and you can try again.
- **No regressions:** the Conversation Stream typed bar still adds the message and speaks it.
- **Layout:** mobile (375 px) has no horizontal overflow; desktop (1440) shows both boxes stacked in the left column.
- `pytest` 152 passed; `npm run build` OK. Test servers, DB and temporary clips were removed.

**Needs real-device verification**
- A real human voice through a physical mic (done earlier by the user for recording, not yet for playback).
- Telugu and Hindi voices: they depend on the browser/OS. Chrome usually has "Google हिन्दी"; Microsoft Edge has online Telugu and Hindi voices; Windows can add them under Settings → Time & language → Speech.
- Phone over `http://192.168.0.4:3001`: recording is blocked (not https); playback should work.

## 2026-12-17 ~18:15 — Text-to-speech set to English only (user decision)
- **Background:**
  - The user's Chrome has no Telugu voice.
  - The user declined the ~300 MB offline Telugu/Hindi voice download (Meta MMS-TTS) and declined relying on Edge.
  - They asked to keep only English for now.
- **`LiveHub.jsx` changes:**
  - Both Speak Text buttons (transcript and typed box) always use the English voice.
  - The language selector and the "Voices in this browser" line were removed; the box now says "Spoken in English".
  - Text in Telugu or Hindi script is not read by an English voice. It shows "Only English can be spoken for now…" (Error). Telugu typed in English letters (e.g. "em chesthunav") is spoken by the English voice.
- **Unchanged:**
  - `speechPlayback.js` still supports other languages, so re-enabling them later is a small UI change.
  - Whisper speech-to-text still follows the app's language button.
- **Verified** in the isolated test copy:
  - selector and availability line are gone;
  - "em chesthunav? Please wait." was spoken (2 pieces, English voice) and reached Completed;
  - Telugu and Hindi script show the error, with 0 utterances;
  - English Stop gave "Stopped" with the engine silent;
  - `npm run build` OK.
- Transcript playback was not re-recorded for this change; its code path only lost the language lookup.

## 2026-12-17 ~19:00 — Scenario Assist: phrase library, place navigation, real ISL video guides

**Inspected first**
- `Scenarios.jsx`: 14 hard-coded phrases in 5 categories.
- `VideoDemonstrationModal.jsx`: a placeholder showing "Demonstration video not bundled in this build", plus generic non-manual-marker text.
- Every `videoUrl` pointed to files that never existed: there was no `public/videos/`.
- `backend/app/api/videos.py` "verified catalog": 6 entries with non-existent URLs, not used by the frontend. It was left unchanged; see the limitations.
- No sentence translation service exists (`LanguageContext` is word-level), so Telugu and Hindi were written for the library.

**Real ISL videos (no invented demonstrations)**
- **Sources:** both CC BY 4.0, verified on the official Mendeley pages today.
  - ISL-CSLTR: Elakkiya R & Natarajan B, SASTRA, 2021, doi:10.17632/kcmpdxky7p.1. Native signers of Navajeevan School for the Deaf plus student volunteers.
  - ISLVT: Waghmare & Deshpande, Cummins College, 2024, doi:10.17632/98mzk82wbb.1. One professional signer.
- **Clips:** 27 sentences whose dataset label matches an everyday phrase (23 ISL-CSLTR + 4 ISLVT), giving 46 recordings. Most ISL-CSLTR sentences have a second signer.
- **Re-encoding:** H.264 at up to 480p, audio removed, poster frames, saved to `frontend/public/videos/isl/` (5.6 MB). The signing was not edited.
- **`ATTRIBUTION.md`** in that folder lists the credits, licence, changes, and each clip's original file with a SHA-256 prefix.
- **Clip checks:**
  - The HD files with shortened names ("fever (2).MP4") were compared frame by frame with the full-name files: they contain multi-sign sentence recordings.
  - Second recordings of 1 s or less were dropped (4), so a possibly cut-off sign is never shown.
  - A contact sheet of all 27 primary clips shows a signer mid-sign in each.
- **Limit:** each sign's correctness rests on the dataset's labels; nobody on the team has reviewed it as an ISL expert.

**Frontend changes**
- **New `frontend/src/data/scenarioPhrases.js`:**
  - 116 phrases in 12 situations, including every phrase in the request plus useful extras (pharmacy, bank and government phrases, and "I cannot hear. Please write it down.");
  - each phrase has English, Telugu and Hindi, a situation, one or more places, an urgent flag and an optional video;
  - `ISL_VIDEOS` and `ISL_VIDEO_SOURCES`;
  - a header comment on adding a verified video later: drop the file in, add one entry, set `video` on the phrase.
- **`Scenarios.jsx`, rewritten:**
  - 14 place chips with counts: All, Everyday, Hospital, Pharmacy, Mall, Restaurant, Bus, Railway, Airport, School/College, Police, Hotel, Bank, Government;
  - each place lists its own situation's phrases first;
  - keyword search over English, Telugu, Hindi, situations and places, with an empty state offering Clear search / Search all places;
  - an "Only phrases with an ISL video" filter and a responsive grid;
  - cards show the situation, an urgent badge, "ISL video" or "No video yet", and all three languages;
  - Speak Aloud (English, through the shared `speechPlayback` player, toggles to Stop) and Sign Guide;
  - a footer with the video credits and a translation-review note.
- **`VideoDemonstrationModal.jsx`, rewritten:**
  - a real `<video>` with native controls (play/pause/volume/fullscreen), Replay, speed 0.5×/0.75×/1×, and a Signer 1/2 switch;
  - the signed sentence (dataset label) and ISLVT gloss, with a "closest verified recording" note when the wording differs ("I want water" → "I need water");
  - full source, licence and changes;
  - with no video: **"Verified ISL video currently unavailable."**, without invented step-by-step instructions, Speak Aloud still available; a failed load shows its own message;
  - Escape, backdrop click and the close button work. The modal was also fixed to stop calling a hook after an early return.
  - The generic, unsourced "non-manual marker" advice was removed.

**Verification**
- Isolated copy: backend 8010 on throw-away SQLite, frontend 3005, throw-away user.
- **Places:** all 14 work (`aria-pressed`); for example Hospital 26 phrases / 10 with video, Airport 15 / 1. Hospital now starts with "I am not feeling well".
- **Search:** "water", "నీళ్లు", "पानी" and "ticket" each return the right cards; "xyzqq" in Hotel shows the empty state with both buttons. The video-only filter shows only cards with video.
- **Speak Aloud:** spoke "How can I help you?" (the "(for staff)" note is not spoken); Stop silenced the engine.
- **Video:** "I need water" plays at 854×480, 5 s, with the time advancing. Signer 2 loads; 0.5× applies; Replay resets to 0 and plays; Escape closes.
- **All 46 recordings decode and all 46 posters load**; every phrase's video and place references are valid; no unused videos.
- **Fallbacks:** "Where is the bus stop?" shows the unavailable message (no video element, Speak available); a broken src shows "could not be loaded".
- **Layout:** mobile 375 has no horizontal overflow and the modal fits; desktop 1440 grid checked.
- `pytest` 152 passed; `npm run build` OK.

**Limitations**
- Only 28 of 116 phrases have video; the others need verified recordings. The ISLRTC dictionary is a candidate source but is not openly licensed for bundling, so it was not used.
- ISL varies by region: these are one or two signers per sentence (Tamil Nadu / Andhra Pradesh, and Pune).
- Telugu and Hindi translations need native-speaker review. Gendered Hindi uses neutral forms or "गया / गई".
- Speak Aloud is English only (the earlier user decision).
- Backend `/api/videos/catalog` still lists 6 non-existent video URLs; it is unused by the UI and should be removed or pointed at the new library.

## 2026-12-17 ~19:30 — Backend video catalog now lists the real ISL clips

- **Before:** `backend/app/api/videos.py` "verified" catalog listed 6 videos whose files never existed, with unsourced non-manual-marker text. It was not used by the UI.
- **Now:**
  - `/api/videos/catalog` (optional `?category=` situation or place) and `/api/videos/search?q=` (English/Telugu/Hindi) return the 27 bundled ISL sentence videos (46 recordings).
  - Each video carries its dataset label, ISLVT gloss, recording/poster URLs (served by the frontend from `/videos/isl/`), source credit with DOI, licence (CC BY 4.0) and linked phrases.
  - New `/api/videos/sources` returns the sources, licence, changes note and translation-review note.
- **Single source of truth:** the data lives in `frontend/src/data/scenarioPhrases.js`. `npm run export:isl-catalog` (new `frontend/scripts/export-isl-video-catalog.mjs`) writes `backend/app/data/isl_video_catalog.json`, which the API reads. Re-run it after adding a video.
- **Tests:** new `backend/tests/test_isl_videos.py` (5 tests). It checks counts and licence; that every listed video and poster file exists on disk; the situation/place filters; tri-lingual search; and the sources endpoint. The full suite has 157 passed.
- **Live backend:** restarted on :8000 (Postgres); the catalog serves 27 videos.
- **Still unused:** the frontend helper `getVerifiedVideos()` in `services/api.js` is still unused; the page reads the data module directly.

## 2026-12-17 ~19:10 — Mitra AI Assistant: Gemini model fixed and tested in the browser

**Problem found:** `GEMINI_API_KEY` was set and valid (Google accepted it). But `GEMINI_MODEL=gemini-1.5-flash` and both code fallbacks (`gemini-2.0-flash`, `gemini-2.5-flash`) are retired or closed to new users, so every Gemini call returned 404. Mitra silently answered from the built-in curriculum text instead of Gemini.

**Changes (owner approved; API key not read out, displayed or modified)**
- **`backend/.env`:** only the `GEMINI_MODEL` line changed, to `gemini-3.5-flash-lite`. A SHA-256 comparison confirmed the API key line and every other line are byte-identical.
- **`app/core/config.py`:**
  - default model `gemini-3.5-flash-lite`;
  - new `GEMINI_FALLBACK_MODELS` (default `gemini-flash-lite-latest,gemini-3.5-flash`), tried in order only after the main model fails;
  - new `GEMINI_TIMEOUT_SECONDS=30`.
- **`app/services/ai_assistant_service.py`:**
  - uses the configured backups and the timeout; treats an empty Gemini answer as a failure;
  - logs each failure by error type only (never the key);
  - once a backup answers, uses it for later requests;
  - the curriculum answer is now labelled `isl_curriculum_engine (Gemini request failed)`.
- **`app/schemas/ai_assistant.py`:** `model_used` example and description updated.
- **Frontend `services/api.js` `askAiAssistant`:** HTTP errors and non-JSON responses now return an honest error message. Previously a failed request showed "Here is what the ISL knowledge base says." with no answer.
- **Frontend `components/AiAssistant.jsx`:**
  - each answer shows who wrote it: "Written by Gemini (model)", "Built-in curriculum answer (Gemini unavailable)", "Topic not in the ISL knowledge base…" or "Not answered: connection or server error";
  - headings, **bold** and bullet lists are formatted with React elements (no HTML injection) instead of showing raw `###` and `**`.
- **New `tests/test_ai_gemini_fallback.py`** (5 tests, Gemini faked; no quota used): Gemini answers; a backup is used only after the main model fails; the curriculum answer only when every model fails; off-curriculum questions never call Gemini; no key means curriculum mode.

**Browser test.** The test frontend (port 3005) ran the same frontend code as the live app; its backend (8010) used a throw-away SQLite database but the real Gemini key; throw-away test user.
- **Normal configuration (`gemini-3.5-flash-lite`):**
  - "How to sign DOCTOR in ISL?", "Explain Non-Manual Markers for Wh-Questions", "What is the difference between ISL and ASL?" and "How to sign HELP in emergencies?" were answered by **Gemini gemini-3.5-flash-lite** (`gemini_active=true`, grounded, sources listed), taking 2.7–11.3 s;
  - the answers render formatted, with no raw markdown left.
- **Off-curriculum question** ("What is the capital of France and who won the 2022 football world cup?"): refused by the curriculum guardrail in 1.2 s without calling Gemini (`model_used=isl_curriculum_guardrail`). This is the designed behaviour: Mitra only answers from the ISL knowledge base.
- **Real failure** (backend restarted with retired `gemini-1.5-flash` plus backup `gemini-2.0-flash`): both returned NotFound in the log, and the page showed "Built-in curriculum answer (Gemini unavailable)".
- **Real backup switch** (retired main model, default backups): the log shows `gemini-1.5-flash failed: NotFound` → `gemini-flash-lite-latest answered`. The next question went straight to the backup.
- **Backend down:** "Mitra could not answer right now (server error 500)".
- **History:** all 8 questions were saved for the logged-in user; a signed-out history request returns 0 items; Send is disabled for empty input.
- **Key exposure:** the key (and its first 20 characters) was not found in:
  - `frontend/src` (30 files), `frontend/dist` (98) or `frontend/public` (95);
  - any of the 119 server logs from this session;
  - the live 3001 HTML and JS modules, or the ask-ai response;
  - browser storage or page HTML.
  The frontend has no `.env` and no GEMINI/GOOGLE variables.
- **Totals:** `pytest` 162 passed; `npm run build` OK.
- **Live servers:** backend :8000 restarted; its log shows `Initialized Google Gemini [gemini-3.5-flash-lite]`. The :3001 dev server serves the updated frontend.

**Not yet verified:** a question asked in the owner's own logged-in session on the live app (3001 → 8000 Postgres). The browser pane has no login there, and creating an account in the real database needs the owner's approval.

**Notes**
- `google-generativeai` 0.8.6 is deprecated by Google; it still works, but should be migrated to the `google-genai` SDK later.
- `gemini-3.8-flash` timed out once in the earlier direct check and is not used.

## 2026-12-18 ~17:45 — Mitra AI Assistant: full verification, root causes of wrong answers, grounding fixes

**1. API key and models (key never printed)**
- `backend/.env`: `GEMINI_API_KEY` present, non-empty (53 characters), not a placeholder. No process environment variable overrides it.
- The app's `settings` loads the same value as the file (boolean comparison).
- Google accepts the key: `list_models` succeeded and shows 52 models that support generateContent. **Status: PRESENT and VALID.**
- Configured models, each tested with a real grounded prompt:

| Model | Role | Result |
|---|---|---|
| `gemini-3.5-flash-lite` | main | OK, 1.1 s |
| `gemini-flash-lite-latest` | backup 1 | OK, 0.9 s |
| `gemini-3.5-flash` | backup 2 | OK, but 27.7 s (close to the 30 s timeout) |

- Retired models (no longer used): `gemini-1.5-flash`, `gemini-2.0-flash` and `gemini-2.5-flash` all return 404.

**2. Your 7 questions before the fix (real Gemini, test copy of the backend)**
Gemini answered 6 of them, but only 2 answers were useful:
- "What is ISL?", "ISL vs spoken Hindi" and "Purpose of SANKETIKA" all came back as "verified information not available".
- "Two-handed sign recognition" was answered as if it were about fingerspelling.
- "Emergency" listed sign descriptions and called them "official", with no practical steps.
- "HELLO" gave a description from an unverified note.

**3. Root causes**
- **(a) Knowledge base gap.** The 10 entries were all sign vocabulary and grammar. There was nothing on what ISL is, ISL vs Hindi, SANKETIKA, how recognition works, or what to do in an emergency.
- **(b) Retrieval.** With MiniLM cosine similarity and a 0.20 threshold, generic words ("Indian Sign Language") dominated. "What is ISL?" retrieved transit, daily-vocabulary and shopping notes. The keyword boost also matched substrings, and up to 3 weakly related documents were always passed to Gemini.
- **(c) Provenance (the most serious).** The 10 entries named sources such as "ISLRTC Healthcare & Hospital Accessibility Guide" that could not be traced. Several descriptions (HELP, THANK YOU, PLEASE, SORRY, WATER, YES, NO) closely match **American** Sign Language signs. The prompt called this "verified ISL learning data", so Gemini presented it as "official".
- **(d) Prompt.** "Authoritative tutor" and strict "only the context", but no guidance on unverified data, emergencies, off-topic questions or format.
- **Ruled out:**
  - the model name (the current one works);
  - hard-coded answers (the Gemini path was really used);
  - frontend parsing or display (the page shows the real answer).

**4. Fixes**
- `rag_knowledge_service.py`:
  - **Original 10 entries:** marked `verification: "unverified"`. The untraceable source names are replaced by "SANKETIKA project notes (not checked against the ISLRTC dictionary)".
  - **6 new `sourced` entries:**
    - What ISL is (Wikipedia "Indo-Pakistani Sign Language", plus ISLRTC home and About Us pages, read on 2026-12-18);
    - ISL vs spoken Hindi/English grammar (Wikipedia Grammar section, citing Zeshan 2003, read verbatim);
    - SANKETIKA purpose (README / DATASET_STATUS / this file);
    - how two-handed recognition works (read from the code: 128-value frames, 30-frame segments, BiGRU, 0.4 rejection);
    - emergency help in India (112, per the Wikipedia 112 page);
    - the list of the 27 real recorded ISL videos, generated from `app/data/isl_video_catalog.json`.
  - **Retrieval:**
    - whole-word keyword hits instead of substring hits;
    - new `RAG_RELATIVE_MARGIN` = 0.12: documents more than 0.12 below the best match are dropped;
    - the Chroma index is rebuilt whenever the knowledge text changes (a hash is stored in the collection metadata), not only when the count changes.
- `ai_assistant_service.py`:
  - **New prompt rules:**
    - only facts from the context; ignore irrelevant entries;
    - entries are labelled SOURCED or UNVERIFIED, and an unverified description must be called unverified, never official, with a pointer to the ISLRTC dictionary;
    - point to a recorded video only if one is listed;
    - a fixed sentence when the knowledge base does not cover the question;
    - 112 advice only for real emergencies;
    - no greeting, no LaTeX, no "verified knowledge base" claims;
    - answer in the language of the question.
  - **Context handling:**
    - if the best match is a sourced entry, unverified near-ties are not sent;
    - if an unverified entry is used, the recorded-video list is added to the context.
  - **Safety net:** if Gemini uses an unverified entry but leaves out the warning, the warning is appended. This is skipped when Gemini declines.
  - **Messages and fields:**
    - the refusal message no longer claims "certified by ISLRTC";
    - `source_attribution` now lists the real sources of the entries used (previously always "ISLRTC");
    - new response field `unverified_content`.
  - **Curriculum fallback (Gemini down):** returns the best entry with its source and the warning. The invented generic "pedagogical tips" are removed.
- `AiAssistant.jsx`:
  - an amber label "Contains sign descriptions not yet checked against the ISLRTC dictionary";
  - "Knowledge base entries used: …";
  - the refusal label now says Gemini was not asked.
- `config.py`: `RAG_RELATIVE_MARGIN`. `.env` was not touched in this step.

**5. Results after the fix**
Real Gemini (`gemini-3.5-flash-lite`), through the real frontend page (test copy: same code and key, throw-away SQLite DB, test account), all 7 questions:

| Question | Entry used | Result |
|---|---|---|
| What is ISL? | ISL overview | Gemini; correct, sourced facts |
| How do I sign HELLO? | greetings note (unverified) + video list | Gemini; description clearly marked unverified; points to the real "Hi, how are you?" video; amber label shown |
| ISL vs spoken Hindi | overview + grammar | Gemini; predicate-final, question words last, no tense inflection, space, non-manual features |
| Emergency medical help | emergency entry | Gemini; 112 first, ask someone to call, typed message, Scenario Assist phrases and videos |
| Two-handed recognition | recognition entry | Gemini; MediaPipe, 128-value frames, 30-frame segments, BiGRU, 0.4 rejection |
| Purpose of SANKETIKA | SANKETIKA entry | Gemini; includes the honest limits |
| Pride and Prejudice (off-topic) | none | Declined without calling Gemini |

Extra checks:
- "How do I cook biryani?": Gemini declines, with no warning attached.
- "How do I sign DOCTOR?": unverified warning present. After the rule 6 fix, the emergency line is no longer added.
- "capital of France": declined.
- Hindi question "ISL में धन्यवाद कैसे कहते हैं?": declined. Retrieval uses an English-only embedding model, so this is a limitation.

Other verification:
- **Tests:** 16 new tests in `tests/test_mitra_grounding.py`; 3 assertions updated for the new wording. Full suite: **178 passed**. Frontend build OK.
- **Key scan:** 549 files (task logs, test outputs, frontend src/dist, backend app/tests/logs): 0 hits.
- **Logs:** no Gemini failures in the test backend log.
- **Live backend (port 8000, Postgres):** restarted; log shows "16 ISL documents indexed" and Gemini `gemini-3.5-flash-lite`. No question was sent to the live backend, so no rows were written to the real database.

**6. Remaining limitations**
- The 10 sign-description notes are still unverified (now labelled as such). They should be checked against the ISLRTC dictionary by an ISL expert, or replaced.
- The quiz generator (`generate_quiz`) still uses hard-coded questions built from the same unverified descriptions.
- Retrieval is English-only (`all-MiniLM-L6-v2`), so Hindi and Telugu questions mostly get "not covered".
- `gemini-3.5-flash` (backup 2) is slow (about 28 s).
- The `google-generativeai` SDK is deprecated.
- Mitra was not tested in the owner's own logged-in session on 3001 → 8000.

## 2026-12-18 ~18:40 — Mitra upgraded to a Gemini-first general assistant (RAG as context, not a gate)

**Why Mitra refused anything outside its 16 entries (found by reading the code)**
1. `ask_ai` returned a fixed refusal **before calling Gemini** whenever retrieval found no entry above the 0.20 similarity threshold.
2. The prompt told Gemini to use **only** the retrieved entries and otherwise reply "Mitra's knowledge base does not cover this".
3. **No conversation history** was sent (the frontend sent only the current question), so follow-ups could not work.
4. Retrieval uses an **English-only** embedding model (`all-MiniLM-L6-v2`), so Telugu and Hindi questions rarely matched any entry and were refused.

**New pipeline (`backend/app/services/ai_assistant_service.py`)**
1. **Retrieval query.** Telugu/Hindi questions and follow-ups (when there is history and the question is 12 words or fewer) are rewritten by Gemini into one English, self-contained query. Names typed in Latin script (e.g. SANKETIKA) are kept even if the rewrite drops them. If the rewrite still contains Indic script, a plain "translate to English" call is made; this was observed with real Gemini.
2. **RAG.** Same engine: whole-word hits, 0.12 relative margin; sourced entries beat unverified notes; the video list is added when an unverified note is used. **Finding nothing no longer blocks an answer.**
3. **Gemini answers every question.** The prompt holds the persona (ISL/accessibility/SANKETIKA specialist that also answers general questions), the last 10 conversation turns (each up to 2,000 characters), the entries (or "none matched"), and the question.
   - **General answers:** use relevant entries; otherwise answer from general knowledge and say so ("From general knowledge"); say when unsure; never invent sources, statistics, URLs, videos or SANKETIKA features; SANKETIKA facts only from the entries.
   - **Conversation:** ask one clarification question when the request is genuinely ambiguous; length matched to the request.
   - **ISL accuracy:** ISL is not ASL; never describe a specific ISL sign from general knowledge, but say it cannot be verified and point to the ISLRTC dictionary; unverified entries labelled UNVERIFIED; videos only if listed.
   - **Medical/legal:** cautious guidance plus "not professional advice"; for emergencies, 112 first.
   - **Language:** set from the script of the message (Telugu → Telugu, Devanagari → Hindi, otherwise the user's language). Gemini once answered a Telugu question in Hindi, so this is now explicit.
   - **Formatting:** no LaTeX, no entry numbers; the last line is `[[used: N]]` (stripped before display).
4. **Answer post-processing:**
   - the `[[used]]` tag decides which entries are credited and whether the answer is `knowledge_base` or `general_knowledge`; if it is missing, all supplied entries count as used;
   - "(Entry 1)"-style references are removed (English, Telugu, Hindi);
   - if Cyrillic, Bengali or another unexpected script appears, the answer is regenerated once and the cleaner version kept (seen: a Bengali word in Telugu, a Russian word in Hindi);
   - the UNVERIFIED notice is appended if Gemini used an unverified note without saying so.
5. **Failures are never shown as Gemini:**
   - every Gemini call runs in a worker thread with a **hard 30 s limit**. One call with the library timeout of 30 s took 75 s in testing, because the client retried internally;
   - the total budget is 45 s across main and backup models;
   - if every model fails, the best entry is shown as "Built-in knowledge base entry, not an AI answer", or "Gemini is not available…" when nothing matched.
6. **Config (`config.py`, not `.env`):**
   - `GEMINI_FALLBACK_MODELS` = `gemini-flash-lite-latest,gemini-3.1-flash-lite`. `gemini-3.5-flash` was removed as a backup because it took 29–31 s, beyond the timeout; `gemini-3.1-flash-lite` answered in 0.5–1.7 s;
   - new `GEMINI_TOTAL_BUDGET_SECONDS` = 45.

**Knowledge base (`rag_knowledge_service.py`), now 18 entries**
- New sourced entries from the project's own docs: "SANKETIKA architecture, technologies and how to use the app" and "SANKETIKA current limitations and remaining work".
- ISLRTC dictionary link: `https://divyangjan.depwd.gov.in/islrtc/` is the href of "ISL Dictionary Website" on islrtc.nic.in. The site itself refused connections and timed out from this machine, so no per-word links are used.

**Quiz (`generate_quiz`, used by the Academy Quizzes panel)**
- Rebuilt from sourced entries only: Wikipedia/Zeshan grammar, ISLRTC, the 112 page, SANKETIKA docs and the video catalog. 13 questions; every explanation names its source.
- Removed: the questions whose "correct" answers were unverified sign descriptions (DOCTOR, HOSPITAL, HELP, THANK YOU, vowel fingerspelling, Wh-question eyebrows, topic-comment).

**API / frontend**
- `AskAIRequest.history`: up to 30 turns accepted, last 10 used; role `user`/`assistant`, 8,000 characters each; `query` up to 4,000 characters.
- New response field `answer_basis`.
- `askAiAssistant(query, history)` sends the last 10 chat messages, excluding the welcome message and errors.
- Mitra page labels:
  - "Written by Gemini (model) using the knowledge base entries above";
  - "… from general knowledge (no SANKETIKA knowledge base entry used)";
  - "Built-in knowledge base entry, not an AI answer (Gemini unavailable)";
  - the amber unverified label.
- Answer display now renders fenced code blocks, inline code, numbered lists, italics and http(s) links (opened in a new tab; no HTML injection), and drops stray `**`.
- Welcome text and placeholder now mention general questions and the three languages. No layout changes.

**Tests**
- 18 new tests in `tests/test_mitra_assistant_v3.py`, covering:
  - general answers;
  - the used tag;
  - follow-ups with the rewrite;
  - Telugu rewrite;
  - history trimming and validation;
  - reply language;
  - the echoed-Hindi retry;
  - the hard timeout with fallback;
  - entry-mention removal;
  - stray-script regeneration;
  - the quiz using only sourced entries.
- 5 existing assertions updated (refusals are now only for "Gemini unavailable and no entry").
- **Full suite: 197 passed. Frontend build OK.**

**Real Gemini, through the real Mitra page** (test copy: same code and key, throw-away SQLite DB, test account; `gemini-3.5-flash-lite` wrote every answer)

| Category | Question | Result |
|---|---|---|
| Covered by knowledge base | What is the purpose of SANKETIKA? | Correct, from the SANKETIKA entry |
| New ISL question | Good ways to practise ISL daily as a beginner? | Useful tips; points to the ISLRTC dictionary; no invented signs |
| Science | Why is the sky blue? | Correct (Rayleigh scattering, why not violet); marked general knowledge |
| Programming | Python palindrome function | Correct code, shown as a code block |
| Telugu | ISL vs Hindi difference (in Telugu) | First run: answered in **Hindi** (bug). Fixed: now Telugu, correct; stray Bengali word and "Entry 1" mention also fixed in the final run |
| Hindi | How does SANKETIKA recognise two-handed signs? (in Hindi) | First run: **wrong** ("mainly one-handed"): the rewrite had dropped "SANKETIKA/recognition". Fixed: correct Hindi answer from the recognition entry |
| Follow-up | "How accurate is it on a real webcam?" | Correctly resolved "it": not measured yet; only dataset numbers exist |
| ISL vs ASL | Main differences? | Different languages; two-handed vs one-handed fingerspelling; never assume an ASL sign is ISL |
| Unverifiable sign | How do I sign COMPUTER in ISL? | Says it cannot verify; links to islrtc.nic.in and the dictionary site (clickable links) |
| Unverified KB sign | How do I sign HELLO in ISL? | Description marked UNVERIFIED; amber label; points to the real "Hi, how are you?" video |
| Unrelated | Who wrote Pride and Prejudice? | Jane Austen, 1813; marked general knowledge |
| Needs clarification | "How do I sign this?" | Asked what the user wants to sign |
| Medical/emergency | Sudden chest pain, left arm numb | 112 / emergency room first; possible heart attack; seek professional help |
| Hindi follow-up | "How long does it take to learn?" (in Hindi) | Hindi answer about ISL learning time; "it" resolved to ISL |

Other checks:
- **Response times:** mostly 2–7 s; Telugu/Hindi with rewrite 6–15 s. One request took 77 s before the hard timeout was added.
- **Academy:** Quizzes panel shows the new questions (e.g. "What is India's single emergency number…").
- **Key scan:** 577 files (task logs, test outputs, frontend src/dist, backend app/tests/logs) plus browser storage and page HTML: 0 hits; the frontend has no Gemini references.
- **Cleanup:** test servers stopped, test DB deleted.
- **Live backend (8000, Postgres):** restarted; log shows 18 entries indexed and `gemini-3.5-flash-lite`. No questions were sent to it.

**Known limitations / remaining work**
- **Web search:** no live web search or citations for general facts. Gemini's Google Search grounding needs the newer `google-genai` SDK (not installed) and may be billed separately, so it was not enabled without the owner's approval. General-knowledge answers are labelled as such instead.
- **Unverified notes:** the 10 sign-description notes are still unverified (labelled). The **Academy flashcards** (`IslAcademy.jsx`, a separate module) still show the same unverified descriptions (e.g. DOCTOR) as instructions; the quiz topic label still says "Healthcare Signs".
- **Language quality:** occasional stray foreign words are only reduced (one regeneration), not impossible. Retrieval still embeds English only, so it depends on the Gemini rewrite.
- **Cost and speed:** Telugu/Hindi questions and follow-ups cost one extra Gemini call (the rewrite).
- **SDK:** `google-generativeai` is deprecated; migrate to `google-genai`.
- **Not yet tested:** Mitra in the owner's own logged-in session (3001 → 8000).

## 2026-12-18 ~19:00 — Academy flashcards: unverified (ASL-like) sign instructions removed; every card now sourced

**What was wrong (inspection of the whole Academy: `IslAcademy.jsx` flashcards + quiz, `/sign-practice.html`, `/sentence-practice.html`, `generate_quiz`)**
- The 4 flashcards (DOCTOR, HELP, WATER, THANK YOU) showed "Execution Instructions" and "Linguistic Tips" with no source. These descriptions closely match the **American Sign Language** signs for those words (e.g. WATER = "W" handshape tapped on the chin; HELP = thumbs-up fist lifted on a flat palm), so they were removed rather than just labelled.
- Mitra's knowledge notes had the same four descriptions word for word.
- The Academy header claimed "authenticated ISL grammar, handshapes, numbers"; quiz topic names ("Healthcare Signs", "Grammar & NMMs", "Alphabet & Vowels") did not match the sourced questions.
- Word Sign Practice (INCLUDE landmark recordings) and Sentence Practice already named their sources; quizzes were already sourced-only (previous section).

**Changes**
- `frontend/src/components/IslAcademy.jsx` (same card layout, arrows and quiz):
  - 7 cards, each pointing to a real ISL recording already in the project, with the source named on the card:

    | Card | Real ISL recording | Source |
    |---|---|---|
    | HELLO | "Hi, how are you?" video; INCLUDE word "Hello" | ISL-CSLTR (CC BY 4.0); INCLUDE (AI4Bharat, CC BY 4.0) |
    | THANK YOU | "Thank you so much" video; INCLUDE word "Thank you" | ISL-CSLTR; INCLUDE |
    | HELP | "Help me" video | ISL-CSLTR |
    | WATER | "I need water" video (2 recordings) | ISL-CSLTR |
    | HOSPITAL | INCLUDE word "Hospital" | INCLUDE |
    | MEDICINE | INCLUDE word "Medicine" | INCLUDE |
    | DOCTOR | **none**: card labelled **UNVERIFIED**, teaches no sign, links the ISLRTC dictionary | — |

  - Videos play inside the card (same files as Scenario Assist, via `scenarioPhrases.js`); INCLUDE words link to the Word Sign Practice page opened at that word.
  - Every sourced card notes that recordings show how those signers signed it, regional versions differ, and they are not an official ISLRTC standard.
  - Header text, quiz subtitle and quiz topic labels made accurate (topic values unchanged).
- `frontend/public/sign-practice.html`: opens the word named after `#` (e.g. `#Thank%20you`); otherwise unchanged.
- `backend/app/services/rag_knowledge_service.py`: DOCTOR, HELP, WATER and THANK YOU lines in the unverified notes now say there is no checked ISL description, that the old one matched the ASL sign, and point to the real recordings (DOCTOR: ISLRTC dictionary).
- Tests: new `tests/test_academy_content.py` (no handshape instructions in the flashcards; every card is backed by a catalog video file or an INCLUDE word on the practice page, or labelled unverified; Mitra notes no longer carry the four descriptions). `test_ask_ai_grounded_response` now expects the new DOCTOR note. **Full suite: 200 passed. Frontend build OK.**
- Live backend (8000) restarted: 18 entries indexed (rebuilt for the changed notes), Gemini initialised.

**Still open**
- The other 10 unverified notes in Mitra still hold descriptions that look ASL-derived, e.g. SORRY (fist circling on chest), YES (nodding fist), number 10 (shaking thumbs-up). They stay labelled UNVERIFIED in every answer; removing them is a separate decision.
- No verified source for DOCTOR in the project (INCLUDE has the word, but it is not among the clips extracted for the practice page).

## 2026-12-18 ~23:20 — Complete ISL Academy, Quizzes and My Progress (persistent, per user)

**What was built**
- **ISL Academy** (`/academy`): 7 modules, each on its own page with breadcrumbs and a back link. Dark panels with lime-green accents, applied only inside the Academy, Quizzes and My Progress pages; the sidebar and the rest of the app are unchanged.
  1. Alphabet: 25 letters, each with photos of up to 2 ISLAN signers (two-handed alphabet). **J is listed as unavailable**: ISLAN has only the one-handed variant.
  2. Numbers: 1–10 from ISLAN photos. **0 is unavailable** (no photo in ISLAN).
  3. Vocabulary: 96 words in 9 categories (greetings, family, food, education, healthcare, emergency, travel, shopping, daily life). Each has the real hand movement (MediaPipe landmarks) of 2 clips from INCLUDE (70) or ISL60 (26). 9 words are listed as unavailable with the reason and, where one exists, a link to a related sentence video.
  4. Phrases: all 27 ISL-CSLTR / ISLVT sentence videos in 6 categories, each with the dataset gloss. 8 common phrases without a recording are listed as unavailable; no fake player is shown.
  5. Grammar: 8 lessons. Statements are labelled **Sourced** (Wikipedia / Zeshan) or **Observation** (what dataset glosses show, not an official rule), with dataset examples and videos, plus an ordering self-check.
  6. Practice: 6 self-check sets (answer shown at once, not saved), plus camera practice that links to the Live Hub's real model predictions and lists the user's saved camera attempts.
  7. Quizzes (`/quizzes`): 6 quizzes (Alphabet 10, Numbers 8, Vocabulary 10, Phrases 8, Grammar 8, Mixed 12). One question at a time, previous/next, question map, progress bar, a warning for unanswered questions, Submit, score and %, a full review with media and the correct answer, and Retry.
- **My Progress** (`/progress`):
  - lessons total, completed, in progress and remaining, per module and overall;
  - per quiz: attempts, latest, best, average, accuracy, correct, incorrect and last date;
  - overall accuracy = correct ÷ answered, kept separate from lesson completion;
  - accuracy by module as a bar chart, and the score of each attempt over time as a line chart;
  - best and weakest module, strengths (≥80%) and needs-practice (<60%), most-missed answers;
  - recent activity, attempt history, and empty states for each section.
- Content: `backend/app/services/academy_content.py` (sources, categories, phrases, grammar, quiz plans) and `scripts/build_academy_content.py`, which writes `frontend/public/academy/media/` (258 files, 9.8 MB, hashed names) and `app/data/academy_media.json`. ISLAN portrait photos are rotated upright. Each lesson shows its source and licence.

**APIs** (`/api/v1/academy`)
- `GET /catalog` (public).
- `GET /lessons/progress`, `PUT /lessons/{slug}/progress`, `DELETE /lessons/{slug}/progress/completed`.
- `POST /quizzes/{key}/start` and `POST /quizzes/{key}/submit`.
- `GET /quiz-attempts` and `GET /quiz-attempts/{id}`.
- `GET /practice/{module}` (public, includes answers).
- `GET /dashboard`.

**Scoring and progress logic**
- Quiz questions are generated on the server from a seed; answers are never sent before submission. The server re-creates the questions from the seed and content version and grades them itself; an unanswered question counts as incorrect.
- Each attempt has a client UUID, unique per user, so repeated Submit clicks never store a second attempt. The UI also blocks double clicks. Every attempt is a new row; retries never overwrite earlier ones.
- A content change between start and submit returns 409 ("start again").
- Opening a lesson sets it In Progress, and opening never downgrades a Completed lesson. "Mark as Learned" sets Completed and "Mark as not learned" sets it back to In Progress.
- Best and weakest module need at least 3 answers in a module, and weakest needs 2 ranked modules.

**Database** (alembic `0003_isl_academy`, additive only; existing tables reused)
- `lessons` + `slug` (unique, nullable). Academy lessons are created on first use with category `academy:<module>`.
- `learning_progress` + `status`, `started_at`, `completed_at`, `updated_at`.
- `quiz_results` + `quiz_key`, `correct_count`, `attempt_uuid`, `started_at`, plus a unique index on (`user_id`, `attempt_uuid`).
- New table `quiz_answers`: one row per answered question (module, item, prompt, selected, correct, is_correct).
- Dry-run on scratch SQLite (up, down, up), then **applied to the live Supabase Postgres**. Row counts before and after are identical: users 6, conversation_history 133, learning_progress 1, lessons 1, quiz_results 1, practice_attempts 43, password_reset_tokens 6. The one earlier quiz result shows as "Earlier Academy quiz" (4/5, 80%).
- Note: alembic has a second, older head `0001_auth_users` that predates this work. Use `alembic upgrade 0003_isl_academy`, not `head`.

**Security fixes found during inspection**
- `GET /api/v1/conversations/` needed no login and returned any user's history; it now requires login and returns only the caller's.
- `GET /quizzes/results` and `GET /practice/attempts` accepted another user's `user_id`; they now return 403.
- Lesson create, update and delete (any user could delete lessons, cascading to everyone's progress) now return 403.

**Tests (real results)**
- New `tests/test_academy_api.py` (9 tests): auth required, no answers before submit, grading, duplicate submit, retry history, 409/422, cross-user 404/403, metric maths, legacy endpoint ownership, locked lesson writes.
- `tests/test_academy_content.py` now checks the new catalog: no ASL descriptions, every lesson sourced, every media file on disk, unavailable items carry a reason, grammar points labelled.
- **Full backend suite: 211 passed. Frontend build OK.**
- Browser workflow on an isolated SQLite backend with two throwaway users:
  - opened all 5 lesson modules; lesson opened → In Progress → Mark as Learned → Completed;
  - Next/Previous; status survived a page reload;
  - all 6 quizzes taken; no answer revealed before submit; a triple-click on Submit stored 1 attempt;
  - retry kept both attempts (0% and 10%); review shows the media;
  - My Progress numbers checked by hand: 66 answered, 16 correct → 24.2%;
  - log out → protected pages redirect to login → new login shows identical data;
  - user 2 sees empty states and gets 404/403 for user 1's records;
  - with the server stopped, pages show an error and never claim "saved";
  - mobile 375 px has no horizontal overflow;
  - Dashboard, Scenario Assist and Live Hub load; Mitra answered a real question (Gemini, grounded); recognition status and video catalog return 200.
- Found and fixed during the browser test:
  - a fast double-click sent two requests (the server already de-duplicated); now blocked in the UI;
  - the duplicate response lacked review media; now included;
  - server errors showed a bare "HTTP 500"; now explained in plain words.
- The live backend (8000) was restarted with the Academy and serves it through the 3001 frontend.

**Limitations**
- The reference screenshots mentioned in the request were not attached or found in the project. The existing app is light and purple, so the dark and lime style is limited to the Academy pages.
- No ISLRTC illustrations are bundled (the dictionary site was unreachable); every lesson links to it instead. ISL60 is a community dataset (MIT). Glosses from ISL-CSLTR and ISLVT disagree on word order; this is shown as an observation.
- Quiz media are hashed, but the public catalog maps each hash to its lesson. A determined user can look answers up; quizzes are for learning, not proctoring.
- Practice self-checks are not saved by design; camera practice is saved by the Live Hub.
- The old `IslAcademy.jsx` file is no longer routed (kept on disk). The 10 remaining unverified Mitra notes are unchanged.
- Verification inside the owner's real account is still to do: the owner signs in themself at localhost:3001.

## 2026-12-19 ~10:30 — Profile page: real account details, editing, picture, password change

**What the inspection found**
- SANKETIKA does **not** use Supabase Auth. It has its own email/password sign-in (bcrypt hashes, JWTs signed by the backend with a `token_version` claim). Accounts live in the app's `users` table in the Supabase Postgres database. Supabase's `auth.users` table is not used by the app.
- Before this change `users` had only id, name, email, password_hash, token_version and created_at. The old profile card showed name, email, initials, logout and 3 shortcuts.
- Security holes found and fixed:
  - `GET /api/v1/users/` listed every account's name and email to any signed-in user; it now returns 403.
  - `GET /api/v1/users/{id}` returned any user's profile; it now serves only your own.
  - `PUT /api/v1/users/me` set a new password without the current one and without ending other sessions; it is now refused with a pointer to the checked route.

**What was built**
- `/profile` (`frontend/src/pages/ProfilePage.jsx`, which replaced the inline `ProfileView` in App.jsx). It keeps the purple gradient header, the glass styles, and the Dashboard / Live Communication Hub / Welcome Page shortcuts.
  - Header: profile picture or initials, full name and email (wrapping, never truncated), Edit Profile, Log Out.
  - Profile information: full name, email, phone, preferred language, profile picture. Empty fields say "Not provided".
  - Account & security:
    - status "Active" (the only state SANKETIKA has);
    - email verification shown truthfully as not available;
    - member since, last updated, account ID;
    - Change Password (current + new + confirm; afterwards you are signed out everywhere and land on the login page with a notice);
    - Log Out.
    - Account deletion is not offered, because no safe deletion flow exists.
    - No role is shown, because SANKETIKA has no roles.
  - Edit Profile modal:
    - pre-filled; full name (required) and phone (optional, validated); preferred language (English / Telugu / Hindi / not set); picture upload / change / remove;
    - Save Changes and Cancel; field errors and server errors are shown; the display and header refresh after saving;
    - the email is shown read-only, because there is no email-change verification.
- The saved preferred language becomes the app language at every sign-in. Logout resets it to English, so the next person on the same browser does not inherit it.
- **APIs** (`backend/app/api/profile.py`, all for the token's own user only; no user id in any path or body):
  - `GET /api/v1/profile`;
  - `PATCH /api/v1/profile`: only the fields sent change; unknown or protected fields such as id, email, created_at or password give 422; a blank name is refused; phone "" removes the number;
  - `PUT / GET / DELETE /api/v1/profile/avatar`: JPEG / PNG / WebP up to 2 MB, decoded and re-encoded by Pillow to a 256×256 JPEG without metadata, served with `no-store`.
  - `/api/auth/me` now also returns `preferred_language` and `avatar_updated_at`.
- Phone rule (same on server and form): 7–15 digits, optional leading +, spaces / hyphens / brackets allowed. A 10-digit number without a country code must start with 6–9 (Indian mobile). Stored compactly, e.g. `+919848022338`.

**Database** (alembic `0004_user_profile`, additive)
- `users` + `phone`, `preferred_language`, `updated_at`, `avatar_updated_at` (all nullable, so existing accounts show "Not provided"). Every account already has its `users` row, so no profile record can be missing.
- New table `user_avatars` (user_id primary key, foreign key to users with ON DELETE CASCADE, content_type, data, updated_at).
- PostgreSQL only:
  - CHECK `ck_users_preferred_language` (NULL, en, te or hi);
  - **Row Level Security enabled on `users` and `user_avatars`** with no policies. The backend role (`postgres`, BYPASSRLS) is unaffected. Supabase's public API roles (`anon`, `authenticated`), which already had no SELECT / INSERT / UPDATE / DELETE grants, can now never read or change a profile row, even if grants are added later.
  - Per-user rules can't be RLS policies here, because the app's JWTs are not Supabase Auth tokens. They are enforced in the API, as above.
- Dry-run on scratch SQLite (up, down, up), then applied to the live database. A fingerprint (hash) of all 6 existing user rows (id, name, email, password hash, token version, created) was identical before and after. Other tables were unchanged: conversation_history 133, learning_progress 3, lessons 3, quiz_results 1, practice_attempts 45, password_reset_tokens 6.

**Tests (real results)**
- New `tests/test_profile_api.py` (7 tests):
  - login required;
  - a new account shows its own details and placeholders, and no secrets;
  - updates persist, change only the sent fields, and survive a new login;
  - 14 invalid or protected inputs are rejected without changing anything;
  - picture upload / replace / remove, with bad files rejected;
  - two users cannot see or change each other, and the old user routes are locked;
  - password change needs the current password and ends old sessions.
- **Full backend suite: 218 passed. Frontend build OK.**
- Browser test on an isolated SQLite backend with two throwaway accounts:
  - signed in through the real login form; Profile showed exactly that account's name and email;
  - the edit form blocked a blank name and a bad phone, then saved a new name, phone, Telugu and a picture; the header, picture and app language updated;
  - all of it survived a page refresh;
  - changed to Hindi; logged out (language reset to English); signed in again through the form; the correct profile loaded with Hindi applied;
  - the second account saw only its own empty fields (placeholders, initials, English); user 1's record returned 403; sending `id` / `email` returned 422;
  - Change Password: a wrong current password and mismatched new passwords showed messages; a real change signed out to the login page with a notice and the email pre-filled; the old session and old password are rejected and the new one works;
  - no horizontal overflow at 375 px (including the modal), 768 px or desktop.
- Live backend (8000) restarted. Profile routes require login, and sign-in still reads `users` with RLS on.

**Not done / limitations**
- The reference screenshot mentioned in the request was not attached, so the existing profile card served as the layout reference.
- The existing `PUT /api/auth/profile` can still change the sign-in email directly, without verification (the new page does not use or offer it).
- RLS was switched on only for `users` and `user_avatars`; the other user-data tables are as before.
- Supabase's `anon` / `authenticated` roles still hold TRUNCATE, REFERENCES and TRIGGER grants on the public tables (TRUNCATE is not covered by RLS).
- Checking the page in the owner's real account is still to do: the owner signs in themself at localhost:3001.

## 2026-12-19 ~11:30 — Remaining database gaps locked (email change, RLS, public API grants)

Resolves the three "Not done" items of the profile entry above.
- **Sign-in email can no longer be changed without verification.** `PUT /api/auth/profile` (`auth_service.update_profile`) now answers 422 "The sign-in email cannot be changed yet: SANKETIKA cannot verify a new email address." Sending your current address is still accepted. A request that combines an email change with a name or password change saves nothing. (A stolen session could otherwise take an account over: switch the email, then use "Forgot password".)
- **Alembic `0005_lock_public_roles`** (PostgreSQL only; permissions only, no data):
  - Row Level Security enabled on all 10 public tables (alembic_version, conversation_history, learning_progress, lessons, password_reset_tokens, practice_attempts, quiz_answers, quiz_results, users, user_avatars). No policies, so Supabase's public API roles see nothing.
  - `REVOKE ALL` on public tables from `anon` and `authenticated`. They held TRUNCATE, REFERENCES, TRIGGER and MAINTAIN, 60 grants in total; TRUNCATE is not covered by RLS. Now 0.
  - The default privileges of `postgres` in schema public no longer grant those roles anything on future tables.
  - `service_role` and the backend's `postgres` role are untouched. The backend has BYPASSRLS and works as before.
- **Checks**
  - SQLite dry run (no-op there, up/down/up).
  - Rehearsal on the live database inside a transaction that was rolled back: RLS 2 → 10 of 10 tables, grants 60 → 0, the backend could still read all users, and the downgrade restored the exact original state.
  - Applied live. The user-row fingerprint and all row counts were identical before and after (users 6, conversation_history 133, learning_progress 3, lessons 3, quiz_results 1, practice_attempts 45, password_reset_tokens 6).
  - Live backend restarted: the catalog loads; sign-in reads `users` (wrong password → 401); a write by the backend role works with RLS on (tested in a rolled-back transaction, 0 rows left).
- **Tests:** `test_profile_api.py` +2. One covers the email change being refused (alone or combined, and the same address allowed). The other fails if a model table has no migration that enables RLS, so new tables cannot silently skip it. **Full suite: 220 passed.**
- **For future work:** a new table's migration must `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` (the test above enforces it). If SANKETIKA ever uses the Supabase client, anon key or PostgREST, it will need explicit grants and RLS policies for those tables.

## 2026-12-19 ~11:00 — Email verification (Profile → Account & security)

**Important finding:** SANKETIKA does not use Supabase Auth. Supabase's `auth.users` table has 0 rows, and none of the 6 app accounts exist there. `frontend/src/services/supabaseClient.js` is never imported anywhere. Sign-in is the app's own (users table + JWT). Supabase Auth verification emails therefore cannot work for these accounts without moving every account into Supabase Auth. Instead, verification is built on the sign-in the app really uses, sending through the app's existing SMTP email service (the same one password reset uses).

**How it works**
- **Account & security → "Email verified" row:**
  - shows **Not verified** with **Send Verification Email**; after the first email the button says **Resend Verification Email**;
  - once a link is opened, the row shows **Verified** (with the date) and the button disappears.
  - The page shows when the link was sent and when it expires. It re-checks the server when you come back to the tab, and has an "I opened the link — check again" button.
  - The button's countdown shows the 60-second resend cooldown.
- **Email:** sent only to the signed-in account's registered address (taken from the token, never from the request). It has a button and a plain link to `/verify-email?token=…` and says it expires in 60 minutes (`EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES`).
- **New page `/verify-email`**, in the same glass style as the reset-password page:
  - it sends the token once to the server and shows Verified / Already verified, or a clear error: expired, replaced by a newer link, invalid, missing code, too many attempts;
  - "Send a New Link" goes to Profile;
  - it works signed in (Go to My Profile, after reading the account back from the server) or signed out (Log In), so the link can be opened in another browser.
- **Rules (server):**
  - an address is marked verified **only** by opening a valid, unused, unexpired link; sending an email never marks anything;
  - only the SHA-256 hash of a token is stored; each link is single-use (atomic claim); a new link replaces all older ones;
  - limits: 60 s between sends and 5 per hour per account; 20 link attempts per minute per IP;
  - a failed send (SMTP not configured or unreachable) is reported, deletes the unsent link and does not start the cooldown;
  - the link opens the same local address the request came from (http://localhost / 127.0.0.1 only), otherwise the configured FRONTEND_URL, so a request cannot make the server email a link to another site.
  - The sign-in email still cannot be changed (blocked earlier today), so a verified address cannot be swapped afterwards.
- **APIs:**
  - `GET /api/v1/email-verification/status` and `POST /api/v1/email-verification/send` (sign-in required);
  - `POST /api/v1/email-verification/confirm {token}` (no sign-in);
  - `GET /api/v1/profile` and `/api/auth/me` now carry `email_verified_at`.
- **Files:**
  - backend: `app/models/email_verification.py`, `app/services/email_verification_service.py`, `app/api/email_verification.py`, `alembic/versions/0006_email_verification.py`, `tests/test_email_verification.py`; changed: `models/user.py`, `models/__init__.py`, `api/__init__.py`, `api/profile.py`, `schemas/profile.py`, `schemas/auth.py`, `core/config.py`, `services/email_service.py` (verification email; the SMTP sending code is shared with password reset, behaviour unchanged);
  - frontend: `pages/VerifyEmailPage.jsx`; changed: `pages/ProfilePage.jsx`, `services/profileApi.js`, `App.jsx`.

**Database:** alembic `0006_email_verification`
- adds nullable `users.email_verified_at` and the `email_verification_tokens` table, with RLS on and no public-role grants;
- dry run on SQLite (up, down, up), then applied live;
- live user fingerprint and all row counts identical before and after; 0 accounts are marked verified (nobody has opened a link yet).

**Tests (real results)**
- `tests/test_email_verification.py`: 7 tests using a real SMTP conversation with a local trap server:
  - routes need sign-in (except confirm);
  - send → email to the registered address → still unverified → link verifies → profile and /me show it → link reuse says already verified → send refused;
  - cooldown and Retry-After, an old link refused after resend, the hourly limit;
  - expired, tampered, short, long and extra-field tokens verify nothing;
  - SMTP not configured or unreachable → 503, no usable link, no cooldown;
  - link address cannot be steered by the Origin header;
  - a link verifies only its own account, even when opened while signed in as someone else.
- **Full backend suite: 227 passed. Frontend build OK.**
- Browser test on an isolated SQLite backend with real SMTP to a local mail catcher (no real mail sent), 3 throwaway accounts:
  - signed in through the form; Profile showed Not verified; Send → the email arrived at the registered address with the link, and the profile stayed Not verified with the countdown;
  - resent → a second, different link; the first link said "replaced", the second said "Email verified";
  - the other tab switched to Verified on focus and stayed Verified after reload;
  - account B: an expired link was refused and the profile said the last link was no longer valid; "check again" said not verified yet; resend, log out, then opening the link signed out verified it, and after signing in again the profile showed Verified;
  - invalid and missing-code links showed errors;
  - account C with the mail server stopped: "Could not deliver…", still Not verified, button usable again at once;
  - no page overflow at a 414 px wide pane (two narrow-screen overflows in the profile cards were fixed along the way).
- Test servers stopped, test database and mail deleted.
- Live backend restarted: the routes answer 401 without sign-in, a bad token gives 400, `/verify-email` is served, and the key scan is clean.

**Not done / to know**
- Not yet tried with the owner's real account and real mailbox; that would send a real email through the configured SMTP account.
- Links point at `http://localhost:3001` when sent from this computer, so they open only on this computer. To open links on a phone, set FRONTEND_URL to an address the phone can reach.

## 2026-12-19 ~11:45 — Verification links on a phone (localhost redirect fixed)

- **Cause:**
  - The link code preferred the requesting browser's `http://localhost:3001` over `FRONTEND_URL`, so a link sent from the laptop opened localhost, which fails on a phone (ERR_CONNECTION_REFUSED).
  - Separately, `FRONTEND_URL` in backend/.env holds `http://192.168.0.4:3001`, an old address; the laptop is now `10.104.4.91` on "AUS CAMPUS".
  - Supabase Auth is not used, so no Supabase Site URL or redirect setting is involved.
- **Fix** (`email_verification_service.link_base`):
  - `FRONTEND_URL` wins whenever it is a valid http(s) address: a LAN address for phone testing, or `https://your-domain` in production; only scheme and host are used. An invalid value is ignored with a warning.
  - Without it, a localhost request gets localhost links; any other request gets `FRONTEND_BASE_URL`, so a request still cannot steer links to another site.
  - The send response now carries `link_opens_at` and `link_local_only`. The Profile page says which address the link opens, and shows an amber warning when that address works only on this computer.
  - Password-reset links already used `FRONTEND_URL`.
- **Tests:** the link-address test was rewritten:
  - FRONTEND_URL as a LAN address beats a localhost origin;
  - an https domain with a path is reduced to the domain;
  - unset → localhost origin, or the default for foreign origins;
  - an invalid value is ignored.
  - **227 passed; frontend build OK.** The live backend was restarted.
  - From the laptop, `http://10.104.4.91:3001/verify-email` loads and the API answers through that address.
- **Still needed:**
  - the owner sets `FRONTEND_URL=http://10.104.4.91:3001` (or the current Wi-Fi address) in backend/.env, the backend is restarted, then Resend, then the link is opened on a phone on the same Wi-Fi;
  - campus Wi-Fi may block device-to-device traffic (use a phone hotspot);
  - Windows Firewall is off on all profiles (reported, not changed);
  - production builds without `VITE_API_URL` call `http://127.0.0.1:8000` (needs fixing before an HTTPS deployment).

## 2026-12-19 ~12:00 — Universal Communication Translator (English, Telugu, Hindi)

**Engine decision:**
- The owner asked for Google Cloud Translation (it supports en, te and hi), or the best working alternative.
- Google Cloud Translation is built in but **not active**: the project has no Google Cloud key (the Gemini key does not give access). It switches on as soon as `GOOGLE_TRANSLATE_API_KEY` is set in backend/.env.
- Until then **Gemini** (the existing key, through Mitra's Gemini client and its backup models) translates.
- `TRANSLATION_ENGINE=auto` tries Google first and falls back to Gemini, and each result says which engine produced it.
- No dictionary or canned translations are used anywhere.

**Built**
- **Page `/translator`** ("Universal Translator" in the sidebar under Core Workspace). Same theme as the Dashboard and Profile: purple glass header, white cards with purple accents, sidebar and header unchanged.
  - **Text & voice tab:**
    - From (detect language / English / Telugu / Hindi), swap, To;
    - text box (2,000 characters) and Translate (Ctrl+Enter);
    - **Speak**: microphone → Whisper → translation;
    - the result shows the detected or heard language, the speech-recognition confidence and the engine;
    - copy, and read aloud.
  - **Two-person conversation tab:** Person A and Person B each choose their language and type or speak. Each turn is translated into the other person's language, shown as chat bubbles (A on the left, B on the right), and saved under one conversation id. "New conversation" starts a fresh one.
  - **"Speak translations aloud" switch:** with it on, every translation is spoken automatically (voice-to-voice).
  - **Conversation history** (saved for the signed-in account only): copy, replay, delete one, and clear all (asks for confirmation).
  - **Honest status notices:** which engines are active; when no engine or no speech recognition is available; when the microphone is blocked (it needs https or localhost); when the device has no Telugu or Hindi voice.
- **Backend:**
  - `app/services/translation_service.py`:
    - engines (Google v2 REST with the key in the X-Goog-Api-Key header; Gemini with a strict "translate the meaning, never transliterate" prompt and a JSON answer);
    - text language detection by script (Telugu / Devanagari / Latin);
    - checks that reject empty answers and answers in the wrong script.
  - `app/api/translator.py`: `GET /api/v1/translator/capabilities`, `POST /translate`, `POST /speech`, `GET` and `DELETE /history`, `DELETE /history/{id}`. Every route needs sign-in and works only on your own entries; there is a limit of 30 translations per minute per user.
  - `speech_service.run_whisper_inference` gains `allowed_languages`: auto-detection picks the most likely of en/te/hi using Whisper's own language identification. Without the option it behaves as before, so the Hub is unchanged.
  - The translator does not write into the Hub's conversation_history.
  - New settings in `core/config.py`, all optional: `GOOGLE_TRANSLATE_API_KEY`, `TRANSLATION_ENGINE`, `TRANSLATION_TIMEOUT_SECONDS`. These are also listed in `.env.example`.
- **Database:** alembic `0007_translation_history`, a new table only (no audio stored), with RLS on and no public-role grants. Dry run on SQLite (up, down, up), then applied live: user fingerprint and all counts identical, 0 rows.

**Real checks**
- **Gemini translations** (real calls), all correct in meaning:
  - en→te, en→hi, te→en ×3, hi→en ×2, hi→te, te→hi, plus a long en→te sentence.
  - The first te→en attempt came back **romanised** ("Naaku neellu kaavali"), not translated. The prompt was fixed; the retest gives "I want water". Romanised output cannot be caught by the script check, so the prompt matters.
- **Tests:**
  - `tests/test_translator_api.py`, 11 tests:
    - routes need sign-in;
    - detection and script checks;
    - no engine → error;
    - detect, save and engine label;
    - wrong-language and empty answers rejected (this found and fixed a gap: an answer of only spaces was accepted);
    - Google preferred, key only in the header, fallback to Gemini, and Google-only mode reports the error without the key;
    - validation and user isolation;
    - the rate limit;
    - real Whisper on a real synthesized English recording (detected as en among en/te/hi, saved as a conversation turn, nothing written to the Hub history);
    - speech errors;
    - the capabilities report.
  - Engines are replaced only at the boundary in these tests. **Full suite: 238 passed. Frontend build OK.**
- **Browser test** on an isolated SQLite backend with real Gemini and a throwaway account:
  - signed in; the sidebar item is active and the header reads "Universal Translator";
  - an English sentence → correct Telugu, "Detected English · Gemini (gemini-3.5-flash-lite)", saved to history;
  - swap → back to the same English; auto-detected Telugu → correct Hindi;
  - Hindi read-aloud says the device has no Hindi voice; English read-aloud speaks;
  - a real recording of an English sentence → Whisper transcript (86%, detected en) → correct Telugu in 3.2 s;
  - two-person mode: English→Hindi and Hindi→English turns correct, with A left and B right;
  - history kept after reload; copy (with a real click), delete one, and clear all with confirmation all work;
  - no horizontal overflow at 414 px; the desktop layout was checked;
  - Dashboard, Hub, Mitra, Academy and Profile still load.
  - Test servers stopped and the test database deleted.
- **Live:** backend restarted; translator routes give 401 without sign-in; `/translator` is served; the Hub speech status still answers. No API key value is in the frontend source or the build.

**Not verified / limits**
- **Telugu and Hindi speech recognition is not verified with real voices:** there are no real te/hi recordings. Whisper `base` is weak for Telugu; `small` (about 460 MB download) would be noticeably better.
- **Telugu and Hindi read-aloud** works only where the device has those voices (often Microsoft Edge on Windows, or Chrome on Android). This computer's browser pane and the server have English voices only.
- **The phone microphone** needs https; the LAN address is http, so on the phone only typing and listening work.
- **Text detection is by script:** romanised Telugu or Hindi is treated as English (choose the language by hand).
- Gemini uses the owner's quota and sends the text to Google. The `google.generativeai` library is deprecated (it still works).

## 2026-12-19 ~17:40 — Translator: Telugu and Hindi read-aloud (server voices) + Whisper small

**Problem:** English→Telugu showed "This device has no Telugu voice". The page only used the browser's own voices, and most desktop browsers have no Telugu voice (Chrome on Windows has Hindi but not Telugu; this computer has three English voices). The server's existing voice (pyttsx3) is English-only and ignores the language it is asked for.

**Fix**
- **Server voices:** Meta **MMS-TTS** (`facebook/mms-tts-tel`, `facebook/mms-tts-hin`, about 145 MB each).
  - Runs offline through the existing transformers + torch install: no API key, and the text never leaves the computer.
  - Stored in `backend/models/tts/`, downloaded once from Hugging Face. The app never downloads them itself.
  - **Licence: CC-BY-NC-4.0 (non-commercial use only).**
- `app/services/tts_service.py`:
  - numbers become Telugu/Hindi words, because the voices silently skipped digits ("5 बजे" lost the 5). This uses Indian numbering (వెయ్యి / లక్ష / కోటి, हज़ार / लाख / करोड़), and ₹, %, times like 10:30 and digit-by-digit codes are handled. `num2words` was tried and rejected: its Telugu gave "ఒకటి వంద" for 100;
  - sentence and clause pauses;
  - a lone word is read together with the next piece, because "सुप्रभात।" spoken alone was heard as "चुप रह";
  - speaking rate 0.9 (made "డాక్టర్" clear);
  - characters a voice cannot say are reported, never hidden;
  - an LRU cache, so replays are identical and instant.
- `POST /api/v1/translator/tts` (sign-in required, 60 per minute): te/hi use MMS-TTS; en uses the existing server voice; any other case is refused with 503 voice_missing, never read by another language's voice. `/capabilities` lists the installed voices.
- **Frontend:**
  - new `src/services/voiceMatch.js`: a voice counts only by its own language tag (te-IN, te_IN, te, tel-IND …), never by name and never as a stand-in;
  - `useVoices` waits properly for the voice list (voiceschanged, polling up to 5 s, a `ready` flag);
  - `useSpeaker`: the device voice for that language → if there is none, or it fails or does not start within 5 s → the server voice → otherwise an accurate message;
  - stale requests never play; stop and replay work; voice-to-voice (auto-speak) uses the same path;
  - the "no voice" notice appears only when neither the device nor the server has the voice.
- **Settings** (optional): `TTS_MODEL_DIR`, `TTS_SPEAKING_RATE`, `TRANSLATOR_WHISPER_MODEL_SIZE`, `WHISPER_MODEL_DIR`. They are listed in `.env.example`.
- **Whisper small** (484 MB, SHA-256 checked by Whisper's own downloader) is in `backend/models/whisper/small.pt`. The translator's speech input loads it on first use; the Hub keeps `base`.

**Verified**
- Real audio, judged by a **blind listener**: Gemini transcribed the WAV without being told the text.
  - **Telugu:** "నాకు నీళ్ళు కావాలి", "నమస్కారం. మీ పేరు ఏమిటి?", "…ఐదు గంటలకు… రెండు వందల యాభై రూపాయలు" (from "5" and "₹250") and "పది ముప్పై" (from 10:30) came back word for word. The long sentence was at 2–8% error (spelling variants; the English loanword "డాక్టర్" is sometimes misheard).
  - **Hindi:** 0–4% on most sentences ("₹1,250" → "एक हज़ार दो सौ पचास रुपये" exact). English loanwords ("स्टैंड", "ट्रेन") are sometimes misheard.
  - Whisper could not judge Telugu: it loops or outputs garbage even on clean Telugu audio.
- **Browser** (isolated test copy on SQLite, throwaway account, real Gemini):
  - en→te Speak played the server's Telugu audio start to finish (8.17 s); its bytes are identical to the server's audio that the blind listener heard at 2% error;
  - en→hi played (7.21 s); stop mid-way, then replay from the cache with no new request;
  - te→en used the device's English voice, sentence by sentence;
  - auto-speak en→te played automatically; a two-person turn en→hi was auto-spoken;
  - a forced server error gave "The Telugu audio could not be played: …";
  - a server reporting no te/hi voice gave the accurate "No Telugu voice is available on this device or on the server…", with nothing read by an English voice.
- **Tests:**
  - `tests/test_translator_tts.py`: 11 tests with the real models — number words, preparation, validation, real audio in the right voice with speech energy and an identical cached replay, nothing-to-say → 422, missing voice refused (not substituted), capabilities, rate limit;
  - **frontend `npm test`** (Node's built-in runner, no new packages): 5 tests on voice matching (Edge, Chrome, old Android, three-letter tags, no substitution, sentence splitting);
  - production build OK.

**Open problem found while testing (not fixed here):** the translator's **Telugu speech input is not usable**. Whisper (both base and small) turned clean Telugu speech into nonsense ("PHP 판킼 it prapr pilen") after about 50 s, and the app then "translated" that nonsense. Hindi recognition works (6–8 s, correct meaning). Possible fixes need the owner's decision: reject transcripts in the wrong script; Gemini audio transcription for Telugu (sends the audio to Google; it was accurate in the tests above); or a Telugu-tuned speech model (about a 1 GB download).

## 2026-12-19 ~18:30 — Translator: Telugu speech input through Gemini

**Owner's decision:** "Use Gemini for Telugu". Whisper (base and small) turned Telugu speech into nonsense after about 50 s, and the app then translated the nonsense.

**How speech is handled now** (`POST /api/v1/translator/speech`):
1. **Which language:** the one the user chose. With "Detect language", Whisper only *identifies* the language among en/te/hi; that identification is reliable for Telugu (0.68–0.99 on Telugu audio).
2. **Telugu** (`TRANSLATOR_GEMINI_SPEECH_LANGUAGES=te`):
   - the recording is converted to 16 kHz mono WAV and **sent to Google Gemini** (the existing key, with Mitra's fallback models and time budget);
   - Gemini is told to transcribe word for word in Telugu script, never translate, and answer with JSON `{language, transcript}`;
   - if it reports Hindi or English instead, that language is used;
   - Whisper never transcribes Telugu.
3. **English and Hindi:** Whisper (small), as before. The Hub is unchanged (Whisper base, no Gemini).
4. **Nothing in the wrong script is ever translated:** a Gemini or Whisper transcript that is not mostly in its language's script → 422 `unclear_speech`; no intelligible speech → 422 `no_speech`. Other answers: quota → 429; Gemini missing → 503 `speech_engine_missing` ("type the message instead").
5. **Shown to the user:** the badge reads "Speech: Whisper (small) · Telugu: Gemini", and its tooltip says Telugu recordings are sent to Google Gemini. Results say "Heard as Telugu by Gemini (model)". `/capabilities` reports `speech_recognition.engines` and `sent_to_google`.
6. No database change: the speech engine is in the response only, not in the history.

**Verified with real Gemini** (isolated SQLite test backend; Telugu recordings made with the offline Telugu voice and converted to WebM/Opus like a browser recording):

| Recording | Heard | Translation | Time |
|---|---|---|---|
| "నమస్కారం. నాకు జ్వరం వచ్చింది, దయచేసి డాక్టర్‌ని పిలవండి." (auto) | exact | "Hello, I have a fever. Please call a doctor." | 12.8 s (first call) |
| Same with background noise added | exact | correct | 4.7 s |
| "రైల్వే స్టేషన్ ఎక్కడ ఉంది? నేను హైదరాబాద్ వెళ్ళాలి." → Hindi | exact | "रेलवे स्टेशन कहाँ है? मुझे हैदराबाद जाना है।" | 6.1 s |
| "ఈ రోజు సాయంత్రం 6 గంటలకు…" (Telugu chosen) | **"ఆరు" (6) heard as "ఆ"** | "This evening at that hour…" | 3.9 s |
| 3 s of silence | rejected: no speech | none | 0.1 s |
| Hindi "मुझे पानी चाहिए" (auto) | Whisper: "मुजे पानी चाहीए" | "I want water" | 4.8 s |

**Tests:** new `tests/test_translator_telugu_speech.py`, 9 tests:
- chosen Telugu goes to Gemini, never Whisper, with a real 16 kHz WAV sent;
- auto mode detects Telugu with the real Whisper model on real Telugu audio;
- a wrong-script, empty or non-JSON answer is never translated;
- another language heard is reported as that language;
- quota, timeout and missing Gemini are handled;
- Whisper nonsense is refused;
- the capabilities report.

The Gemini boundary is replaced in tests. **Full suite: 257 passed.** Frontend tests 5/5; build OK.

**Not verified:** a real human Telugu voice through a real microphone. The test recordings are synthetic, and the browser pane here has no microphone; the phone's microphone needs https.

## Universal Translator: speech latency and read-aloud player (2026-12-20)

### Root causes found
- **Speaker "no sound" / "plays only after toggling" / clicks interfering:** while the server made Telugu/Hindi audio
  (5-10 s, more on first use) the button already showed a mute icon labelled "Stop speaking". People clicked it again,
  which cancelled the pending audio, so nothing played; the next click hit the cached audio and played at once. The
  whole text was synthesised before any sound, and one icon stood for speak, stop and mute.
- **Slow speech-to-translation:** the page waited for one request that did conversion + language id + transcription +
  translation before showing anything; FFmpeg ran 2-3 times per recording; language id loaded Whisper small (2.2 s vs
  0.6 s for the already-loaded base, same 10/10 accuracy on the test clips); Telugu uploaded a 196 KB WAV to Gemini
  (3.9 s median vs 1.3 s for 16 KB Ogg/Opus, same transcript); the first Gemini call of a process took 19.8 s
  (connection set-up) and the first request loaded models lazily (27.7 s cold).
- **Slow Hindi:** Whisper small itself (7-13 s for a 3-7 s clip on this laptop, CPU only). Whisper decoding has no
  length limit: one Hindi clip looped for 70 s. Fewer temperature retries and a Devanagari prompt were measured and
  rejected (they made other clips loop). Memory is very tight (two backends + other apps: WinError 1455 seen).

### Changes
- `backend/app/services/translator_speech.py` (new): one FFmpeg run per recording -> 16 kHz samples for Whisper + Ogg/Opus
  for Gemini; silence / too short / unreadable refused before any engine; language id on the loaded base model; capped
  Whisper decode; loop detection; background warm-up (language id, MMS voices, Gemini connection; `TRANSLATOR_WARMUP`).
- `POST /api/v1/translator/speech/transcribe` (new): transcript + language + per-stage timings; the page shows it at once
  and then calls `/translate` (`input_type: "speech"`). `/speech` kept, rebuilt on the same pipeline. Gemini speech
  attempts limited to `TRANSLATOR_SPEECH_TIMEOUT_SECONDS` / `TRANSLATOR_SPEECH_BUDGET_SECONDS`. A failed Whisper small
  load is retried after 60 s instead of falling back to base for good.
- `frontend/src/services/ttsPlayer.js` (new): one read-aloud session at a time; states idle / loading / playing / paused /
  ended / stopped / error; device voice for the language, else the server voice for that language (never another
  language's voice); server audio sentence by sentence with the next sentence prefetched; real pause/resume of server
  audio; speed 0.75x / 1x / 1.25x; stale work dropped by session token and AbortController.
- `frontend/src/components/translator/AudioControl.jsx` (new): Listen / Preparing audio / Playing (sound wave, click
  pauses) / Resume / Listen again / Retry + Stop + speed. Used for the translation, conversation turns and history.
- `TranslatorPage.jsx`: transcript shown as soon as it is recognised, translation when ready, auto-play only when
  "Speak translations aloud" is on (Listen always works); a new recording, a language change or an edit cancels the run
  in progress and stops its audio; recording stops any reading aloud first.

### Measured (same laptop; interleaved old/new runs in one process, real Whisper + Gemini, median of 3)
| Recording | Before: first text visible | After: transcript | After: translation |
|---|---|---|---|
| Telugu, chosen | 7.25 s | 3.99 s | 6.57 s |
| Telugu, detected | 11.08 s | 5.49 s | 8.41 s |
| Hindi, chosen | 13.73 s | 10.78 s | 13.82 s (no gain: Whisper small) |
| English, detected | 11.79 s | 7.22 s | 10.75 s |

Read-aloud, time to first sound (one uncached run): Telugu 12.5 s -> 2.2 s, Hindi 8.2 s -> 1.7 s; replay from cache < 1 ms.
In the browser (isolated copy): first Telugu sound 2.6 s after Listen, Hindi 2.4 s, English device voice 0.4 s.
Note: during this work the laptop ran about 2x slower than when the baseline was taken (bare Whisper: 2.6 s -> 5.3 s
on the same clip), so only the interleaved figures above compare like with like.

Measured alternative (not enabled): Gemini on the same Hindi clips took 0.8-2.4 s warm and was far more accurate
("मेरी ट्रेन पाँच बजे है..." vs Whisper's "मेरी के अईन पार्च बजे है..."). Enable with
`TRANSLATOR_GEMINI_SPEECH_LANGUAGES=te,hi` (Hindi recordings are then sent to Google).

### Tests
Backend 273 passed (new: `tests/test_translator_speech_pipeline.py`, 15). Frontend 20 passed (new:
`tests/ttsPlayer.test.mjs`, 15). Production build OK.
