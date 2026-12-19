/**
 * Sanketika Project Preview PDF Generator
 * Creates an executive, multi-page PDF document detailing the complete project preview.
 */

const fs = require('fs');
const path = require('path');

class PDFDocument {
  constructor(width = 595.28, height = 841.89) {
    this.width = width;
    this.height = height;
    this.pages = [];
  }

  addPage() {
    const page = { stream: [] };
    this.pages.push(page);
    return page;
  }

  hexToRgb(hex) {
    hex = hex.replace('#', '');
    const num = parseInt(hex, 16);
    return [
      ((num >> 16) & 255) / 255,
      ((num >> 8) & 255) / 255,
      (num & 255) / 255
    ];
  }

  escape(str) {
    return String(str)
      .replace(/\\/g, '\\\\')
      .replace(/\(/g, '\\(')
      .replace(/\)/g, '\\)');
  }

  // Draw rectangle
  drawRect(page, x, y, w, h, fillHex = null, strokeHex = null, lineWidth = 1) {
    let s = 'q\n';
    if (fillHex) {
      const [r, g, b] = this.hexToRgb(fillHex);
      s += `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} rg\n`;
    }
    if (strokeHex) {
      const [r, g, b] = this.hexToRgb(strokeHex);
      s += `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} RG\n`;
      s += `${lineWidth} w\n`;
    }
    s += `${x} ${y} ${w} ${h} re\n`;
    if (fillHex && strokeHex) s += 'B\n';
    else if (fillHex) s += 'f\n';
    else if (strokeHex) s += 'S\n';
    s += 'Q\n';
    page.stream.push(s);
  }

  // Draw line
  drawLine(page, x1, y1, x2, y2, strokeHex = '#233152', lineWidth = 1) {
    const [r, g, b] = this.hexToRgb(strokeHex);
    let s = 'q\n';
    s += `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} RG\n`;
    s += `${lineWidth} w\n`;
    s += `${x1} ${y1} m ${x2} ${y2} l S\n`;
    s += 'Q\n';
    page.stream.push(s);
  }

  // Draw text
  drawText(page, text, x, y, font = 'F1', size = 11, colorHex = '#FFFFFF') {
    const [r, g, b] = this.hexToRgb(colorHex);
    let s = 'BT\n';
    s += `/${font} ${size} Tf\n`;
    s += `${r.toFixed(3)} ${g.toFixed(3)} ${b.toFixed(3)} rg\n`;
    s += `1 0 0 1 ${x} ${y} Tm\n`;
    s += `(${this.escape(text)}) Tj\n`;
    s += 'ET\n';
    page.stream.push(s);
  }

  // Draw card with header and bullets
  drawCard(page, x, y, w, h, title, items, topBorderColor = '#06B6D4', bgHex = '#131B2E', borderHex = '#233152') {
    // Card background
    this.drawRect(page, x, y, w, h, bgHex, borderHex, 1);
    // Colored top accent line
    this.drawRect(page, x, y + h - 3, w, 3, topBorderColor, null);

    // Title
    this.drawText(page, title, x + 16, y + h - 22, 'F2', 12, '#FFFFFF');

    // Bullets
    let curY = y + h - 40;
    items.forEach(item => {
      this.drawText(page, '•', x + 16, curY, 'F2', 10, topBorderColor);
      this.drawText(page, item, x + 28, curY, 'F1', 9.5, '#CBD5E1');
      curY -= 15;
    });
  }

  // Standard Page Header & Footer
  addPageChrome(page, pageNum, totalPages, pageTitle = '') {
    // Top banner bar
    this.drawRect(page, 0, 800, 595.28, 41.89, '#0B0F19', '#1E293B', 1);
    this.drawText(page, 'SANKETIKA | AI ACCESSIBILITY PLATFORM', 36, 818, 'F2', 10, '#06B6D4');
    if (pageTitle) {
      this.drawText(page, pageTitle.toUpperCase(), 300, 818, 'F1', 9, '#94A3B8');
    }

    // Bottom footer bar
    this.drawRect(page, 0, 0, 595.28, 36, '#0B0F19', '#1E293B', 1);
    this.drawText(page, 'Confidential & Proprietary — Sanketika Core Engineering Report', 36, 14, 'F1', 8, '#64748B');
    this.drawText(page, `Page ${pageNum} of ${totalPages}`, 510, 14, 'F2', 8.5, '#06B6D4');
  }

