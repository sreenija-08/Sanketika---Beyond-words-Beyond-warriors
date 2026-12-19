# SANKETIKA — Hackathon demo guide (18 Dec 2026)

Everything below was checked on 2026-12-16 unless marked **UNVERIFIED**. Use Chrome. No real passwords, tokens or keys are written in this file; never put them here.
Facts about data and models: `DATASET_STATUS.md`. Physical-webcam test: `WEBCAM_TEST_PROCEDURE.md` (**not yet performed**).

## 1. Required configuration
| Item | Where | Notes |
|---|---|---|
| `backend\.env` | exists; never commit or paste | Holds the private `SECRET_KEY` (rotated 2026-12-16), `DEBUG=False`, the Supabase `DATABASE_URL`, and the Gemini key. `.env.example` is the template. |
| `APP_ENV` | set `APP_ENV=production` on the machine you present from | With a private key this changes nothing visible, but it makes the server refuse to start with a weak or default secret. |
| `ALLOWED_ORIGINS` | defaults allow `localhost` / `127.0.0.1` on ports 3000, 5173, 8080 | Add the real origin only if the frontend is served from another address. |
| Python | `backend\.venv312` | Run commands with its `python.exe`. |
| Frontend | `npm --prefix E:\sanketika\frontend run dev` | Port 3000. For a built copy: `npm run build` then serve `frontend\dist`. |

## 2. Start-up (15 minutes before)
1. Backend with Supabase:
   ```powershell
   E:\sanketika\backend\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir E:\sanketika\backend
   ```
   (The old `start_backend.bat` also works but binds to every network interface with auto-reload; prefer the command above.)
   Wait about 40 seconds until the window says the application started (it loads the models and Whisper); opening the frontend earlier shows a server error from the dev proxy.
2. Frontend:
   ```powershell
   npm --prefix E:\sanketika\frontend run dev
   ```
3. Open `http://127.0.0.1:8000/health`. `"database_connected": true` means the database is reachable. If false, use backup A now.
4. Open `http://localhost:3000`, log in, open **Live Hub**, turn the camera on and wait ~1 minute so Chrome caches the hand-tracker files (cold start took ~14 s for one file on this laptop).
5. Allow the camera in Chrome (a person must click this).
6. Everyone who logged in before 2026-12-16 must log in again (the signing secret was rotated).
7. Record a 1–2 minute screen video of a clean run (see backup E).

## 3. Pre-demo checklist
- [ ] `/health` is healthy; no red errors in the backend window.
- [ ] You can log in with the account you will use (exists in the database you are running).
- [ ] Camera allowed; the hand skeleton follows your hand.
- [ ] *Letter / Digit* gives a letter for a clear hand.
- [ ] A colour word is recognised at least once in rehearsal.
- [ ] Sample gesture **Hello** works.
- [ ] **Record Voice** produces text (needs internet) or you know to type instead.
- [ ] Academy opens and a quiz saves.
- [ ] AI assistant answers (see the Gemini note in step 8).
- [ ] Laptop charged and plugged in, notifications off, browser zoom 100%.
- [ ] Screen recording saved on the laptop **and** a USB stick.

## 4. Test accounts
Use only throwaway local accounts. In offline mode (backup A) register a fresh account on the sign-up page, for example `demo@sanketika.ai` with a password you invent for the day. Do not reuse a real password, and do not put it in any file. Accounts created against Supabase stay there; do not create demo accounts on Supabase unless you are happy to keep them.

## 5. Demo flow (about 8–10 minutes)
| # | Step | What you do | What to say / expect |
|---|---|---|---|
| 1 | Welcome page | Open `/` | Two-way ISL communication and learning. Do not read out the README's old numbers (see section 7). |
| 2 | Register / log in | Sign in (or register first in offline mode) | JWT login; protected pages need it. |
| 3 | Dashboard | **Learning Analytics** page (`/analytics`) | Every number is computed from *your* saved data; a new account shows dashes and empty-state messages (it used to show invented figures; fixed). |
| 4 | Alphabet / digit | Live Hub → camera on → choose the **Letter / Digit** mode, Start Recognition, hold a letter ~1 s (or use the **Letter / Digit** snapshot button) | Letter appears after 3 identical answers; never a colour or built-in word. Say: ISLAN photos, **74% on signers never seen (6 signers)**; unsupported input shows "Sign not recognized"; M/N can be confused. |
| 5 | Colour / season | Choose the **Colour / Season** mode (default), **Start Recognition**, sign e.g. Red, Winter **with both hands and movement** | 17-word pilot model; a hand simply held up is rejected on purpose. Say: 85% on its 48 test clips, 75% first-word in the replay before the rejection gates (about 42% after: fewer false words, fewer true words), **not signer-independent**, needs both hands. |
| 6 | Built-in signs | Click the sample gestures Hello, Namaste, Doctor, Hospital, Water, Help, Yes, Thank You | Say they are **rule-based demo gestures** (synthetic hands), not a trained model. For live streaming of built-ins choose the **Built-in words** mode and hold the pose still ~1.5 s (rule-based, unverified on real hands). |
| 7 | Speech | Click **Record Voice** and speak; then **Speak** on a sign message | **Record Voice uses Chrome's built-in recogniser (audio goes to Google, so it needs internet and microphone permission).** The local Whisper service exists and was verified with synthetic audio, but the screen does not call it. Text-to-speech reads signs aloud. **A real microphone is UNVERIFIED.** If voice input fails the screen says so; type the message instead. |
| 8 | AI assistant | **Mitra** → ask "How do you sign HELP in an emergency?" | Answers come from a built-in knowledge base of 10 entries (retrieval verified). **Gemini has not been tested with your key (waiting for your approval).** If you prefer a guaranteed local answer, start the backend with the key blanked: `$env:GEMINI_API_KEY=''` before the uvicorn command. |
| 9 | Academy + progress | Flashcards, take a quiz, reopen the header badge and the Learning Analytics page | Quiz score is saved; badge and dashboard show your real counts. Flashcards are a fixed list, not tied to database lessons. |
| 10 | Logout and log in again | Profile → **Log Out** → log in | Progress is still there (stored per user). |

