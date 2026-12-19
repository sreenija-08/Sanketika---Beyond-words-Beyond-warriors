"""
Sanketika Pitch Deck Generator
Creates a professional, hackathon-winning 14-slide PowerPoint (.pptx) presentation.
Requires: pip install python-pptx
Usage: python generate_pptx.py
"""

import sys
import os

try:
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.enum.text import PP_ALIGN
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
except ImportError:
    print("\n[!] 'python-pptx' is not installed.")
    print("    Please install it using: pip install python-pptx")
    print("    Then run: python generate_pptx.py\n")
    sys.exit(1)


# Color Palette
DARK_NAVY = RGBColor(15, 23, 42)       # #0F172A
TEAL_PRIMARY = RGBColor(13, 148, 136)   # #0D9488
BLUE_ACCENT = RGBColor(37, 99, 235)     # #2563EB
BG_LIGHT = RGBColor(248, 250, 252)      # #F8FAFC
CARD_BG = RGBColor(241, 245, 249)       # #F1F5F9
TEXT_DARK = RGBColor(30, 41, 59)        # #1E293B
TEXT_MUTED = RGBColor(100, 116, 139)    # #64748B
WHITE = RGBColor(255, 255, 255)
GREEN_ACCENT = RGBColor(16, 185, 129)   # #10B981


def add_slide_header(slide, title_text, category_text="SANKETIKA | AI ACCESSIBILITY PLATFORM"):
    """Adds a consistent branded header to slides."""
    # Category / Tag
    cat_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(10), Inches(0.3))
    tf_cat = cat_box.text_frame
    tf_cat.word_wrap = True
    p_cat = tf_cat.paragraphs[0]
    p_cat.text = category_text.upper()
    p_cat.font.size = Pt(10)
    p_cat.font.bold = True
    p_cat.font.color.rgb = TEAL_PRIMARY

    # Title
    title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.7), Inches(11.5), Inches(0.8))
    tf_title = title_box.text_frame
    tf_title.word_wrap = True
    p_title = tf_title.paragraphs[0]
    p_title.text = title_text
    p_title.font.size = Pt(24)
    p_title.font.bold = True
    p_title.font.color.rgb = DARK_NAVY


def add_card(slide, left, top, width, height, title, body_bullets, accent_color=BLUE_ACCENT):
    """Draws a modern rounded-like card with a title and bullet items."""
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = CARD_BG
    shape.line.color.rgb = accent_color
    shape.line.width = Pt(1.5)

    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.25)
    tf.margin_right = Inches(0.25)
    tf.margin_top = Inches(0.25)

    # Card Title
    p_title = tf.paragraphs[0]
    p_title.text = title
    p_title.font.size = Pt(16)
    p_title.font.bold = True
    p_title.font.color.rgb = DARK_NAVY
    p_title.space_after = Pt(8)

    # Bullets
    for item in body_bullets:
        p = tf.add_paragraph()
        p.text = f"• {item}"
        p.font.size = Pt(12)
        p.font.color.rgb = TEXT_DARK
        p.space_after = Pt(4)