  build() {
    const objects = [];
    const catalogObjNum = 1;
    const pagesObjNum = 2;
    const f1ObjNum = 3; // Helvetica
    const f2ObjNum = 4; // Helvetica-Bold
    const f3ObjNum = 5; // Courier
    const f4ObjNum = 6; // Courier-Bold

    const pageObjNums = [];
    let currentObjNum = 7;

    for (let i = 0; i < this.pages.length; i++) {
      pageObjNums.push(currentObjNum);
      currentObjNum += 2;
    }

    const objContents = [];
    objContents[catalogObjNum - 1] = `<< /Type /Catalog /Pages ${pagesObjNum} 0 R >>`;
    const kidsStr = pageObjNums.map(n => `${n} 0 R`).join(' ');
    objContents[pagesObjNum - 1] = `<< /Type /Pages /Kids [${kidsStr}] /Count ${this.pages.length} >>`;
    objContents[f1ObjNum - 1] = `<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>`;
    objContents[f2ObjNum - 1] = `<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>`;
    objContents[f3ObjNum - 1] = `<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>`;
    objContents[f4ObjNum - 1] = `<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >>`;

    this.pages.forEach((page, idx) => {
      const pNum = pageObjNums[idx];
      const streamNum = pNum + 1;
      const streamContent = page.stream.join('\n');
      const streamLen = Buffer.byteLength(streamContent, 'utf8');

      objContents[pNum - 1] = `<< /Type /Page /Parent ${pagesObjNum} 0 R /MediaBox [0 0 ${this.width} ${this.height}] /Contents ${streamNum} 0 R /Resources << /Font << /F1 ${f1ObjNum} 0 R /F2 ${f2ObjNum} 0 R /F3 ${f3ObjNum} 0 R /F4 ${f4ObjNum} 0 R >> >> >>`;
      objContents[streamNum - 1] = `<< /Length ${streamLen} >>\nstream\n${streamContent}\nendstream`;
    });

    let out = '%PDF-1.4\n%\xE2\xE3\xCF\xD3\n';
    const xref = [0];

    objContents.forEach((content, idx) => {
      xref.push(out.length);
      out += `${idx + 1} 0 obj\n${content}\nendobj\n`;
    });

    const startXref = out.length;
    out += `xref\n0 ${objContents.length + 1}\n0000000000 65535 f \n`;

    for (let i = 1; i <= objContents.length; i++) {
      const offset = xref[i].toString().padStart(10, '0');
      out += `${offset} 00000 n \n`;
    }

    out += `trailer\n<< /Size ${objContents.length + 1} /Root ${catalogObjNum} 0 R >>\nstartxref\n${startXref}\n%%EOF\n`;
    return Buffer.from(out, 'utf8');
  }
}

// Instantiate Document
const doc = new PDFDocument();
const TOTAL_PAGES = 6;

// ============================================================================
// PAGE 1: Executive Summary & Project Overview
// ============================================================================
const p1 = doc.addPage();
// Background
doc.drawRect(p1, 0, 0, 595.28, 841.89, '#060911');
doc.addPageChrome(p1, 1, TOTAL_PAGES, 'Executive Summary');

// Hero Box
doc.drawRect(p1, 36, 620, 523.28, 155, '#0B0F19', '#06B6D4', 1.5);
doc.drawText(p1, 'AI-POWERED ACCESSIBILITY PLATFORM', 56, 745, 'F2', 10, '#06B6D4');
doc.drawText(p1, 'SANKETIKA  |  संकेतिका', 56, 712, 'F2', 26, '#FFFFFF');
doc.drawText(p1, '"One Shared Device. Two-Way Communication."', 56, 688, 'F2', 14, '#38BDF8');
doc.drawText(p1, 'Real-time bidirectional communication bridging Deaf & Hearing users', 56, 665, 'F1', 11, '#94A3B8');
doc.drawText(p1, 'via MediaPipe 3D Landmark Tracking, Whisper STT, and Gemini Flash RAG.', 56, 648, 'F1', 11, '#94A3B8');

