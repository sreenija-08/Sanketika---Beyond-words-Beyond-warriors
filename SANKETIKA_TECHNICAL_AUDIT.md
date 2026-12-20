# SANKETIKA Technical Audit

Audit date: 2026-12-19

Scope: source code, scripts, configuration, saved model files, generated metric reports, tests and project documentation under `E:\sanketika`. No application, model, dataset or configuration was modified.

## 1. Executive summary

SANKETIKA is a React/FastAPI application combining camera-based MediaPipe landmark recognition, speech transcription/translation, a local knowledge base/RAG assistant and an ISL learning interface.

The repository contains several measured experiments, but they are not interchangeable:

- ISLAN static alphabet/digit recognition is evaluated by leave-one-signer-out over 6 signers.
- A 17-word INCLUDE pilot is evaluated with an official train/validation/test split, but INCLUDE provides no signer IDs, so it is not signer-independent.
- Full or merged INCLUDE word experiments contain larger vocabularies and are also not signer-independent.
- ISL-CSLTR sentence recognition is closed-set over 98 sentences and is not signer-independent.
- Live webcam performance and three lighting/background conditions are not measured.

The strongest recorded alphabet result is RBF-SVM at 74.17% mean unseen-signer accuracy; the chosen 17-word INCLUDE test result is 85.42% BiGRU accuracy, with a 48-clips test set. The 263-word deployed word model reports 90.60% test top-1 in a non-signer-independent experiment. These values must not be combined into one project accuracy.

## 2. Model performance

### 2.1 Exact calculation basis

- Accuracy: `sklearn.metrics.accuracy_score`, script [train_isl_model.py](backend/scripts/train_isl_model.py:226), [train_temporal_isl.py](backend/scripts/train_temporal_isl.py:197), [train_include_landmarks.py](backend/scripts/train_include_landmarks.py:95), and [train_islan_alphabet.py](backend/scripts/train_islan_alphabet.py:116).
- Macro precision, recall and F1: `precision_recall_fscore_support(..., average="macro", zero_division=0)`, [train_isl_model.py](backend/scripts/train_isl_model.py:232) and [train_include_landmarks.py](backend/scripts/train_include_landmarks.py:95).
- Classification report/confusion matrix: [train_isl_model.py](backend/scripts/train_isl_model.py:239) and [train_include_landmarks.py](backend/scripts/train_include_landmarks.py:221).
- Macro F1 for ISLAN candidates: `f1_score(..., average="macro", zero_division=0)`, [train_islan_alphabet.py](backend/scripts/train_islan_alphabet.py:116).
- Word-model top-k accuracy is computed directly from predicted class rankings, [train_word_model_v2.py](backend/scripts/train_word_model_v2.py:107).
- Sentence-model top-k accuracy is computed across 4-fold predictions, [train_sentence_model_v2.py](backend/scripts/train_sentence_model_v2.py:137).

Weighted averages are **NOT REPORTED** in the examined metric JSON files.

### 2.2 Complete model comparison

