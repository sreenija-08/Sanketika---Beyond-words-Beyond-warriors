# Sanketika: Hackathon & Investor Pitch Deck Guide

> **Core Vision:** *"One Shared Device. Two-Way Communication."*  
> **Interactive Deck:** Open [`sanketika_presentation.html`](../sanketika_presentation.html) in any browser.  
> **PowerPoint Generator:** Run `python generate_pptx.py` (requires `pip install python-pptx`).

---

## ⏱️ Pitch Timing Cheat Sheet

| Slide | Topic | 3-Min Pitch | 5-Min Pitch | 10-Min Pitch |
|---|---|---|---|---|
| **1** | Title & Hook | 15s | 25s | 45s |
| **2** | The Problem: 70M Deaf Silent Barrier | 25s | 35s | 60s |
| **3** | The Gap: Why Existing Solutions Fail | 20s | 30s | 50s |
| **4** | The Solution: Sanketika Two-Way Dialogue | 30s | 45s | 80s |
| **5** | Technical System Architecture | 20s | 35s | 60s |
| **6** | Core Feature: Real-Time Sign Recognition | 20s | 35s | 60s |
| **7** | Core Feature: Whisper STT & TTS Voice | 15s | 30s | 50s |
| **8** | Core Feature: Context-Aware Quick Decks | 15s | 25s | 45s |
| **9** | Core Feature: ISL Learning & Gemini RAG | 15s | 25s | 50s |
| **10** | Production Tech Stack & Database | — (brief mention) | 20s | 45s |
| **11** | Real-World Scenarios (Before vs After) | 20s | 35s | 60s |
| **12** | Market Size ($12.5B) & UN SDG Impact | — (brief mention) | 20s | 45s |
| **13** | Roadmap: Phase 1 to Phase 4 | — (brief mention) | 15s | 30s |
| **14** | Call to Action, Vision & Q&A | 10s | 15s | 30s |

---

## 🎤 Slide-by-Slide Speaker Talk Track & Presenter Notes

### Slide 1: Title & Hero
- **Visuals:** Dark navy futuristic hero card with luminous teal badge.
- **Presenter Script:**
  > *"Respected jury and esteemed guests, imagine walking into an emergency room unable to speak or hear, while doctors frantically shout questions you cannot perceive. Over 70 million individuals live this reality every day. Today, we present **Sanketika** — an AI-powered accessibility platform whose core mission is: **One shared device. Two-way communication.**"*

### Slide 2: The Problem — The Silent Barrier
- **Visuals:** 3 problem cards (70M population, Critical Public Spaces, Human Cost) and metric highlights (1:10,000 interpreter ratio, 15 min ER delay).
- **Presenter Script:**
  > *"In public touchpoints — hospitals, transit hubs, police desks, retail counters — communication fails completely. India alone has 18 million Deaf citizens, but only a few thousand qualified interpreters. That's a staggering ratio of 1 interpreter for every 10,000 Deaf persons. In medical triage, writing on notepads loses 15 critical minutes and risks fatal misdiagnoses. Deaf citizens lose their autonomy and must depend on family escorts for the simplest daily errands."*

### Slide 3: The Gap — Why Existing Solutions Fail
- **Visuals:** Comparison matrix comparing Human Interpreters, One-Way Speech Apps (Live Transcribe), Smart Gloves, and Sanketika.
- **Presenter Script:**
  > *"Why hasn't technology solved this yet? First, human interpreters are scarce and cost \$50 to \$100 an hour, requiring days of advance booking. Second, existing speech-to-text apps like Google Live Transcribe are strictly **one-way**: the hearing person speaks and the deaf person reads, but the deaf person still cannot sign back. Third, hardware sensor gloves are fragile, expensive, and impractical. There has been no spontaneous, two-way solution on everyday consumer hardware — until Sanketika."*

### Slide 4: The Solution — The Sanketika Paradigm
- **Visuals:** Split two-way interaction card (Deaf User vs. Hearing Counterparty) and directional pipeline.
- **Presenter Script:**
  > *"Sanketika transforms any standard tablet, laptop, or kiosk into an autonomous two-way translation bridge placed on a counter between two people. When the Deaf user signs, our vision model tracks their hand landmarks and speaks aloud in natural voice to the hearing person. When the hearing person speaks, Whisper AI captures their voice and renders it in high-contrast, large-font accessible text for the Deaf user. Neither party needs proprietary hardware or special apps."*

### Slide 5: End-to-End System Architecture
- **Visuals:** 4-tier modular pipeline diagram (Input, Perception, Intelligence, Service/DB).
- **Presenter Script:**
  > *"Our architecture is built for sub-150 millisecond latency. Tier 1 handles device-agnostic video and audio streams. Tier 2 performs edge landmark extraction using MediaPipe and speech processing via Whisper. Tier 3 is our neural intelligence core with TensorFlow/Keras and Gemini Flash RAG. Tier 4 serves the front-end through high-concurrency async FastAPI and a 6-schema MySQL database."*

### Slide 6: Feature 1 — Real-Time Sign Recognition
- **Visuals:** 21 landmark coordinate map, confidence threshold gate (0.70), and visual feedback HUD.
- **Presenter Script:**
  > *"Instead of sending heavy video files to a server, we track 21 3D landmarks per hand at 30 frames per second using MediaPipe. We normalize these coordinates relative to the wrist origin, making gesture recognition invariant to hand size or distance. Crucially, we enforce a strict 70% confidence safety threshold: in medical or legal settings, an unverified guess can be dangerous, so Sanketika prompts a graceful retry with visual alignment guidance."*