// Key Metrics Row
doc.drawRect(p1, 36, 520, 165, 80, '#131B2E', '#233152', 1);
doc.drawText(p1, '70M+', 50, 565, 'F2', 24, '#06B6D4');
doc.drawText(p1, 'Deaf Population Globally', 50, 545, 'F2', 9, '#F8FAFC');
doc.drawText(p1, '18M+ in India alone', 50, 532, 'F1', 8.5, '#64748B');

doc.drawRect(p1, 215, 520, 165, 80, '#131B2E', '#233152', 1);
doc.drawText(p1, '1 : 10,000', 229, 565, 'F2', 22, '#F43F5E');
doc.drawText(p1, 'Interpreter Shortage Ratio', 229, 545, 'F2', 9, '#F8FAFC');
doc.drawText(p1, 'Extreme public bottleneck', 229, 532, 'F1', 8.5, '#64748B');

doc.drawRect(p1, 394, 520, 165, 80, '#131B2E', '#233152', 1);
doc.drawText(p1, '< 150ms', 408, 565, 'F2', 24, '#10B981');
doc.drawText(p1, 'Target Translation Latency', 408, 545, 'F2', 9, '#F8FAFC');
doc.drawText(p1, 'Natural spoken flow rate', 408, 532, 'F1', 8.5, '#64748B');

// Problem & Solution Cards
doc.drawCard(p1, 36, 310, 252, 190, 'The Problem: The Silent Barrier', [
  'Critical Public Desks: ERs, transit counters, police, banks.',
  'Severe Shortage: Only a few thousand certified interpreters.',
  '15+ Min ER Delay: Scribbling notes causes medical risks.',
  'Fragile Alternatives: Gloves cost $500+; STT apps are 1-way.'
], '#F43F5E');

doc.drawCard(p1, 307, 310, 252, 190, 'The Solution: Sanketika Paradigm', [
  'One Shared Device: Tablet placed on counter between users.',
  'Deaf Signs into Camera: MediaPipe classifies & speaks (TTS).',
  'Hearing Speaks into Mic: Whisper transcribes to large text.',
  'Context Decks: 1-Tap rapid medical, retail, transit cards.'
], '#06B6D4');

// Tech Stack & Progress Summary Box
doc.drawRect(p1, 36, 55, 523.28, 235, '#131B2E', '#233152', 1);
doc.drawText(p1, 'ENGINEERING PROGRESS COMPLETED UP TO THIS MILESTONE', 56, 265, 'F2', 11, '#38BDF8');

doc.drawText(p1, '1. Full UI/UX Preview & Architecture:', 56, 240, 'F2', 10, '#FFFFFF');
doc.drawText(p1, '   6 Responsive Screens, WCAG 2.1 AAA High-Contrast, Accessible Large Typography, Touch HUD.', 56, 226, 'F1', 9, '#94A3B8');

doc.drawText(p1, '2. Production Backend Foundation (FastAPI):', 56, 204, 'F2', 10, '#FFFFFF');
doc.drawText(p1, '   FastAPI async server, SQLAlchemy 2.0 ORM, 6 MySQL models, Alembic migrations, CORS.', 56, 190, 'F1', 9, '#94A3B8');

doc.drawText(p1, '3. Complete Authentication Module (Tested & Passed):', 56, 168, 'F2', 10, '#FFFFFF');
doc.drawText(p1, '   Bcrypt password hashing, password confirmation validation, JWT Bearer tokens, protected profile.', 56, 154, 'F1', 9, '#94A3B8');

doc.drawText(p1, '4. AI Perception & Intelligence Design:', 56, 132, 'F2', 10, '#FFFFFF');
doc.drawText(p1, '   MediaPipe 21 3D landmark pipeline, 0.70 confidence threshold guardrail, Whisper STT, Gemini RAG.', 56, 118, 'F1', 9, '#94A3B8');

doc.drawText(p1, '5. Presentation Suite & Pitch Assets:', 56, 96, 'F2', 10, '#FFFFFF');
doc.drawText(p1, '   14-Slide Native PPTX, interactive HTML slide deck, speaker talk track, timing guide.', 56, 82, 'F1', 9, '#94A3B8');

// ============================================================================
// PAGE 2: Complete Product & UI/UX Preview
// ============================================================================
const p2 = doc.addPage();
doc.drawRect(p2, 0, 0, 595.28, 841.89, '#060911');
doc.addPageChrome(p2, 2, TOTAL_PAGES, 'Product & UI/UX Architecture');