| Experiment | Model | Dataset / classes | Split | Accuracy | Precision | Recall | F1 / macro | Confusion matrix | Unseen signers |
|---|---|---|---|---|---|---|---|---|---|
| ISLAN static alphabet/digit | RBF-SVM, chosen | ISLAN, 346 images, 36 classes | 6-fold leave-one-signer-out | Mean 74.17%; per signer 76.27%, 68.33%, 81.67%, 83.33%, 61.40%, 74.00% | NOT AVAILABLE | NOT AVAILABLE | Mean macro F1 70.34% | NOT PUBLISHED in JSON | Yes: each of 6 signers held out |
| ISLAN static alphabet/digit | Random Forest | ISLAN, 346 images, 36 classes | 6-fold LOSO | 71.80% mean | NOT AVAILABLE | NOT AVAILABLE | 67.89% macro F1 | NOT PUBLISHED | Yes |
| ISLAN static alphabet/digit | MLP | ISLAN, 346 images, 36 classes | 6-fold LOSO | 69.68% mean | NOT AVAILABLE | NOT AVAILABLE | 65.84% macro F1 | NOT PUBLISHED | Yes |
| INCLUDE pilot 17 words | Majority baseline | INCLUDE pilot, 272 clips, 17 classes | 204 train / 20 val / 48 test | Test 8.33% | Macro 0.52% | Macro 6.25% | Macro 0.96% | Not shown for baseline | NOT VERIFIED |
| INCLUDE pilot 17 words | Random Forest | INCLUDE pilot, 17 classes | 204 / 20 / 48 | Val 85.00%; test 87.50% | Val 83.33%; test 89.38% macro | Val 83.33%; test 90.62% macro | Val 80.28%; test 88.29% macro | No; test confusion matrix belongs to final chosen experiment | NOT VERIFIED |
| INCLUDE pilot 17 words | BiGRU + attention, chosen | INCLUDE pilot, 17 classes | 204 / 20 / 48 | Val 90.00%; test 85.42% | Val 95.83%; test 76.57% macro | Val 91.67%; test 79.41% macro | Val 91.67%; test 76.40% macro | Yes: 17x17 matrix in report | NOT VERIFIED |
| INCLUDE live replay 263 words | Random Forest | INCLUDE full, 3793 clips, 263 classes | 259 val / 669 test | Test 72.65% | 73.15% macro | 72.44% macro | 69.36% macro | NOT PUBLISHED | NOT VERIFIED |
| INCLUDE live replay 263 words | BiGRU + attention | INCLUDE full, 3793 clips, 263 classes | 259 val / 669 test | Test 74.14% | 72.03% macro | 72.35% macro | 69.12% macro | NOT PUBLISHED | NOT VERIFIED |
| INCLUDE word v2 | Shape+motion BiGRU | 262 words, INCLUDE test | Official split, non-signer-independent | Val top1 85.33%; test top1 87.89%; test top3 96.11%; half-rate top1 84.60% | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE | NOT PUBLISHED | NOT VERIFIED |
| INCLUDE word v3 / deployed | Shape+motion BiGRU | 263 words, INCLUDE + extra | Official split, non-signer-independent | Val 92.74%; test 90.60%; test top3 96.59%; INCLUDE test 88.19%; extra test 99.45% | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE | NOT PUBLISHED | NOT VERIFIED |
| ISL-CSLTR sentence v1 | Random Forest | 98 sentences, 682 videos | 4-fold stratified | Top1 12.61%; top5 34.16% | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE | NOT PUBLISHED | NOT VERIFIED |
| ISL-CSLTR sentence v1 | BiGRU | 98 sentences, 682 videos | 4-fold | Top1 25.07%; top5 48.39% | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE | NOT PUBLISHED | NOT VERIFIED |
| ISL-CSLTR sentence v1 | BiGRU + ISLVT training | 98 sentences, 682 CSLTR scored | 4-fold | 22.29% top1; 45.16% top5 | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE | NOT PUBLISHED | NOT VERIFIED |
| ISL-CSLTR sentence v2 scratch | BiGRU | 98 sentences | 4-fold at full/browser rate | Full top1 39.30%; browser top1 37.54%; top3 57.18%; top5 65.10% | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE | NOT PUBLISHED | NOT VERIFIED |
| ISL-CSLTR sentence v2 pretrained | BiGRU initialized from word v2 | 98 sentences | 4-fold at full/browser rate | Full top1 39.59%; browser top1 37.39%; top3 56.60%; top5 64.96% | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE | NOT PUBLISHED | NOT VERIFIED |

Primary reports:

- ISLAN metrics: [isl_alphabet_model_metrics.json](backend/models/isl_alphabet_model_metrics.json:1).
- ISLAN/ISL Hand Gesture experiment: [isl_alphabet_ihg_experiment.json](backend/models/isl_alphabet_ihg_experiment.json:1).
- INCLUDE 17-word pilot: [isl_include_gru_metrics.json](backend/models/isl_include_gru_metrics.json:1).
- INCLUDE 263-word experiment: [isl_include263_gru_metrics.json](backend/models/isl_include263_gru_metrics.json:1).
- Word v2/v3 reports: [isl_word_v2_metrics.json](backend/models/isl_word_v2_metrics.json:1), [isl_word_v3_metrics.json](backend/models/isl_word_v3_metrics.json:1).
- Sentence reports: [isl_sentence_gru_metrics.json](backend/models/isl_sentence_gru_metrics.json:1), [isl_sentence_v2_metrics.json](backend/models/isl_sentence_v2_metrics.json:1).

### 2.3 Dataset and split details