## 6. Backup plans
**A. Database trouble (Supabase down / `database_connected` false)** → offline mode on a local SQLite file; Supabase untouched:
```powershell
E:\sanketika\backend\.venv312\Scripts\python.exe E:\sanketika\backend\run_offline.py --reset
```
Register a new account; quizzes, practice, progress, speech and recognition all work. Accounts that exist only in Supabase are not there.

**B. No internet / CDN down.** Verified by code and a script, not a disconnected run:
- Live hand tracking needs `cdn.jsdelivr.net`; if it cannot load, **streaming recognition does not work** and the screen now says so. Still working: **Capture Snapshot**, **Letter / Digit** (server-side landmarks), sample gestures, text-to-speech, Academy, quizzes. **Record Voice does not work offline** (Chrome's recogniser needs internet); the typed message box does.
- Gemini needs internet; without it (or with the key blanked) the assistant answers from the local knowledge base.
- Protection: do the warm-up in start-up step 4 on the venue network.

**C. Model loading failure.** Tested through the real endpoint: if the word model file is missing, streaming falls back to the built-in rules and says so (`temporal_smoothed_static`). If the alphabet model is missing, *Letter / Digit* reports "model unavailable". Check `http://127.0.0.1:8000/api/sign-recognition/status` before going on stage.

**D. Camera trouble** → sample gestures, Academy, quiz, assistant, recorded video.

**E. Screen recording** → record a successful run beforehand (Windows: `Win+Alt+R`, or the Xbox Game Bar). Keep a copy on a USB stick. Play it if the live demo fails twice.

**F. Backend will not start** → check port 8000 is free; the window prints the cause; then backup A or E.

## 7. What NOT to claim
- **Not** "98% accuracy", "100% on-device", "60 FPS", "sub-120 ms", "18 MB offline model", "28/40 modules" or "14-day streak". Those are in `README.md`'s old text / the earlier prototype and were never measured here. (The README is corrected now; the pitch deck, preview PDFs and `index.html` prototype were **not** edited and may still contain them.)
- **Not** "signer-independent" for the word model; only the letter/digit 74% is leave-one-signer-out (6 signers).
- **Not** "validated on a webcam" until you complete `WEBCAM_TEST_PROCEDURE.md`.
- **Not** "ISLRTC certified" / "verified ISLRTC curriculum": no evidence of certification; the screens now say "ISL Curriculum" and "built-in knowledge base". The knowledge base attributes entries to ISLRTC and ministry guidelines but that attribution is **not independently verified**.
- **Not** continuous sentence translation. The app recognises isolated words one after another; the sentence decoder maps a few known 1–2 word gloss sequences (27 hand-written rules) to sentences. No model was trained on sentences.
- **Not** that demo videos exist: the "sign guide" window shows phrases only; no video files are bundled.
- **Not** that Gemini works until it has been tested with your approval.
- No Community or Admin screens exist in the app.

## 8. Known limitations
- Word vocabulary: 17 colour/season labels only. Known mistakes in the live replay: Blue↔Orange, Grey→Black, Pink→White, and 6 of 48 clips produced no word.
- Letter/digit needs a clear, well-lit hand; J and Z are motion letters recognised from a still image only; accuracy on a live webcam is unmeasured.
- Built-in signs fire false words on about 57% of hand frames of real colour/season clips; that is why they are off in streaming by default.
- Unauthenticated callers can still use `/api/ai-assistant/ask-ai` and `/generate-quiz` (this can spend Gemini quota on a public server). Not changed because it is a production-access decision; see `PROJECT_PROGRESS.md`.