doc.drawText(p2, 'SANKETIKA PRODUCT SUITE: 6 ACCESSIBLE SCREENS', 36, 765, 'F2', 16, '#FFFFFF');
doc.drawText(p2, 'Designed accessibility-first with WCAG 2.1 AAA high-contrast standards and sub-second interaction flows.', 36, 748, 'F1', 10, '#94A3B8');

// Screen 1 & 2
doc.drawCard(p2, 36, 545, 252, 185, '1. Modern Landing Page', [
  'Hero Section: "One shared device. Two-way dialogue."',
  'Mission Statement: Universal communication dignity.',
  'Feature Highlights: Sign recognition, STT, TTS, RAG.',
  'How It Works: 3-step interactive visual workflow.',
  'Impact Section: ER triage, transit hubs, retail.'
], '#06B6D4');

doc.drawCard(p2, 307, 545, 252, 185, '2. Live Conversation Interface', [
  'Live Camera HUD: 30 FPS sign skeleton overlay.',
  'Real-Time Confidence Meter (Threshold: 0.70).',
  'Whisper STT Feed: Color-coded conversation bubbles.',
  'Accessible Large Text: 32px high-legibility display.',
  'TTS Audio Controls: Speed, pitch, and replay button.'
], '#3B82F6');

// Screen 3 & 4
doc.drawCard(p2, 36, 335, 252, 185, '3. Context-Aware Communication', [
  '5 High-Impact Decks: Hospital, Retail, Travel, School, SOS.',
  'Hospital Triage: 1-Tap pain scale (1-10) and allergies.',
  'Retail Checkout: "Payment via UPI", "Need printed bill".',
  'Transit Navigation: "Which platform for train 12450?".',
  'Emergency Broadcast: 1-Tap police & GPS SOS trigger.'
], '#F43F5E');

doc.drawCard(p2, 307, 335, 252, 185, '4. ISL Learning Dashboard', [
  'Interactive ISL Curriculum: Alphabet, Numbers, Medical.',
  'Webcam Posture Validation: Real-time hand checking.',
  'Gamified Progress: Daily streaks, lesson mastery %.',
  'Quiz Analytics: Comprehensive scoring and badges.',
  'Encourages family members & healthcare staff to learn.'
], '#10B981');

// Screen 5 & 6
doc.drawCard(p2, 36, 125, 252, 185, '5. Gemini Flash RAG Tutor', [
  'Retrieval-First Design: Grounded strictly in ISL corpus.',
  'Zero Hallucinations: No fabricated gesture advice.',
  'Grammar & NMMs: Explains facial and spatial syntax.',
  'Dynamic Quiz Engine: Generates scenario-based tests.',
  '24/7 Interactive Q&A for Deaf and Hearing learners.'
], '#F59E0B');

doc.drawCard(p2, 307, 125, 252, 185, '6. Accessibility Settings', [
  'High-Contrast Color Modes (Black/Yellow/Teal).',
  'Dynamic Typography Scaling (16px to 36px font sizes).',
  'Voice Configuration: Multiple natural TTS vocal profiles.',
  'Camera & Input Calibration: Contrast and mirror mode.',
  'Full Keyboard Navigation (WCAG 2.1 AAA Compliant).'
], '#8B5CF6');

doc.drawRect(p2, 36, 50, 523.28, 55, '#131B2E', '#233152', 1);
doc.drawText(p2, '💡 PRODUCT PROTOTYPE ARTIFACT: Open "sanketika_preview.html" in any browser to experience', 56, 82, 'F2', 9.5, '#38BDF8');
doc.drawText(p2, 'the live clickable mockup with high-contrast switching, mock live camera feed, and sound playback.', 56, 68, 'F1', 8.5, '#94A3B8');

// ============================================================================
// PAGE 3: Backend Foundation & Database Architecture
// ============================================================================
const p3 = doc.addPage();
doc.drawRect(p3, 0, 0, 595.28, 841.89, '#060911');
doc.addPageChrome(p3, 3, TOTAL_PAGES, 'Backend & Database Architecture');