- ISLAN: 346 detected-hand images, 36 classes, 6 signers, 5-12 images per class. Protocol: leave-one-signer-out. Source and split details are at [train_islan_alphabet.py](backend/scripts/train_islan_alphabet.py:94).
- INCLUDE 17-word pilot: 272 clean clips, 204 train, 20 validation, 48 test. The report and code explicitly state that INCLUDE has no signer IDs and the split is not signer-independent: [train_include_landmarks.py](backend/scripts/train_include_landmarks.py:227) and [isl_include_gru_metrics.json](backend/models/isl_include_gru_metrics.json:1).
- Full 263-word INCLUDE: 3793 clean/usable clips, 263 classes. The report does not establish signer independence.
- ISL-CSLTR: 682 kept videos, 98 sentences, four stratified folds. The project has no per-video signer IDs, so it is not signer-independent: [train_sentence_model.py](backend/scripts/train_sentence_model.py:126) and [isl_sentence_gru_metrics.json](backend/models/isl_sentence_gru_metrics.json:1).
- ISL-CSLTR v2: 98 sentences, 682 videos, stratified 4-fold over videos, full and browser frame rate, [train_sentence_model_v2.py](backend/scripts/train_sentence_model_v2.py:99).

### 2.4 Per-class evidence

- INCLUDE 17-word pilot contains a complete per-class test count/correct map and a 17x17 confusion matrix: [isl_include_gru_metrics.json](backend/models/isl_include_gru_metrics.json:1). Its weakest results include Fall 0/1, Blue 2/4, Pink 2/4, Orange 3/4 and Yellow 3/4.
- ISLAN provides per-held-out-signer accuracy but no per-letter precision/recall/F1 table.
- ISL-CSLTR v2 provides per-sentence browser top-1 values in [isl_sentence_v2_metrics.json](backend/models/isl_sentence_v2_metrics.json:1).
- Word v2/v3 reports provide per-class test/correct counts, [isl_word_v2_metrics.json](backend/models/isl_word_v2_metrics.json:1) and [isl_word_v3_metrics.json](backend/models/isl_word_v3_metrics.json:1).

## 3. Robustness

| Condition | Implemented | Evidence | Measured result |
|---|---|---|---|
| Data augmentation | Implemented | Half frame rate, boundary cuts, one-hand dropouts, rotation ±8°, scale/aspect ±8°, noise: [train_word_model_v2.py](backend/scripts/train_word_model_v2.py:1), [motion_features.py](backend/app/ml/motion_features.py:95) | Covered in val/test reports; exact physical robustness NOT VERIFIED |
| Static-image mirror augmentation | Implemented | Mirror + rotation/jitter in training folds: [train_islan_alphabet.py](backend/scripts/train_islan_alphabet.py:94) | LOSO RBF-SVM 74.17% |
| Orientation normalisation | Implemented | Wrist-to-middle-knuckle direction normalized to up: [orientation.py](backend/app/utils/orientation.py:1) | Improving RBF-SVM comparison is documented in ISLAN metrics |
| Landmark normalization | Implemented | Wrist-relative, scale-normalized two-hand features: [landmark_extractor.py](backend/app/utils/landmark_extractor.py:357), [motion_features.py](backend/app/ml/motion_features.py:28) | NOT VERIFIED across lighting/background |
| Mirror/left-right handling | Implemented | Browser mirror state and handedness slot handling | NOT VERIFIED as physical robustness |
| Lighting variation | NOT VERIFIED | A dataset metadata field exists in collection scripts: [collect_isl_dataset.py](backend/scripts/collect_isl_dataset.py:398); no three-condition lighting test report | NOT VERIFIED |
| Background variation | NOT VERIFIED | No controlled three-background evaluation report | NOT VERIFIED |
| Three lighting/background conditions | NOT IMPLEMENTED/NOT EVALUATED | The webcam checklist explicitly leaves actual conditions blank: [WEBCAM_TEST_PROCEDURE.md](WEBCAM_TEST_PROCEDURE.md:1) | NOT VERIFIED |
| Different/unseen signers | Partially implemented/evaluated | ISLAN LOSO over six signers; INCLUDE/CSLTR disclose lack of signer IDs | 74.17% ISLAN LOSO; no >=85% unseen-signer result |
| Confidence thresholds | Implemented | Alphabet 0.5; word 0.4/0.5/0.6/0.7 tables; sentence 0.3-0.7 | Recorded coverage/accuracy trade-offs only; no live validation |
| Noise handling | Implemented for landmarks/audio | Landmark noise in training: [train_word_model_v2.py](backend/scripts/train_word_model_v2.py:94); FFmpeg high-pass/low-pass for speech: [audio_processor.py](backend/app/utils/audio_processor.py:124) | NOT VERIFIED in three controlled lighting/background conditions |
| Camera/frame preprocessing | Implemented | MediaPipe extraction and normalized 128-D features: [landmark_extractor.py](backend/app/utils/landmark_extractor.py:90) | Physical webcam test is explicitly not performed |
| Browser live frame sending | Implemented | Browser streams at approximately 6-7 FPS: [LiveHub.jsx](frontend/src/components/LiveHub.jsx:381) | Real mid-range phone 15 FPS is NOT VERIFIED |
| Still-hand rejection | Implemented with evidence | Config and replay gate, [core/config.py](backend/app/core/config.py:80) | 1.2% false word in the segment replay at deployed settings, synthetic ISLAN jitter; not a real webcam test |