def create_deck():
    prs = Presentation()
    # 16:9 Widescreen
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Title & Hero
    # =========================================================================
    s1 = prs.slides.add_slide(blank_layout)
    # Background banner
    bg1 = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg1.fill.solid()
    bg1.fill.fore_color.rgb = DARK_NAVY
    bg1.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(1.2), Inches(1.8), Inches(11.0), Inches(4.0))
    tf = tb.text_frame
    tf.word_wrap = True

    p0 = tf.paragraphs[0]
    p0.text = "संकेतिका  |  SANKETIKA"
    p0.font.size = Pt(42)
    p0.font.bold = True
    p0.font.color.rgb = TEAL_PRIMARY

    p1 = tf.add_paragraph()
    p1.text = "One Shared Device. Two-Way Communication."
    p1.font.size = Pt(26)
    p1.font.bold = True
    p1.font.color.rgb = WHITE
    p1.space_before = Pt(10)

    p2 = tf.add_paragraph()
    p2.text = "AI-Powered Real-Time Assistive Communication & ISL Learning Platform\nfor Deaf, Hard-of-Hearing, and Speech-Impaired Individuals."
    p2.font.size = Pt(16)
    p2.font.color.rgb = RGBColor(203, 213, 225)
    p2.space_before = Pt(16)

    p3 = tf.add_paragraph()
    p3.text = "Tech Stack: FastAPI • MediaPipe • Whisper • TensorFlow • Gemini Flash • MySQL"
    p3.font.size = Pt(13)
    p3.font.bold = True
    p3.font.color.rgb = BLUE_ACCENT
    p3.space_before = Pt(24)

    # =========================================================================
    # SLIDE 2: The Problem
    # =========================================================================
    s2 = prs.slides.add_slide(blank_layout)
    add_slide_header(s2, "The Problem: The Silent Barrier in Everyday Life")
    add_card(s2, Inches(0.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "70M+ Deaf Population",
             ["Over 70 million individuals worldwide rely on sign language as their native language.",
              "18M+ Deaf and Hard-of-Hearing persons in India alone.",
              "Severe lack of accessible public infrastructure and trained interpreters."])
    add_card(s2, Inches(4.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "Critical Public Touchpoints",
             ["Hospitals & ER: High risk of clinical miscommunication during emergencies.",
              "Transportation & Transit: Inability to ask queries or get delay alerts.",
              "Government & Banks: Tedious bureaucratic hurdles without interpreter assistance."])
    add_card(s2, Inches(8.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "The Human & Social Cost",
             ["Feelings of acute isolation, vulnerability, and loss of personal autonomy.",
              "Barriers in education, professional growth, and equal civic participation.",
              "Writing on paper or typing notes is clumsy, slow, and unnatural."])

    # =========================================================================
    # SLIDE 3: The Gap
    # =========================================================================
    s3 = prs.slides.add_slide(blank_layout)
    add_slide_header(s3, "Why Existing Solutions Fail")
    add_card(s3, Inches(0.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "Human Interpreters",
             ["Severe shortage: 1 qualified interpreter for every 10,000+ Deaf individuals.",
              "Prohibitive costs: $50 to $100 per hour.",
              "Requires advance scheduling; impossible for spontaneous daily interactions."])
    add_card(s3, Inches(4.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "One-Way Speech Apps",
             ["Google Live Transcribe only converts speech to text for reading.",
              "Cannot recognize or translate sign language gestures back to speech.",
              "Hearing person can talk, but the Deaf person is forced to type laboriously."])
    add_card(s3, Inches(8.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "Sensor Gloves & Hardware",
             ["Heavy, uncomfortable, and require specialized hardware sensors.",
              "Fragile calibration and exorbitant production costs ($500+).",
              "Not available on standard consumer smartphones or tablets."])

    # =========================================================================
    # SLIDE 4: The Solution - Sanketika
    # =========================================================================
    s4 = prs.slides.add_slide(blank_layout)
    add_slide_header(s4, "The Solution: Sanketika — Two-Way Equal Dialogue")
    add_card(s4, Inches(0.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "For the Deaf / Mute User",
             ["Natural ISL Signing: Camera captures sign language hand gestures in real-time.",
              "AI Sign Translation: MediaPipe 3D coordinates classified into words/phrases.",
              "Immediate Audio Output: High-fidelity Text-to-Speech speaks aloud to the hearing user.",
              "Contextual Tap Decks: 1-tap emergency, medical, and shopping cards for rapid replies."])
    add_card(s4, Inches(6.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "For the Hearing Counterparty",
             ["Zero Sign Knowledge Needed: Hearing person speaks normally in natural language.",
              "Whisper Speech Recognition: Background noise-filtered speech-to-text.",
              "Accessible Large-Text Feed: Transcriptions rendered in high-contrast typography.",
              "Shared Desk Experience: Single tablet placed between doctor/patient or clerk/shopper."])

    # =========================================================================
    # SLIDE 5: Architecture Pipeline
    # =========================================================================
    s5 = prs.slides.add_slide(blank_layout)
    add_slide_header(s5, "End-to-End System Architecture")
    add_card(s5, Inches(0.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "1. Input Layer",
             ["HD Webcam / Device Camera",
              "Microphone stream",
              "Sub-50ms frame acquisition",
              "Device-agnostic browser access"])
    add_card(s5, Inches(3.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "2. Vision & Speech",
             ["MediaPipe 21 Hand Landmarks",
              "Normalized 3D coordinates",
              "Whisper AI Audio Processing",
              "Noise-robust transcription"])
    add_card(s5, Inches(6.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "3. Intelligence Tier",
             ["TensorFlow Sign Classifier",
              "Confidence Scoring Engine (0.70 threshold)",
              "Gemini Flash RAG Model",
              "Contextual Prompting Engine"])
    add_card(s5, Inches(9.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "4. Interface Tier",
             ["Edge Text-to-Speech (TTS)",
              "High-Contrast Large Text UI",
              "FastAPI Async Backend",
              "MySQL Relational Storage"])

    # =========================================================================
    # SLIDE 6: Feature 1 - Sign Recognition
    # =========================================================================
    s6 = prs.slides.add_slide(blank_layout)
    add_slide_header(s6, "Core Feature: Real-Time Sign Recognition")
    add_card(s6, Inches(0.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "Computer Vision Pipeline",
             ["MediaPipe Hands: Tracks 21 3D landmarks per hand without specialized depth cameras.",
              "Spatial Invariance: Landmark coordinates normalized relative to wrist origin.",
              "Temporal Smoothing: Eliminates jitter across consecutive video frames.",
              "Scalable for future dynamic continuous sentence gesture recognition."])
    add_card(s6, Inches(6.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "Confidence & Reliability Engine",
             ["Real-time confidence scoring displayed on user's HUD.",
              "Safety Threshold (> 0.70): Prevents dangerous misclassifications in critical settings.",
              "Intelligent Retry Guidance: Prompts user with visual feedback if lighting or gesture is unclear.",
              "Sub-150ms end-to-end classification latency."])

    # =========================================================================
    # SLIDE 7: Feature 2 - Two-Way Voice & Audio
    # =========================================================================
    s7 = prs.slides.add_slide(blank_layout)
    add_slide_header(s7, "Core Feature: Two-Way Speech & Voice Synthesis")
    add_card(s7, Inches(0.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "Whisper Speech-to-Text",
             ["State-of-the-art multilingual acoustic model.",
              "High accuracy even in bustling public environments (hospitals, bus stations, markets).",
              "Automatic punctuation and capitalization for clear visual readability.",
              "Continuous streaming audio chunking."])
    add_card(s7, Inches(6.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "Natural Text-to-Speech (TTS)",
             ["Converts recognized sign language gestures into natural voice output.",
              "Customizable speech rate, pitch, and accent.",
              "Eliminates the need for the hearing user to look over the screen; they can simply listen.",
              "Audio playback controls with replay and mute options."])

    # =========================================================================
    # SLIDE 8: Feature 3 - Context-Aware Decks
    # =========================================================================
    s8 = prs.slides.add_slide(blank_layout)
    add_slide_header(s8, "Context-Aware Communication Scenarios")
    add_card(s8, Inches(0.8), Inches(1.8), Inches(3.6), Inches(2.3),
             "Hospital & Triage",
             ["'Where does it hurt?', 'Allergies: Penicillin', 'Need emergency doctor'.",
              "Visual 1-10 pain scale for rapid diagnosis."])
    add_card(s8, Inches(4.8), Inches(1.8), Inches(3.6), Inches(2.3),
             "Retail & Checkout",
             ["'Payment via UPI / Card', 'Do you have size M?', 'Need printed invoice'.",
              "Quick price and return policy queries."])
    add_card(s8, Inches(8.8), Inches(1.8), Inches(3.6), Inches(2.3),
             "Travel & Transit",
             ["'Which platform for train 12450?', 'Where is the ticket counter?', 'Is the bus delayed?'."])
    add_card(s8, Inches(0.8), Inches(4.4), Inches(5.6), Inches(2.2),
             "Education & Academics",
             ["'Please repeat last slide', 'Can I ask a question?', 'Where is library?'.",
              "Encourages classroom engagement without social anxiety."])
    add_card(s8, Inches(6.8), Inches(4.4), Inches(5.6), Inches(2.2),
             "Emergency Services",
             ["1-Tap Police, Fire, Ambulance SOS triggers.",
              "Transmits GPS location alongside predetermined medical summary."])

    # =========================================================================
    # SLIDE 9: Feature 4 - ISL Learning & Gemini RAG
    # =========================================================================
    s9 = prs.slides.add_slide(blank_layout)
    add_slide_header(s9, "ISL Learning Dashboard & Gemini RAG AI Tutor")
    add_card(s9, Inches(0.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "Interactive Learning Modules",
             ["Structured curriculum: Alphabets, Numbers, Daily Greetings, Medical ISL.",
              "Real-time webcam posture verification with instant visual correction.",
              "Gamified progression: Daily streak counter, quizzes, completion certificates.",
              "Bridges hearing family members and friends into learning ISL easily."])
    add_card(s9, Inches(6.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "Gemini Flash + RAG AI Assistant",
             ["Retrieval-Augmented Generation rooted strictly in validated ISL curriculum data.",
              "Deep grammatical explanations: Explains Non-Manual Markers (facial expressions).",
              "Generative Quiz Engine: Generates dynamic scenario-based tests.",
              "Zero hallucination policy for accurate medical & emergency sign vocabulary."])

    # =========================================================================
    # SLIDE 10: Tech Stack & Architecture
    # =========================================================================
    s10 = prs.slides.add_slide(blank_layout)
    add_slide_header(s10, "Production-Ready Engineering Stack")
    add_card(s10, Inches(0.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "Backend Engineering",
             ["Python 3.11 with FastAPI (high-concurrency async).",
              "SQLAlchemy 2.0 ORM with Alembic migrations.",
              "MySQL 8.0 with indexed relational schemas.",
              "JWT Bearer authentication with Bcrypt password hashing."])
    add_card(s10, Inches(4.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "AI & Computer Vision",
             ["OpenCV & MediaPipe (real-time landmark processing).",
              "TensorFlow / Keras neural classification network.",
              "Whisper Speech Recognition engine.",
              "Google Gemini Flash for low-latency context RAG."])
    add_card(s10, Inches(8.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "Frontend & Accessibility",
             ["Modern Web UI / React with Tailwind CSS.",
              "WCAG 2.1 AAA Accessibility compliant.",
              "High-contrast color profiles & ultra-large typography.",
              "Full keyboard navigation & screen-reader friendliness."])

    # =========================================================================
    # SLIDE 11: Real-World Impact
    # =========================================================================
    s11 = prs.slides.add_slide(blank_layout)
    add_slide_header(s11, "Transforming Public Interactions: Before vs After")
    add_card(s11, Inches(0.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "Before Sanketika (Status Quo)",
             ["Doctor visits require finding an available family member or interpreter.",
              "15+ minutes spent frantically writing vague notes on a doctor's notepad.",
              "Retail checkouts cause embarrassment, long queues, and miscommunication.",
              "Deaf citizens feel dependent and hesitant to travel or visit public offices alone."])
    add_card(s11, Inches(6.8), Inches(1.8), Inches(5.6), Inches(4.8),
             "With Sanketika (The Future)",
             ["Complete independence: 1 device on desk enables fluid, natural conversation.",
              "Medical triage completed in 45 seconds with zero clinical ambiguity.",
              "Effortless transactions in retail, metro stations, and civic offices.",
              "Fosters true dignity, autonomy, and confidence for every Deaf citizen."])

    # =========================================================================
    # SLIDE 12: Business & Social Impact
    # =========================================================================
    s12 = prs.slides.add_slide(blank_layout)
    add_slide_header(s12, "Market Opportunity & UN SDG Alignment")
    add_card(s12, Inches(0.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "B2G & Civic Kiosks",
             ["Government citizen service centers, police desks, post offices.",
              "Hospital emergency departments & railway station inquiry booths.",
              "SaaS accessibility licensing model."])
    add_card(s12, Inches(4.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "B2B Enterprise",
             ["Banks, retail chains, airports, and hotels aiming for inclusive customer service.",
              "Corporate HR and workplace diversity inclusion compliance (DEI).",
              "Custom API endpoints for enterprise workflows."])
    add_card(s12, Inches(8.8), Inches(1.8), Inches(3.6), Inches(4.8),
             "UN SDG Impact",
             ["SDG 3 (Good Health & Well-being): Accurate medical communication.",
              "SDG 4 (Quality Education): Interactive ISL learning platform.",
              "SDG 10 (Reduced Inequalities): Equal civic participation."])

    # =========================================================================
    # SLIDE 13: Roadmap
    # =========================================================================
    s13 = prs.slides.add_slide(blank_layout)
    add_slide_header(s13, "Development Roadmap & Future Vision")
    add_card(s13, Inches(0.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "Phase 1 (Completed)",
             ["FastAPI core backend architecture",
              "JWT & user authentication",
              "MySQL 6 database schemas",
              "MediaPipe & Whisper pipeline design",
              "Product preview & UX architecture"])
    add_card(s13, Inches(3.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "Phase 2 (Q2 2026)",
             ["Continuous dynamic sentence gesture model",
              "Mobile responsive PWA application",
              "Context phrase expansion (30+ scenarios)",
              "Live hospital pilot deployment"])
    add_card(s13, Inches(6.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "Phase 3 (Q3 2026)",
             ["Offline edge models (TFLite / ONNX)",
              "Zero-connectivity support for rural health centers",
              "Gamified school learning curriculum",
              "Automated gesture feedback engine"])
    add_card(s13, Inches(9.8), Inches(1.8), Inches(2.7), Inches(4.8),
             "Phase 4 (Q4 2026)",
             ["Regional sign languages (ASL, BSL, Auslan)",
              "Haptic feedback wristband integration",
              "Open-source ISL dataset contribution",
              "Pan-India accessibility kiosk network"])

    # =========================================================================
    # SLIDE 14: Conclusion & Q&A
    # =========================================================================
    s14 = prs.slides.add_slide(blank_layout)
    bg14 = s14.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg14.fill.solid()
    bg14.fill.fore_color.rgb = DARK_NAVY
    bg14.line.fill.background()

    tb14 = s14.shapes.add_textbox(Inches(1.2), Inches(1.8), Inches(11.0), Inches(4.2))
    tf14 = tb14.text_frame
    tf14.word_wrap = True

    p_end0 = tf14.paragraphs[0]
    p_end0.text = "Communication is a Fundamental Human Right."
    p_end0.font.size = Pt(36)
    p_end0.font.bold = True
    p_end0.font.color.rgb = WHITE

    p_end1 = tf14.add_paragraph()
    p_end1.text = "Sanketika empowers silence and connects worlds — one shared device at a time."
    p_end1.font.size = Pt(22)
    p_end1.font.color.rgb = TEAL_PRIMARY
    p_end1.space_before = Pt(14)

    p_end2 = tf14.add_paragraph()
    p_end2.text = "Thank You! Questions & Discussion."
    p_end2.font.size = Pt(28)
    p_end2.font.bold = True
    p_end2.font.color.rgb = BLUE_ACCENT
    p_end2.space_before = Pt(24)

    p_end3 = tf14.add_paragraph()
    p_end3.text = "Platform: sanketika.ai   •   Repository: github.com/sanketika-ai   •   Contact: team@sanketika.ai"
    p_end3.font.size = Pt(14)
    p_end3.font.color.rgb = RGBColor(148, 163, 184)
    p_end3.space_before = Pt(16)

    # Save
    output_filename = "Sanketika_Pitch_Deck.pptx"
    prs.save(output_filename)
    print(f"\n[✓] PowerPoint presentation successfully generated: {output_filename}")


if __name__ == "__main__":
    create_deck()