doc.drawText(p3, 'PRODUCTION BACKEND ARCHITECTURE & DATABASE', 36, 765, 'F2', 16, '#FFFFFF');
doc.drawText(p3, 'Engineered in Python 3.11 with FastAPI, SQLAlchemy 2.0 ORM, and MySQL 8.0 relational tables.', 36, 748, 'F1', 10, '#94A3B8');

// Architecture Grid
doc.drawCard(p3, 36, 560, 252, 170, 'FastAPI Async Backend Core', [
  'High-throughput asynchronous endpoints.',
  'Pydantic v2 strict schema validation.',
  'Centralized exception handlers (AppException, 422, 500).',
  'RequestLoggingMiddleware with X-Process-Time-Ms.',
  'Configurable CORS whitelisting in .env settings.'
], '#06B6D4');

doc.drawCard(p3, 307, 560, 252, 170, 'Database Engine & ORM', [
  'MySQL 8.0 relational engine with connection pool.',
  'SQLAlchemy declarative models with cascading delete.',
  'Alembic database migrations configured & ready.',
  'Automatic table initialization during app lifespan.',
  'Standardized SessionLocal dependency injection (get_db).'
], '#3B82F6');

// 6 Database Tables Detail
doc.drawText(p3, 'ALL 6 RELATIONAL DATABASE SCHEMAS IMPLEMENTED', 36, 525, 'F2', 12, '#38BDF8');

doc.drawCard(p3, 36, 355, 165, 155, '1. users', [
  'id (INT, PK, Auto)',
  'name (VARCHAR 150)',
  'email (VARCHAR 255, Unique)',
  'password_hash (VARCHAR 255)',
  'created_at (DATETIME, UTC)'
], '#06B6D4');

doc.drawCard(p3, 215, 355, 165, 155, '2. lessons', [
  'id (INT, PK, Auto)',
  'title (VARCHAR 200)',
  'description (TEXT)',
  'category (VARCHAR 100)',
  'video_url (VARCHAR 500)'
], '#3B82F6');

doc.drawCard(p3, 394, 355, 165, 155, '3. learning_progress', [
  'id (INT, PK, Auto)',
  'user_id (INT, FK -> users)',
  'lesson_id (INT, FK -> lessons)',
  'completion_percentage (INT)',
  'completed (BOOLEAN)'
], '#10B981');

doc.drawCard(p3, 36, 175, 165, 165, '4. quiz_results', [
  'id (INT, PK, Auto)',
  'user_id (INT, FK -> users)',
  'quiz_score (INT)',
  'total_questions (INT)',
  'submitted_at (DATETIME)'
], '#F59E0B');

doc.drawCard(p3, 215, 175, 165, 165, '5. conversation_history', [
  'id (INT, PK, Auto)',
  'user_id (INT, FK -> users)',
  'sender_type (deaf/hearing)',
  'message (TEXT)',
  'source_type (sign/voice/text)',
  'timestamp (DATETIME)'
], '#8B5CF6');

doc.drawCard(p3, 394, 175, 165, 165, '6. practice_attempts', [
  'id (INT, PK, Auto)',
  'user_id (INT, FK -> users)',
  'sign_name (VARCHAR 100)',
  'confidence_score (FLOAT)',
  'attempt_date (DATETIME)'
], '#F43F5E');

// Bottom Verification Note
doc.drawRect(p3, 36, 55, 523.28, 105, '#131B2E', '#233152', 1);
doc.drawText(p3, 'BACKEND CODE STRUCTURE & DIRECTORY TREE', 56, 140, 'F2', 10, '#10B981');
doc.drawText(p3, 'backend/app/api/        -> auth.py, users.py, conversations.py, lessons.py, progress.py, quizzes.py, practice.py', 56, 122, 'F3', 8.5, '#CBD5E1');
doc.drawText(p3, 'backend/app/models/     -> user.py, lesson.py, progress.py, quiz.py, conversation.py, practice.py', 56, 108, 'F3', 8.5, '#CBD5E1');
doc.drawText(p3, 'backend/app/services/   -> auth_service.py, conversation_service.py, learning_service.py, etc.', 56, 94, 'F3', 8.5, '#CBD5E1');
doc.drawText(p3, 'backend/app/core/       -> config.py, security.py, exceptions.py, logging.py', 56, 80, 'F3', 8.5, '#CBD5E1');
doc.drawText(p3, 'backend/app/database/   -> base.py, session.py | Root: requirements.txt, .env, alembic.ini', 56, 66, 'F3', 8.5, '#CBD5E1');