The webcam procedure is explicit that it has not been performed on the fixed build and that all prior checks were synthetic or recorded-landmark data: [WEBCAM_TEST_PROCEDURE.md](WEBCAM_TEST_PROCEDURE.md:1).

## 4. Deep-learning architecture

### 4.1 Temporal architecture

The shared temporal model is defined in [temporal_model.py](backend/app/ml/temporal_model.py:93):

- `ISLTemporalGRU`: input `(B, T, input_dim)`, default input 254 or 262/254 variant; linear projection 128, LayerNorm, ReLU, dropout; 2-layer bidirectional `nn.GRU`, hidden 128, bidirectional temporal attention, dropout and linear classifier to `num_classes`. Exact code: [temporal_model.py](backend/app/ml/temporal_model.py:93).
- `ISLTemporalLSTM`: optional two-layer bidirectional `nn.LSTM`, mean pooling and linear classifier. It is implemented but no measured/checked experiment report identifies it as shipped: [temporal_model.py](backend/app/ml/temporal_model.py:161).
- `ISLContinuousCTCModel`: 2-layer bidirectional GRU, linear frame head to `num_classes + 1`, CTC blank token. Loss `CTCLoss(blank=0)`, [temporal_model.py](backend/app/ml/temporal_model.py:135), [train_temporal_isl.py](backend/scripts/train_temporal_isl.py:261).

No CNN, standard TCN or Transformer implementation is present in the inspected training paths.

### 4.2 Model inventory

| Architecture | Exact configuration / training | Input -> output | Saved file | Script | Metrics |
|---|---|---|---|---|---|
| MLP | scikit-learn `MLPClassifier`, ISLAN LOSO candidate | 128-D two-hand feature -> 36 classes | Not necessarily the chosen model; [isl_alphabet_model.joblib](backend/models/isl_alphabet_model.joblib) contains chosen RBF-SVM | [train_islan_alphabet.py](backend/scripts/train_islan_alphabet.py:94) | 69.68% mean, 65.84% macro F1 |
| RBF-SVM | RBF probability candidate, chosen by LOSO | 128-D -> 36 classes | [isl_alphabet_model.joblib](backend/models/isl_alphabet_model.joblib) | [train_islan_alphabet.py](backend/scripts/train_islan_alphabet.py:94) | 74.17% mean LOSO |
| Random Forest | 400 trees, balanced classes, 17 pilot classes or 263 full classes | Clip statistics or 254-D -> vocabulary | [isl_sklearn_rf.joblib](backend/models/isl_sklearn_rf.joblib) | [train_include_landmarks.py](backend/scripts/train_include_landmarks.py:158), [train_isl_model.py](backend/scripts/train_isl_model.py:24) | Pilot test 87.50%; 263 test 72.65% |
| BiGRU + attention | 2 layers, hidden 128, bidirectional, dropout, input 254 | `(B,T,254)` -> 17/263 classes | [isl_include_gru.pt](backend/models/isl_include_gru.pt), [isl_include263_gru.pt](backend/models/isl_include263_gru.pt), [isl_pytorch_gru.pt](backend/models/isl_pytorch_gru.pt) | [train_include_landmarks.py](backend/scripts/train_include_landmarks.py:128) | Pilot 85.42% test; 263 test 74.14% |
| Shape+motion BiGRU v2 | 2-layer bidirectional 128, input 262, AdamW, CrossEntropyLoss label smoothing 0.1, 90 epochs default, batch 32 | `(B,T,262)` -> 262 words | [isl_word_v2.pt](backend/models/isl_word_v2.pt) | [train_word_model_v2.py](backend/scripts/train_word_model_v2.py:49) | Test top1 87.89%, top3 96.11% |
| Shape+motion BiGRU v3 | Same architecture and input 262, 263 classes, 90 epochs default, batch 32 | `(B,T,262)` -> 263 words | [isl_word_v3.pt](backend/models/isl_word_v3.pt) | [train_word_model_v2.py](backend/scripts/train_word_model_v2.py:49) | Test top1 90.60% |
| BiGRU sentence v1 | 2-layer, 254-D, 60 epochs default, AdamW, CrossEntropyLoss label smoothing 0.1, mirrored copies | `(B,T,254)` -> 98 sentences | [isl_sentence_gru.pt](backend/models/isl_sentence_gru.pt) | [train_sentence_model.py](backend/scripts/train_sentence_model.py:64) | 25.07% 4-fold top1 |
| BiGRU sentence v2 | 2-layer, 262-D, T=48, AdamW or AdamW, cosine LR, CrossEntropyLoss label smoothing 0.1, 80 epochs default, batch ~24 | `(B,48,262)` -> 98 sentences | [isl_sentence_v2.pt](backend/models/isl_sentence_v2.pt) | [train_sentence_model_v2.py](backend/scripts/train_sentence_model_v2.py:73) | Browser top1 37.54% scratch / 37.39% pretrained |
| BiLSTM | Optional implementation, no measured report found | `(B,T,254)` -> classes | NOT FOUND for trained equivalent | [train_temporal_isl.py](backend/scripts/train_temporal_isl.py:322), [temporal_model.py](backend/app/ml/temporal_model.py:161) | NOT VERIFIED |
| CTC BiGRU | 2-layer bidirectional GRU, CTC loss, 40 epochs default | `(B,T,254)` -> frame gloss + blank | NOT FOUND | [train_temporal_isl.py](backend/scripts/train_temporal_isl.py:238) | NOT VERIFIED |

