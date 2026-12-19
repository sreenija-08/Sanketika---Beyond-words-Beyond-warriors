# SANKETIKA — Dataset Status (authoritative)

Audit date: **2026-12-16**. This file is the single source of truth for dataset facts; `PROJECT_PROGRESS.md` and `README.md` point here.
Every statement below was read from a file on this machine or from the cited public page. Where something could not be verified it says so.

**Vocabulary used (they are not interchangeable):**
**Listed** = metadata only (file names, sizes, hashes read from an API). **Downloaded** = bytes were transferred and checked against the official hash.
**Extracted** = archive members were read. **Processed** = landmarks or features were computed. **Trained** = a model was fitted on them. **Evaluated** = a held-out score was measured.

## 1. Summary of the 11 datasets

| # | Dataset | Listed | Downloaded | Hash-verified | Extracted | Processed (landmarks) | Trained | Evaluated | Licence established |
|---|---|---|---|---|---|---|---|---|---|
| 1 | iSign / iSign Pose | yes | **no** | n/a | no | no | no | no | CC BY-NC-SA 4.0 (registry); **gated, approval not granted** |
| 2 | OpenHands INCLUDE (pose) | yes | **no** | n/a | no | no | no | no | CC BY 4.0 for the record; underlying INCLUDE terms apply |
| 3 | OpenHands Fingerspelling (Indian) | yes | **no** | n/a | no | no | no | no | CC BY 4.0 for the record; source-dataset terms **not traced** |
| 4 | **ISLAN** | yes | **yes (all 7 files)** | **yes, 7/7 SHA-256** | yes (in memory) | **yes, 350 images** | **yes** | **yes, leave-one-signer-out** | CC BY 4.0 (Mendeley metadata) |
| 5 | **INCLUDE original** | yes (46 files, 56.75 GB) | **partial: 3 of 46 shards (3.97 GB), on Kaggle only** | **yes** (size, MD5, SHA-256) | yes (on Kaggle, per clip) | **yes, 307 clips** | **yes (272 clean clips)** | **yes, official split (not signer-independent)** | CC BY 4.0 (Zenodo); one secondary source says NC-SA |
| 6 | ISL-CSLTR | yes (1 zip, 8.9 GB) | **no** | n/a | no | no | no | no | CC BY 4.0 (registry) |
| 7 | CISLR | **no (never in the registry)** | no | n/a | no | no | no | no | **Not established** (see 2.7) |
| 8 | FDMSE-ISL | **no (never in the registry)** | no | n/a | no | no | no | no | **Not established** (see 2.8) |
| 9 | ISH-NEWS | **only as ISL-Fingerspelling (candidate)** | no | n/a | no | no | no | no | CC BY-NC 4.0 (registry); unvetted |
| 10 | ISL alphabet datasets (others) | candidates only | no | n/a | no | no | no | no | unvetted |
| 11 | Mendeley multimodal ISL dataset | **no (not in the registry)** | no | n/a | no | no | no | no | **Not established** |

**Only two datasets have ever produced data used by the app: ISLAN (alphabet/digits) and a 3-shard pilot of INCLUDE (colours and seasons).** Nothing else was downloaded, processed or trained.

## 2. Per-dataset detail

### 2.1 iSign v1.1 / iSign Pose (Track C, continuous sentences)
- Source: Hugging Face `Exploration-Lab/iSign`, 228.1 GB (videos 57.9, poses 170.2). Registry licence CC BY-NC-SA 4.0.
- `cloud_datasets/reports/hf_access_report.json`: repo visible anonymously, **gated, approval required, no token configured**. Nothing downloaded.
- Pending: the owner must request access on Hugging Face (non-commercial licence), then a probe plan is needed (the pipeline has an iSign probe step 3A-4-iSign that was **not run**).
- Overlap warning: 407 of the 499 source videos of ISL-Fingerspelling also appear in iSign *(reported)*. A shared video must stay on one side of any split.