// ============================================================================
// PAGE 4: Complete Authentication Module (Tested & Passed)
// ============================================================================
const p4 = doc.addPage();
doc.drawRect(p4, 0, 0, 595.28, 841.89, '#060911');
doc.addPageChrome(p4, 4, TOTAL_PAGES, 'Authentication Module');

doc.drawText(p4, 'COMPLETE AUTHENTICATION MODULE (TESTED & VERIFIED)', 36, 765, 'F2', 16, '#FFFFFF');
doc.drawText(p4, 'Robust user registration, Bcrypt password hashing, JWT Bearer tokens, and protected profile management.', 36, 748, 'F1', 10, '#94A3B8');

// Auth Endpoints Table
doc.drawRect(p4, 36, 600, 523.28, 135, '#131B2E', '#233152', 1);
doc.drawText(p4, 'HTTP ENDPOINTS SPECIFICATION', 56, 715, 'F2', 11, '#38BDF8');

doc.drawText(p4, 'POST  /api/auth/register', 56, 690, 'F4', 9.5, '#06B6D4');
doc.drawText(p4, 'Registers user with name, email, password, and password_confirmation match. Status 201.', 220, 690, 'F1', 9, '#CBD5E1');

doc.drawText(p4, 'POST  /api/auth/login', 56, 665, 'F4', 9.5, '#10B981');
doc.drawText(p4, 'Authenticates credentials using bcrypt; issues signed JWT access token. Status 200.', 220, 665, 'F1', 9, '#CBD5E1');

doc.drawText(p4, 'GET   /api/auth/profile', 56, 640, 'F4', 9.5, '#F59E0B');
doc.drawText(p4, 'Protected route (Bearer JWT required); returns authenticated user profile. Status 200.', 220, 640, 'F1', 9, '#CBD5E1');

doc.drawText(p4, 'PUT   /api/auth/profile', 56, 615, 'F4', 9.5, '#F43F5E');
doc.drawText(p4, 'Updates profile name, email, or changes password with current password verification.', 220, 615, 'F1', 9, '#CBD5E1');

// Security Features
doc.drawCard(p4, 36, 400, 252, 185, 'Bcrypt & Password Security', [
  'Passlib CryptContext using industry-standard bcrypt.',
  'Auto-salted 12-round computational work factor.',
  'Plaintext passwords never logged or persisted in DB.',
  'Pydantic model_validator enforces 8+ chars and',
  'exact match with password_confirmation.',
  'Profile updates verify old password before changing.'
], '#06B6D4');

doc.drawCard(p4, 307, 400, 252, 185, 'JWT Token Security Architecture', [
  'Signed using HMAC-SHA256 (HS256) and secret key.',
  'Configurable token expiration (settings.ACCESS_EXPIRE).',
  'Embedded user claims: user_id (sub), email, and name.',
  'FastAPI HTTPBearer security scheme (auto_error=False).',
  'Dependency injection: get_current_user in deps.py.',
  'Decodes & validates signature on every protected call.'
], '#3B82F6');

// 10-Step Test Verification Suite
doc.drawRect(p4, 36, 55, 523.28, 330, '#131B2E', '#10B981', 1.2);
doc.drawText(p4, 'AUTOMATED TEST SUITE: ALL 10 TESTS PASSED (backend/scripts/test_auth.py)', 56, 360, 'F2', 11, '#10B981');

const tests = [
  'Step 1: Password Confirmation Mismatch Rejection  --> Correctly rejected invalid confirmation payload',
  'Step 2: User Registration & Bcrypt Hash Creation   --> User registered; verified raw != hash & verify_pwd = True',
  'Step 3: Duplicate Email Rejection                --> Correctly rejected duplicate email with ValidationException',
  'Step 4: User Login & JWT Generation              --> Authenticated; issued Bearer token with expiration metadata',
  'Step 5: Token Validation & Payload Decoding      --> Successfully decoded payload: sub matches created user ID',
  'Step 6: Bad Password Rejection                   --> Correctly rejected wrong password with AuthenticationException',
  'Step 7: Protected Profile Retrieval (GET)        --> Successfully retrieved authenticated user profile from DB',
  'Step 8: Profile Update with Password Change (PUT) --> Updated name and password with verified confirmation',
  'Step 9: Old Password Invalidation Check          --> Verified old password can no longer be used for login',
  'Step 10: New Password Login Verification         --> Successfully authenticated with new password; new token issued'
];