Exact neural-network calls in the implementation include `nn.Linear`, `nn.LayerNorm`, `nn.ReLU`, `nn.Dropout`, `nn.GRU`, `nn.LSTM`, `nn.CrossEntropyLoss`, `nn.CTCLoss`, `torch.softmax`, `torch.optim.AdamW`, [temporal_model.py](backend/app/ml/temporal_model.py:93). There are no TensorFlow/Keras `Dense`, `Conv1D`, `model.compile`, `model.fit` or `model.evaluate` calls in the inspected PyTorch/scikit-learn training paths.

## 5. LLM and RAG

### 5.1 Gemini configuration

- Primary model identifier: `gemini-3.5-flash-lite`, configured at [core/config.py](backend/app/core/config.py:120).
- Fallback model identifiers: `gemini-flash-lite-latest` and `gemini-3.1-flash-lite`, [core/config.py](backend/app/core/config.py:125).
- The model is initialized with `genai.GenerativeModel(settings.GEMINI_MODEL)`: [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:135).
- Live Gemini calls were not used during this read-only audit. The project has a scripted/tested fallback path and unit tests, but a live key-dependent end-to-end call cannot be claimed from source inspection alone.

### 5.2 Embeddings and vector database

- Embedding model: `all-MiniLM-L6-v2`, loaded with `SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)` and then a download fallback: [rag_knowledge_service.py](backend/app/services/rag_knowledge_service.py:408).
- Vector database: ChromaDB `PersistentClient`.
- Collection name: `sanketika_isl_knowledge`.
- Local persistent storage path: configured relative to backend as `data/chroma_db`; resolved to `E:\sanketika\backend\data\chroma_db` at runtime: [core/config.py](backend/app/core/config.py:142), [rag_knowledge_service.py](backend/app/services/rag_knowledge_service.py:401).
- Chunking: **NOT IMPLEMENTED as a separate chunking pipeline**. Each in-memory knowledge-base entry is indexed as one document: `title + "\n" + content`, [rag_knowledge_service.py](backend/app/services/rag_knowledge_service.py:420). No character/word chunk size or overlap is configured.
- Retrieval: ChromaDB cosine query; fallback is built-in TF-IDF/semantic-token cosine. Top-k default in assistant is 3: [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:314), [rag_knowledge_service.py](backend/app/services/rag_knowledge_service.py:516).
- Similarity threshold: 0.20 and relative margin 0.12: [core/config.py](backend/app/core/config.py:143).