### Slide 7: Feature 2 — Two-Way Voice & Audio Synthesis
- **Visuals:** Whisper speech recognition card, natural TTS playback controls, and WCAG AAA large-text mode.
- **Presenter Script:**
  > *"For true equality, voice and hearing must be reciprocal. We integrate OpenAI's Whisper model to deliver high-accuracy transcription even amidst bustling hospital or metro background noise. Simultaneously, recognized signs are vocalized through natural Text-to-Speech so the doctor or cashier can listen while continuing their work hands-free."*

### Slide 8: Feature 3 — Context-Aware Communication Decks
- **Visuals:** 6 scenario cards (Hospital, Retail, Travel, Education, Emergency SOS, Banking).
- **Presenter Script:**
  > *"In an emergency, fingerspelling words letter by letter is too slow. Sanketika features pre-compiled, context-aware action decks. In a hospital, a patient taps 'Severe Chest Pain' or indicates their pain score on a visual 1-to-10 scale in under a second. In transit or banking, common queries are triggered with single-tap speed."*

### Slide 9: Feature 4 — ISL Learning Dashboard & Gemini RAG Tutor
- **Visuals:** Gamified learning curriculum card, camera posture validator, and Gemini Flash RAG flow diagram.
- **Presenter Script:**
  > *"Sanketika is also an educational bridge. We built a gamified Indian Sign Language learning platform where hearing family members, healthcare workers, and teachers practice signs in front of their webcam with real-time posture grading. Furthermore, our Google Gemini Flash RAG assistant answers nuances of sign language grammar and non-manual markers, grounded strictly in validated ISL curriculum data to ensure zero hallucinations."*

### Slide 10: Production Tech Stack & Database Foundation
- **Visuals:** Tech badges (Python 3.11, FastAPI, SQLAlchemy, MySQL, OpenCV, MediaPipe, Whisper, Gemini, JWT, Bcrypt).
- **Presenter Script:**
  > *"Under the hood, this is a production-grade system. We engineered a FastAPI backend with 6 relational SQLAlchemy tables, Alembic migrations, Bcrypt password hashing, and JWT bearer authentication. The frontend is built accessibility-first, supporting WCAG 2.1 AAA high-contrast modes and keyboard navigation."*

### Slide 11: Real-World Transformation (Before vs. After)
- **Visuals:** 3 case studies (Hospital Triage, Metro Ticket Counter, University Lecture Hall).
- **Presenter Script:**
  > *"Consider the difference in daily life: in an ER, a 15-minute struggle of scribbling notes becomes a 45-second fluid consultation. At a metro ticket counter, a deaf traveler buys tickets independently in seconds without anxiety. In a college hall, a deaf student signs a question into their laptop and participates on equal terms."*

### Slide 12: Business Opportunity & UN SDG Alignment
- **Visuals:** B2G Kiosks, B2B Enterprise DEI, Market stats ($12.5B Assistive Tech TAM), UN SDGs 3, 4, and 10.
- **Presenter Script:**
  > *"The global assistive technology market will surpass $12.5 billion by 2028. Our business model combines B2G public kiosk deployments for government and transit desks, B2B enterprise DEI accessibility licensing for hospital networks and banks, and freemium educational modules. We directly advance UN Sustainable Development Goals for health, education, and reduced inequalities."*

### Slide 13: Product Roadmap
- **Visuals:** 4 phased milestone cards (Q1 Current, Q2 Mobile PWA & Sentences, Q3 Offline Edge AI, Q4 International Dialects).
- **Presenter Script:**
  > *"Our roadmap is aggressive and purposeful. Having completed Phase 1, Phase 2 brings continuous dynamic sentence translation and mobile PWAs. Phase 3 implements on-device edge AI using TFLite and ONNX for zero-connectivity rural clinics, while Phase 4 expands into international sign languages like ASL and BSL."*

### Slide 14: Conclusion & Q&A
- **Visuals:** Luminous hero banner with quote: *"Communication is a Fundamental Human Right."*
- **Presenter Script:**
  > *"Communication is not a privilege reserved for those who can speak or hear; it is a fundamental human right. Sanketika empowers silence and connects worlds — one shared device at a time. Thank you, and we welcome your questions!"*

---

## 🎯 Top 5 Anticipated Judge Questions & Winning Answers

1. **Q: How does Sanketika handle variations in hand sizes, skin tones, and camera distances?**  
   *A:* MediaPipe's hand tracking is invariant to skin tone as it operates on multi-task topological landmark regression rather than color segmentation. Furthermore, we normalize all 21 keypoint coordinates relative to the wrist origin and scale them by the bounding palm box.

2. **Q: What happens if ambient lighting is poor or a sign is performed incorrectly?**  
   *A:* We implement a strict 0.70 confidence threshold. If lighting is insufficient or the gesture is ambiguous, Sanketika displays a non-intrusive visual prompt: *"Low confidence. Please retry."* with on-screen bounding guide boxes.

3. **Q: Does Sanketika require high-speed internet?**  
   *A:* The core sign recognition model processes coordinates at the edge. In Phase 3 of our roadmap, we are converting our Keras models to TFLite and ONNX runtimes so complete two-way translation runs 100% offline on low-cost tablets in rural clinics.

4. **Q: How does Indian Sign Language (ISL) differ from American Sign Language (ASL)?**  
   *A:* ISL utilizes distinct two-handed alphabet fingerspelling, unique non-manual markers (facial expressions), and regional syntax that differs substantially from ASL's single-handed alphabet. Our dataset and Gemini RAG curriculum are calibrated specifically for ISL.

5. **Q: How is user privacy handled with camera feeds and audio recordings?**  
   *A:* Zero video frames are stored. Frames are processed in volatile memory to extract landmark coordinates and immediately discarded. Audio is processed ephemeral-first.