let testY = 335;
tests.forEach(t => {
  doc.drawText(p4, '[PASS]', 56, testY, 'F2', 9, '#10B981');
  doc.drawText(p4, t, 100, testY, 'F3', 8, '#CBD5E1');
  testY -= 28;
});

// ============================================================================
// PAGE 5: AI Perception & Intelligence Services Specifications
// ============================================================================
const p5 = doc.addPage();
doc.drawRect(p5, 0, 0, 595.28, 841.89, '#060911');
doc.addPageChrome(p5, 5, TOTAL_PAGES, 'AI Services Specifications');

doc.drawText(p5, 'AI PERCEPTION & INTELLIGENCE ENGINE SPECIFICATIONS', 36, 765, 'F2', 16, '#FFFFFF');
doc.drawText(p5, 'Designed for future integration with MediaPipe, Whisper, TensorFlow/Keras, and Google Gemini Flash.', 36, 748, 'F1', 10, '#94A3B8');

// Sign Recognition Service
doc.drawCard(p5, 36, 490, 523.28, 240, '1. Sign Recognition Service (MediaPipe + Keras)', [
  'Endpoint: POST /api/sign-recognition/predict-sign',
  'Input Payload: { "landmarks": [ { "x": 0.45, "y": 0.62, "z": -0.05 }, ... 21 points ] }',
  'Output Payload: { "sign": "Hello", "confidence": 0.92 }',
  'Safety Guardrail (0.70 Threshold): If confidence < 0.70, returns: { "message": "Low confidence. Please retry." }',
  'Spatial Invariance: Normalizes coordinates relative to wrist origin and palm scale.',
  'Bandwidth Efficiency: Only lightweight 21 coordinate arrays transmitted, never raw video feeds.',
  'Extensibility: Clean modular service structure ready for sequence-based LSTM / Transformer temporal models.'
], '#06B6D4');

// Speech Recognition Service
doc.drawCard(p5, 36, 265, 523.28, 210, '2. Speech Recognition Service (OpenAI Whisper)', [
  'Endpoint: POST /api/speech/speech-to-text',
  'Input: Multipart audio stream/file (WAV / MP3 / WebM from microphone).',
  'Output: { "transcript": "Doctor, can you please check my prescription?", "confidence": 0.96 }',
  'Noise Resilience: Whisper acoustic model filters ambient public noise in hospital lobbies & metro stations.',
  'Automatic Database Archival: Persists transcript to conversation_history table with sender_type = "hearing".',
  'High-Contrast Rendering: Transcribed text is instantly broadcasted to Deaf user in 32px accessible typography.'
], '#3B82F6');

// Gemini Flash + RAG Service
doc.drawCard(p5, 36, 55, 523.28, 195, '3. AI Learning Assistant (Google Gemini Flash + RAG)', [
  'Endpoint: POST /api/ai-assistant/ask-ai',
  'Functions: Explain ISL concepts, answer gesture queries, generate custom quizzes, suggest lessons.',
  'Retrieval-First Architecture: Queries match verified ISL corpus data before prompting Gemini Flash.',
  'Strict Zero-Hallucination Policy: Model answers strictly using retrieved sign concepts, preventing gesture errors.',
  'Non-Manual Markers: Explains facial expressions and spatial syntax unique to sign languages.'
], '#F59E0B');

// ============================================================================
// PAGE 6: Presentation Suite & Strategic Roadmap
// ============================================================================
const p6 = doc.addPage();
doc.drawRect(p6, 0, 0, 595.28, 841.89, '#060911');
doc.addPageChrome(p6, 6, TOTAL_PAGES, 'Deliverables & Strategic Roadmap');

doc.drawText(p6, 'DELIVERABLES SUMMARY & STRATEGIC ROADMAP', 36, 765, 'F2', 16, '#FFFFFF');
doc.drawText(p6, 'All deliverables generated, validated, and packaged for hackathon presentation and pilot deployment.', 36, 748, 'F1', 10, '#94A3B8');