### 5.3 RAG pipeline

1. The user question and short history are converted into a retrieval query: [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:210).
2. `rag_knowledge_engine.retrieve(query, top_k=3)` retrieves up to three documents: [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:314).
3. `_select_context` removes/limits weak context and prefers sourced entries: [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:245).
4. Retrieved entries, conversation history and system rules are placed into one Gemini prompt: [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:268).
5. Gemini is called; if it fails, fallback models are tried; if all fail, the local engine supplies a grounded/no-answer response: [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:164).

Knowledge ingestion sources:

- In-memory `ISL_KNOWLEDGE_BASE` contains 10 unverified sign-description entries.
- `SOURCED_KNOWLEDGE` contains sourced app, ISL and emergency entries.
- Source labels include Wikipedia/ISLRTC text names and SANKETIKA documentation names: [rag_knowledge_service.py](backend/app/services/rag_knowledge_service.py:201).
- Source URLs recorded in the code include:
  - ISLRTC dictionary: `https://divyangjan.depwd.gov.in/islrtc/` at [ai_assistant_service.py](backend/app/services/ai_assistant_service.py:19).
  - Wikipedia Indo-Pakistani Sign Language text label at [rag_knowledge_service.py](backend/app/services/rag_knowledge_service.py:201); this is a source reference, not an API endpoint or model download URL.
- No ingestion script creates external web document chunks. ChromaDB is initialized with the Python dictionaries directly.

This is **genuinely implemented RAG** in code and has unit/integration tests for retrieval and fallback behavior: [test_ai_assistant.py](backend/tests/test_ai_assistant.py:40), [test_mitra_grounding.py](backend/tests/test_mitra_grounding.py:42). It is **not end-to-end live-API verified** from this audit because no live Gemini request was made.

## 6. R1-R4 rubric compliance

| Requirement | Status | Evidence / gap |
|---|---|---|
| R1 - webcam alphabets and 30 common words/phrases | PARTIALLY IMPLEMENTED | 36 alphabet/digit and 263/262 word classes are code-backed; no measured 30-phrase mobile result. MediaPipe is implemented in browser/server, sentence construction is 27 hand-written rules, not a trained sentence decoder. |
| R1 - MediaPipe landmarks | IMPLEMENTED AND VERIFIED | Browser `Hands` and server MediaPipe extraction are implemented: [LiveHub.jsx](frontend/src/components/LiveHub.jsx:652), [landmark_extractor.py](backend/app/utils/landmark_extractor.py:90). |
| R1 - at least 15 FPS on mid-range phone | NOT VERIFIED | Browser sends around 6-7 FPS in code, and no phone FPS test exists: [LiveHub.jsx](frontend/src/components/LiveHub.jsx:381). |
| R2 - at least five signers + public ISL data | PARTIALLY IMPLEMENTED | ISLAN has public data and 6 LOSO signers, but combined result is 74.17%, below 85%; no 5 signer independent INCLUDE test. |
| R2 - 85% unseen-signer accuracy | NOT IMPLEMENTED / NOT VERIFIED | No experiment reports >=85% unseen-signer accuracy; ISLAN LOSO maximum 83.33 and mean 74.17; pilot is not signer-independent. |
| R2 - three lighting/background conditions | NOT IMPLEMENTED / NOT VERIFIED | No controlled 3x3 condition report exists. |
| R2 - confusion matrix and weak signs | IMPLEMENTED AND VERIFIED for pilot | 17x17 confusion matrix and weak-sign counts exist, [isl_include_gru_metrics.json](backend/models/isl_include_gru_metrics.json:1). |
| R3 - speech-to-text to sign video/animation | IMPLEMENTED BUT NOT VERIFIED end-to-end | Speech/transcription and scenarios/video metadata exist; real microphone/browser end-to-end and sign clips are not fully verified. |
| R3 - split-screen conversation | NOT IMPLEMENTED / NOT VERIFIED | No split-screen conversation component verified. |
| R3 - at least 15 emergency phrases with sign clips | PARTIALLY IMPLEMENTED | Scenario phrase library and urgent flags exist, [Scenarios.jsx](frontend/src/components/Scenarios.jsx:1). Exact verified emergency clip count is not established. |
| R3 - device-only history and one-tap deletion | NOT IMPLEMENTED as one requirement | The app has server-persisted translator history and deletion routes, [translator.py](backend/app/api/translator.py:226), not device-only history. Frontend one-tap deletion was not established. |
| R4 - deaf/hearing/admin roles | NOT IMPLEMENTED | Conversation schema includes role labels, [conversation.py](backend/app/models/conversation.py:7), but the User table has no role field; the main app reports no admin roles. |
| R4 - wrong-role API requests 403 | PARTIALLY IMPLEMENTED | Generic 403 and ownership checks exist, [core/exceptions.py](backend/app/core/exceptions.py:34), [conversations.py](backend/app/api/conversations.py:37). These are not role-specific wrong-role tests. |
| R4 - validation/rate limiting 429 | IMPLEMENTED AND VERIFIED | Password reset, verification, translator and tests demonstrate 429 responses: [auth_service.py](backend/app/services/auth_service.py:36), [email_verification_service.py](backend/app/services/email_verification_service.py:88), [test_translator_api.py](backend/tests/test_translator_api.py:151). |
| R4 - password hashing | IMPLEMENTED AND VERIFIED | bcrypt/bcrypt_sha256 implementation and tests: [core/security.py](backend/app/core/security.py:30), [test_auth_registration.py](backend/tests/test_auth_registration.py:26). |
| R4 - secret protection | IMPLEMENTED BUT NOT VERIFIED operationally | `.env` is excluded and secret values are not source defaults by Pydantic env override, but public JWT defaults and a public config secret finding remain: [core/config.py](backend/app/core/config.py:14). |
| R4 - admin audit trail | NOT IMPLEMENTED | No admin role or audit trail model was found. |