### 2.2 OpenHands INCLUDE (pose derivative of INCLUDE)
- Zenodo 6674324 contains nine OpenHands pose archives (`INCLUDE.zip` among them). Manifest read 2026-12-12; **no bytes downloaded**.
- It is the **same videos as INCLUDE** in a different form. It must never be counted as a second dataset or re-split independently.

### 2.3 OpenHands Fingerspelling
- Zenodo 6731224: seven country archives, `Indian.zip` is the relevant one. Manifest only; not downloaded.
- Whether items are letter sequences or single letters is unverified.

### 2.4 ISLAN (Track A, alphabet and digits) — used in the app
- Source: Mendeley `rc349j45m5`, CC BY 4.0. Downloaded to `E:\sanketika\data\islan\` (2.74 GB).
- **Verification redone today:** all 7 files match the official size and SHA-256 (3 zips, 4 CSVs). `LICENSE_ATTRIBUTION.txt` is stored with them.
- **Duplicates:** `Alphabets.zip` and `Numbers.zip` are byte-identical copies of the images in `Multi-Signers.zip` (matched by CRC32 and size), so only `Multi-Signers.zip` was read. This avoids counting the same photo up to three times.
- Content used: 351 images in the zip (the zip also holds 351 macOS `._*` metadata stubs, ignored); 350 matched an official CSV label (1 unmatched, `Signer_1/Number/61(1).jpg`); 346 had a detectable hand; 4 had none. 24 videos were skipped (not needed for a static-sign model).
- Labels: validated against `Dataset_ISLAN_MultiSigner.csv`. Renamed copies such as `X(1).jpg` are labelled only when no exact-name member exists.
- Landmarks: `data/islan/islan_landmarks.npz` (+ `islan_landmarks_report.json`), 36 classes (A–Z, 1–10), **6 signers**, 109 of 346 images show two hands.
- Model: RBF-SVM (Platt probabilities) on a 128-D two-hand feature after orientation normalisation. **74.2% ± 7.5 mean accuracy on a held-out signer** (per signer 61–83%; majority baseline 3.5%; without orientation fix 54.6%). Confidence ≥ 0.5 gives 73% coverage at 86.6% accuracy; ≥ 0.8 gives 31% coverage at 95.3%.
- Known weakness: M/N and similar-shaped letters are confused (a live test returned N for an M photo).
- Pending: more signers and webcam-quality images; the model was trained on photos, not webcam video.

### 2.5 INCLUDE original (Track B, isolated words) — pilot used in the app
- Source: Zenodo 4010759, 46 files, 56,751,823,082 bytes, CC BY 4.0. Hugging Face metadata `ai4bharat/INCLUDE` supplies labels and the official split.
- **Downloaded: 3 of 46 shards only** (`Seasons_1of1`, `Colours_1of2`, `Colours_2of2`; 3,973,065,818 bytes), on Kaggle only. They are not on this laptop and cannot be re-hashed here.
  - Gate B Run 1 and Run 2: each shard's size and MD5 equal Zenodo's; SHA-256 recorded; the Seasons SHA-256 is **identical in two independent downloads**. Reports: `cloud_datasets/stage3a3/3A-3_gateB_run2_result_report.md`.
- **Extracted and processed (3A-4, Kaggle):** verdict **3A-4 EXTRACTION PASS**, 15 of 15 checks. 307 of 307 clips produced MediaPipe landmarks, 0 failures. Output re-checked here: `landmarks.npz` shape `(307, 32, 2, 21, 3)`, 3,202,709 bytes, and the 6 checksum lines for the fetched files verify.
- **Duplicates and label quality (3A-2, local):** the Hugging Face table has 5,250 rows but only **4,257 unique video paths**; 424 paths appear in more than one split and 47 have conflicting labels. For the pilot's 307 clips: 272 are clean and **35 are quarantined** (`quarantine_register.jsonl`); only the 272 were used. Rows were never double-counted.
- **Trained:** BiGRU + attention on 17 classes, 204 train / 20 validation / 48 test clips. Test accuracy **85.4%** (validation 90%; the random forest scored 87.5% on test but the GRU was chosen on validation). Majority baseline 8.3%. A 48-clip test set is small: one clip is 2 points.
- **Not signer-independent:** INCLUDE has no signer IDs, so the same people and backgrounds can appear in train and test. The score is optimistic for unseen people and must always be reported with that caveat.
- Not downloaded: the other 43 shards (every other category, e.g. Adjectives, Home, Pronouns). The app cannot recognise those words.
- Licence note: the primary Zenodo/HF records say CC BY 4.0; one secondary source says NC-SA. Treat as attribution-required and non-commercial-safe until the owner decides.

### 2.6 ISL-CSLTR (Track C) and the "685 NPZ files"
- Source: Mendeley `kcmpdxky7p`, one 8,905,822,924-byte zip, SHA-256 `1a849c89…6686` (official), CC BY 4.0. Manifest only; **never downloaded**, locally or on Kaggle.
- **The 685 NPZ files could not be found.** I counted every `.npz` under `E:\sanketika` (excluding node_modules and the virtual environments), searched `E:\` and `D:\` (4 levels deep) for any file or folder named like ISL-CSLTR, and searched every project document, script and report for the figure; the only place "685 NPZ files" appears is your instruction message. Result:

  | `.npz` location | Count | What it is |
  |---|---|---|
  | `cloud_datasets/.../stage3a4/landmarks.npz` | 1 file (307 clips inside) | INCLUDE pilot |
  | `data/islan/islan_landmarks.npz` | 1 file (350 images inside) | ISLAN |
  | `cloud_datasets/_tmp/s4_*/out` | 1 per offline test folder | synthetic test fixtures |
  | `backend/data/isl_dataset/` | 0 (README only) | collection spec, no samples |

  There is no folder of 685 files, and no report mentions 685 NPZ files. **Treat the 685-file figure as unverified and do not quote it.** If those files exist somewhere else (another PC, a cloud drive), tell me the location and I will inventory and hash them.
- Reported (unverified) facts about the dataset: 700 sentence videos, 100 sentences, 18,863 sentence frames, plus 1,036 word-level images that belong to a separate Track A/B sub-entry and must never be merged into the sentence data.

### 2.7 CISLR
- **Not in the registry or any project document** (zero mentions). It was never assessed by the pipeline.
- Public information (EMNLP 2022, Joshi et al.): about 4,765 words in 7,050 videos. Hugging Face mirrors `IIT-K/CISLR` and `Exploration-Lab/CISLR` are **gated**. The licence is not shown on those pages; a repository from the same lab states CC-BY-NC for it (secondary source, to be confirmed).
- Status: nothing downloaded; licence and access **not established**.

### 2.8 FDMSE-ISL
- **Not in the registry or any project document.**
- Public information (arXiv 2407.14224, "Hierarchical Windowed Graph Attention Network and a Large Scale Dataset for Isolated Indian Sign Language Recognition"): about 40,000 videos, 2,002 words, 20 deaf signers, multi-view with depth. The authors say the pipeline will be public at `cs.rkmvu.ac.in/~isl`. **Whether the data itself can be downloaded was not verified.**
- Status: nothing downloaded; licence and access **not established**.

### 2.9 ISH-NEWS
- No dataset with exactly this name is in the registry. The closest match is the **"Continuous Fingerspelling Dataset for ISL"** built from the *ISH News* YouTube channel (Hugging Face `salik2610/ISL-Fingerspelling`; 1,308 fingerspelling segments from 499 videos; 1.83 GB; CC BY-NC 4.0). It is in the registry as `isl_fingerspelling_hf`, status `candidate_unvetted`.
- **This mapping is my inference. Please confirm it is the dataset you meant.** If you meant a sentence-level news corpus, it is not in the project.
- Status: not downloaded; unvetted; non-commercial licence; overlaps iSign.

### 2.10 Other ISL alphabet datasets
- Unvetted candidates (read-only investigation 2026-12-12, nothing downloaded): Mendeley `n34wm8sb3x` (ISL Hand Gesture Dataset, 26 signs, reported 550 images each), IEEE DataPort ISL Fingerspelling Image Dataset (login required), Mendeley `yx7kdssfjp`, ISLVT `98mzk82wbb` (sentences, one signer), IEEE DataPort ISL-50 (22.8 GB, login required, licence wording conflict).
- ISLAN is the only alphabet dataset in use.

### 2.11 Mendeley multimodal ISL dataset
- A public search finds "A Multimodal Indian Sign Language Dataset for English and Marathi Alphabets Featuring Pose and Skin Segmentation Representations" (Mendeley `2tj6c7pzfk`, DOI 10.17632/2tj6c7pzfk.1): 79 classes (26 English letters, 43 Marathi letters, 10 digits), 4 participants, three index-aligned modalities (RGB, MediaPipe keypoints, skin masks), about 4,740 images, some classes padded with flagged duplicates.
- **Not in the project registry.** **This match is my inference from a web search; please confirm.** Licence was not read. Nothing downloaded.

## 3. Duplicate and double-counting register

| Pair | Relationship | Rule applied |
|---|---|---|
| ISLAN `Alphabets.zip` / `Numbers.zip` vs `Multi-Signers.zip` | byte-identical images | read once (350 images, not up to ~1,000) |
| INCLUDE ↔ OpenHands INCLUDE | same videos, different form | one dataset; never both |
| INCLUDE HF rows | 5,250 rows, 4,257 unique paths, 424 cross-split, 47 conflicting labels | pilot kept 272 clean clips, quarantined 35 |
| iSign ↔ ISL-Fingerspelling (ISH News) | 407 of 499 videos overlap *(reported)* | not combined; overlap check required first |
| ISL-CSLTR word images ↔ its sentences | different tracks | never merged |

## 4. Integrity re-check performed 2026-12-16

- ISLAN: 7 of 7 files match official size and SHA-256.
- All checksum manifests under `cloud_datasets/` were recomputed from the files on disk. Everything matches except: (a) `stage3a1c/checksums.sha256` lists `kaggle_build/kernel-metadata.json` whose file was edited after the checksum was written (modified 2026-12-15 10:31; a build file, no data affected); (b) four entries point to INCLUDE shards that exist only on Kaggle and are not on this laptop (expected). The 3A-1C verified-report checksum list (6 files) matches when resolved from the `cloud_datasets` root.
- The 10 hash-protected Kaggle scripts are unchanged (10 of 10 match their recorded hashes).
- No dataset file was downloaded, moved or deleted during this audit.

## 5. What remains pending, with the exact next action

| Item | Blocker | Next action (needs owner) |
|---|---|---|
| iSign | HF approval not granted | Request access on the HF page; then plan a probe |
| Rest of INCLUDE (43 shards, ~52.8 GB) | download budget and time | Approve a category-by-category Kaggle run; one extra word list may be worth more than a new dataset |
| ISL-CSLTR | not downloaded | Approve an 8.9 GB Kaggle download if continuous sentences are wanted |
| 685 NPZ files | cannot be found | Tell me where they are, or confirm they never existed |
| CISLR, FDMSE-ISL, Mendeley multimodal, ISH-NEWS | not vetted | Confirm identity and approve a metadata-only vetting |
| Signer-independent word evaluation | INCLUDE has no signer IDs | Collect webcam clips from several people (spec in `backend/data/isl_dataset/README.md`) |
| Licences | redistribution not cleared for several | Decide before publishing any trained weights or data |

No new download or training was started during this audit.

## 6. Reproducing the numbers

- ISLAN extraction: `backend/scripts/extract_islan_landmarks.py`; training and evaluation: `backend/scripts/train_islan_alphabet.py`; results: `backend/models/isl_alphabet_model_metrics.json`.
- INCLUDE training: `backend/scripts/train_include_landmarks.py`; results: `backend/models/isl_include_gru_metrics.json`; streaming replay: `backend/scripts/eval_live_sequence.py` (`backend/models/isl_include_live_replay*.json`).
- Kaggle pipeline reports: `cloud_datasets/stage3a_reports/`.