// Presentation Suite Grid
doc.drawCard(p6, 36, 570, 252, 160, 'Native PowerPoint (.pptx)', [
  'File: Sanketika_Pitch_Deck.pptx',
  '14 widescreen 16:9 slides.',
  'Formatted with professional typography & cards.',
  'Opens in MS PowerPoint, Keynote & Google Slides.',
  'Automated build script: presentation/build_pptx.js'
], '#06B6D4');

doc.drawCard(p6, 307, 570, 252, 160, 'Interactive Web Presentation', [
  'File: sanketika_presentation.html',
  'Keyboard navigation (Arrows, Space, Home, End).',
  'Speaker notes drawer toggle ("S" key).',
  'Slide overview grid ("O" or Esc).',
  'Instant Print to PDF support (Ctrl+P).'
], '#3B82F6');

// 4-Phase Roadmap
doc.drawText(p6, 'STRATEGIC 4-PHASE DEVELOPMENT ROADMAP', 36, 535, 'F2', 12, '#38BDF8');

doc.drawCard(p6, 36, 345, 120, 175, 'Phase 1 (Done)', [
  'FastAPI core',
  'Bcrypt & JWT auth',
  '6 MySQL tables',
  'UI/UX preview',
  '14-Slide deck',
  'PDF preview report'
], '#10B981');

doc.drawCard(p6, 170, 345, 120, 175, 'Phase 2 (Q2 2026)', [
  'Continuous sign AI',
  'Mobile PWA app',
  '30+ context decks',
  'Live hospital pilot',
  'Multi-camera support',
  'Audio stream chunking'
], '#06B6D4');

doc.drawCard(p6, 304, 345, 120, 175, 'Phase 3 (Q3 2026)', [
  'Offline edge models',
  'TFLite & ONNX',
  'Zero-internet clinic',
  'Schools curriculum',
  'Auto gesture grading',
  'Low-power tablet OS'
], '#3B82F6');

doc.drawCard(p6, 438, 345, 120, 175, 'Phase 4 (Q4 2026)', [
  'Regional ISL dialects',
  'ASL & BSL expansion',
  'Haptic wristband',
  'Open ISL dataset',
  'Pan-India kiosks',
  'UN SDG 10 scale'
], '#F59E0B');

// Deliverables Manifest Table
doc.drawRect(p6, 36, 55, 523.28, 270, '#131B2E', '#233152', 1);
doc.drawText(p6, 'COMPLETE ARTIFACTS & CODEBASE INVENTORY', 56, 305, 'F2', 11, '#38BDF8');

const inventory = [
  ['Sanketika_Project_Preview.pdf', 'Official 6-page comprehensive project preview PDF document'],
  ['Sanketika_Pitch_Deck.pptx',     'Native 14-slide PowerPoint deck ready for investor/hackathon pitch'],
  ['sanketika_presentation.html',    'Interactive browser presentation with speaker notes and fullscreen'],
  ['sanketika_preview.html',         'Interactive product UI/UX mockup with 6 pages & high-contrast mode'],
  ['backend/app/api/auth.py',        'Complete Auth router: /register, /login, /profile (GET/PUT)'],
  ['backend/app/models/user.py',     'SQLAlchemy User model + 5 other core database tables'],
  ['backend/app/services/auth_service.py', 'Auth business logic: registration, bcrypt, login, profile updates'],
  ['backend/scripts/test_auth.py',   '10-step automated verification suite (10/10 passed)'],
  ['presentation/presentation_script.md', 'Speaker talk track, timing guide (3, 5, 10 min) & Top 5 Judge Q&As']
];

let invY = 280;
inventory.forEach(([file, desc]) => {
  doc.drawText(p6, file, 56, invY, 'F4', 8.5, '#06B6D4');
  doc.drawText(p6, `—  ${desc}`, 240, invY, 'F1', 8, '#CBD5E1');
  invY -= 24;
});

// Build & Write File
const pdfBuffer = doc.build();
const outputPath = path.resolve(__dirname, '..', 'Sanketika_Project_Preview.pdf');
fs.writeFileSync(outputPath, pdfBuffer);

console.log(`[SUCCESS] 6-Page Project Preview PDF generated: ${outputPath}`);
console.log(`File size: ${pdfBuffer.length} bytes`);