## 7. Limitations and unverified claims

- A real browser camera, mid-range phone FPS and 15 FPS target were not measured.
- No controlled three lighting and three background test matrix was found.
- INCLUDE and ISL-CSLTR do not identify signers, so their test scores are not signer-independent.
- The ISLAN result is static-image LOSO, not live webcam recognition.
- The 263-word report includes top-1/top-k metrics but limited per-class/precision/recall/F1 evidence.
- Sentence recognition is closed-set and not continuous natural-language translation.
- The 27-rule `gloss_grammar` sentence construction is not an LLM or trained sentence model: [gloss_grammar.py](backend/app/services/gloss_grammar.py:1).
- Gemini live API behavior and live RAG retrieval were not run by this audit.
- Several knowledge-base entries remain explicitly unverified.
- Project documentation may retain old prototype claims; use [README.md](README.md:1), [DATASET_STATUS.md](DATASET_STATUS.md:1) and [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md:1) only for their measured caveats.

## 8. Faculty viva preparation

**Q: What is the best accurate result?**
A: Do not give one project-wide accuracy. Say that the ISLAN 36-class static alphabet/digit RBF-SVM has 74.17% mean leave-one-signer-out accuracy, and the 17-class INCLUDE pilot has 85.42% test accuracy for the chosen BiGRU. Explain the datasets and caveats separately.

**Q: Is the test data unseen signer data?**
A: ISLAN is genuinely leave-one-signer-out across six signers. INCLUDE and ISL-CSLTR do not expose signer IDs, so no signer-independent claim can be made.

**Q: What is the final architecture?**
A: Alphabet/digit recognition uses an RBF-SVM on 128-D normalized two-hand landmarks. Word recognition uses a PyTorch 2-layer bidirectional GRU with temporal attention on shape and motion features. Sentence recognition uses a separate 98-class closed-set PyTorch BiGRU and is not continuous translation.

**Q: How does orientation work?**
A: The mean wrist-to-middle-knuckle direction is rotated to point upward in a normalized pixel-proportional coordinate system, [orientation.py](backend/app/utils/orientation.py:1).

**Q: What robustness was measured?**
A: Rotation/mirror/noise/phone frame-rate augmentations were used in training. Recorded landmark replay and synthetic jitter tests exist. Real three-lighting/three-background and live unseen-signer tests do not.

**Q: Is RAG genuine?**
A: Yes, retrieval code, ChromaDB, embeddings, top-k retrieval and prompt grounding are present. However, 10 sign-description entries are unverified and the live Gemini call was not executed during this audit.

**Q: What parts are not complete?**
A: Mid-range phone FPS, 85% unseen-signer accuracy, controlled lighting/background conditions, natural continuous sentence translation, role-based Deaf/Hearing/Admin accounts, admin audit trail and fully verified physical webcam/history requirements.
