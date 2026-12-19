# SANKETIKA — Physical webcam test procedure (Chrome)

**Status: NOT YET PERFORMED on the fixed build.** Everything below marked "automated" or "synthetic" was run by Claude with recorded landmark data or still photos, never with a live camera and hand. Do not say "webcam validated" until the **Actual** and **Pass/Fail** columns below are filled in by you.

Use Chrome on the demo laptop, same lighting and camera as the demo, hand 40-70 cm from the camera, plain background if possible. App: `http://localhost:3000` (both servers are already running; the backend takes ~40 s to start after a restart). Open DevTools (`F12`) and keep **Console** and **Network** visible.

## Modes (new: pick one before testing; the buttons sit left of *Start Recognition*)
| Mode | Answers only with | Behaviour |
|---|---|---|
| **Colour / Season** (default) | the 17 INCLUDE words (Black ... Yellow) | trained GRU; needs a *moving, mostly two-handed* sign (see limits); a hand simply held up is rejected |
| **Built-in words** | Hello, Namaste, Help, Doctor, Water, Thank You ... | rule-based, **unverified on real hands**; only accepted while the hand is held still for ~1 s |
| **Letter / Digit** | A-Z, 1-10 | ISLAN model on your browser landmarks; word/colour labels are impossible in this mode; a letter needs 3 identical answers in a row |

## Tests
Fill **Actual** with what you saw and mark PASS/FAIL. A FAIL is useful; please do not retry until it passes.

| # | Test | How | Expected | Actual | Pass/Fail |
|---|---|---|---|---|---|
| 1 | Start camera | *Turn Camera On*, Allow | Video, no red banner; `typeof window.Hands` -> `"function"` | | |
| 2 | One hand | Show one open hand | Green skeleton, badge **1 Hand Active**; Network: `predict-sequence` calls return **200** (not 500) in well under 1 s | | |
| 3 | Letter / Digit mode | Choose **Letter / Digit**, *Start Recognition*; hold A, B, L, V, then 1, 2, 5 (1-2 s each) | Correct letter/digit appears after ~0.5 s hold; **never** a colour or Hello-type word | | |
| 4 | Letter/Digit, bad input | Same mode: wave, or show a sign that is not a letter | "Sign not recognized as a letter or digit"; no letter shown | | |
| 5 | Colour / Season mode | Choose **Colour / Season**; sign Red, Blue, Winter, Summer with both hands, ~2 s each | Right word after the movement; no word appears for a still hand | | |
| 6 | Held-up hand rejected | Colour mode: hold one open hand still for 10 s | **No word** (status "Sign not recognized"); in particular no "Brown" | | |
| 7 | Built-in words | Choose **Built-in words**; hold an open palm still ~1.5 s; then Namaste, Help, Water | Word appears only while held still; waving the hand shows no word. Rule-based: some may fail, record which | | |
| 8 | Both hands | Show two hands | Badge **2 Hands (128-D)**; left/right overlay labels match your real left/right; toggle the mirror button: labels must NOT swap | | |
| 9 | One hand drops out | Two hands, then lower one for ~1 s, raise again | No crash/500; no invented sign while hands are missing | | |
| 10 | Sequence mode | Colour mode, *Start Recognition*, sign two colours with a pause between, then *Send Sentence* | Gloss list shows the words actually recognised; **sentence translation is only the 27 hand-written rules, not a trained sentence model** | | |
| 11 | Unknown sign rejected | In each mode: make a random shape | No word/letter shown | | |
| 12 | Error handling | Stop the backend only if you wish to test: a red message appears and the last word is cleared | No stale word | | |
| 13 | Network panel | Watch `predict-sequence` / `predict-alphabet` during a session | All 200; no multi-second waits | | |
| 14 | Snapshot buttons | *Capture Snapshot* (built-in pose check) and *Letter / Digit* (image) | Built-in word / letter, or a clear "not recognized" | | |
| 15 | Speech to text | *Record Voice*, say a sentence | Text appears (Chrome recogniser, needs internet) | | |

## What Claude already measured (recorded data, NOT a live camera)
| Check | Result |
|---|---|
| Colour model, both hands, 48 held-out clips, **before** gates | 36 correct, 6 wrong, 6 no word (75%); not signer-independent |
| Same, right hand only / left hand only / slots swapped | 22 / 6 / 0 correct: the model **needs both hands** and the correct slots |
| Colour model, hand held still (ISLAN letter photos), **before** gates | 64% produced a colour word (40% of those "Brown") |
| Colour model with the new gates (window 15, both hands >= 50%, motion >= 0.012) | false words 13% (jittered held hand); correct first word on the 48 clips drops to 20 (3 wrong, 25 none). **Trade-off: fewer false words, fewer true words** |
| Built-in engine on the 272 real colour clips, before hold gate | 87% of clips emitted a built-in word (all false) |
| Built-in engine with hold-still gate (8 frames, motion <= 0.01) | 1% of clips; a held open palm still gives Hello unless landmark jitter exceeds ~0.004 |
| MediaPipe-JS handedness vs server/training slot | Opposite on 32/32 single-label photos; the app now always swaps (it used to swap only when Mirror was on) |

## Limits to say out loud
* The colour/season model has no "not a colour" class. The gates reduce false words but cannot guarantee zero.
* One-handed colour signs are rejected by the both-hands gate (the model was trained on mostly two-handed clips); accuracy with one hand was already much lower (22/48).
* Built-in word recall on real hands is unmeasured; they are labelled rule-based.
* All thresholds were tuned on recorded data with simulated jitter, not on your webcam.
* There is no sentence-recognition model; "continuous sentence" = recognised words + 27 fixed rules.
* The hand tracker comes from `cdn.jsdelivr.net`; with no internet only the snapshot buttons work.

## What to send back
Copy the table with your Actual and Pass/Fail columns (or a photo), plus any red Console lines.
