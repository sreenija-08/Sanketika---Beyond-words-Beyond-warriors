const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const OUTPUT_DIR = path.join(__dirname, 'temp_pptx');
const PPTX_OUTPUT = path.resolve(__dirname, '..', 'Sanketika_Pitch_Deck.pptx');

// Cleanup previous temp dir
if (fs.existsSync(OUTPUT_DIR)) {
  fs.rmSync(OUTPUT_DIR, { recursive: true, force: true });
}

// Helper to write files
function writeXML(relPath, content) {
  const fullPath = path.join(OUTPUT_DIR, relPath);
  fs.mkdirSync(path.dirname(fullPath), { recursive: true });
  fs.writeFileSync(fullPath, content.trim(), 'utf8');
}

// 1. [Content_Types].xml
let contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
`;

for (let i = 1; i <= 14; i++) {
  contentTypes += `  <Override PartName="/ppt/slides/slide${i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>\n`;
}
contentTypes += `</Types>`;
writeXML('[Content_Types].xml', contentTypes);

// 2. _rels/.rels
writeXML('_rels/.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>`);

// 3. docProps/core.xml
writeXML('docProps/core.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>Sanketika — Pitch Deck</dc:title>
  <dc:subject>AI-Powered Accessibility Platform for Deaf and Hard-of-Hearing</dc:subject>
  <dc:creator>Sanketika Team</dc:creator>
  <cp:lastModifiedBy>Sanketika Team</cp:lastModifiedBy>
</cp:coreProperties>`);

// 4. docProps/app.xml
writeXML('docProps/app.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <TotalTime>0</TotalTime>
  <Words>0</Words>
  <Application>Microsoft PowerPoint</Application>
  <PresentationFormat>Widescreen</PresentationFormat>
  <Paragraphs>0</Paragraphs>
  <Slides>14</Slides>
  <Notes>0</Notes>
  <HiddenSlides>0</HiddenSlides>
  <MMClips>0</MMClips>
  <ScaleCrop>false</ScaleCrop>
  <HeadingPairs>
    <vt:vector size="2" baseType="variant">
      <vt:variant><vt:lpstr>Theme</vt:lpstr></vt:variant>
      <vt:variant><vt:i4>1</vt:i4></vt:variant>
    </vt:vector>
  </HeadingPairs>
  <TitlesOfParts>
    <vt:vector size="1" baseType="lpstr">
      <vt:lpstr>Office Theme</vt:lpstr>
    </vt:vector>
  </TitlesOfParts>
  <Company>Sanketika</Company>
  <LinksUpToDate>false</LinksUpToDate>
  <SharedDoc>false</SharedDoc>
  <HyperlinksChanged>false</HyperlinksChanged>
  <AppVersion>16.0000</AppVersion>
</Properties>`);

// 5. ppt/presentation.xml
let presXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
`;
for (let i = 1; i <= 14; i++) {
  presXml += `    <p:sldId id="${255 + i}" r:id="rId${i + 1}"/>\n`;
}
presXml += `  </p:sldIdLst>
  <p:sldSz cx="12192000" cy="6858000" type="screen16x9"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>`;
writeXML('ppt/presentation.xml', presXml);

// 6. ppt/_rels/presentation.xml.rels
let presRelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
`;
for (let i = 1; i <= 14; i++) {
  presRelsXml += `  <Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide${i}.xml"/>\n`;
}
presRelsXml += `</Relationships>`;
writeXML('ppt/_rels/presentation.xml.rels', presRelsXml);

// 7. ppt/theme/theme1.xml
writeXML('ppt/theme/theme1.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Sanketika Dark High Contrast">
  <a:themeElements>
    <a:clrScheme name="Sanketika">
      <a:dk1><a:srgbClr val="0B0F19"/></a:dk1>
      <a:lt1><a:srgbClr val="F8FAFC"/></a:lt1>
      <a:dk2><a:srgbClr val="131B2E"/></a:dk2>
      <a:lt2><a:srgbClr val="E2E8F0"/></a:lt2>
      <a:accent1><a:srgbClr val="06B6D4"/></a:accent1>
      <a:accent2><a:srgbClr val="3B82F6"/></a:accent2>
      <a:accent3><a:srgbClr val="10B981"/></a:accent3>
      <a:accent4><a:srgbClr val="F59E0B"/></a:accent4>
      <a:accent5><a:srgbClr val="F43F5E"/></a:accent5>
      <a:accent6><a:srgbClr val="8B5CF6"/></a:accent6>
      <a:hlink><a:srgbClr val="38BDF8"/></a:hlink>
      <a:folHlink><a:srgbClr val="818CF8"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="Sanketika">
      <a:majorFont><a:latin typeface="Plus Jakarta Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>
      <a:minorFont><a:latin typeface="Plus Jakarta Sans"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="Office">
      <a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
      <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="25400"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="38100"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
</a:theme>`);

// 8. ppt/slideMasters/slideMaster1.xml
writeXML('ppt/slideMasters/slideMaster1.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst>
    <p:sldLayoutId id="2147483649" r:id="rId1"/>
  </p:sldLayoutIdLst>
</p:sldMaster>`);

// ppt/slideMasters/_rels/slideMaster1.xml.rels
writeXML('ppt/slideMasters/_rels/slideMaster1.xml.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>`);

// 9. ppt/slideLayouts/slideLayout1.xml
writeXML('ppt/slideLayouts/slideLayout1.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>`);

// ppt/slideLayouts/_rels/slideLayout1.xml.rels
writeXML('ppt/slideLayouts/_rels/slideLayout1.xml.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>`);

// Helper to escape XML
function escapeXml(unsafe) {
  return unsafe.replace(/[<>&'"]/g, c => {
    switch (c) {
      case '<': return '&lt;';
      case '>': return '&gt;';
      case '&': return '&amp;';
      case '\'': return '&apos;';
      case '"': return '&quot;';
    }
  });
}

// EMU Helpers
const INCH = 914400;

function createShape(id, name, x, y, cx, cy, fillHex, lineHex, paragraphs) {
  let shapeXml = `
      <p:sp>
        <p:nvSpPr>
          <p:cNvPr id="${id}" name="${name}"/>
          <p:cNvSpPr/>
          <p:nvPr/>
        </p:nvSpPr>
        <p:spPr>
          <a:xfrm>
            <a:off x="${Math.round(x)}" y="${Math.round(y)}"/>
            <a:ext cx="${Math.round(cx)}" cy="${Math.round(cy)}"/>
          </a:xfrm>
          <a:prstGeom prst="roundRect">
            <a:avLst><a:gd name="adj" fmla="val 2500"/></a:avLst>
          </a:prstGeom>
          ${fillHex ? `<a:solidFill><a:srgbClr val="${fillHex}"/></a:solidFill>` : '<a:noFill/>'}
          ${lineHex ? `<a:ln w="19050"><a:solidFill><a:srgbClr val="${lineHex}"/></a:solidFill></a:ln>` : '<a:ln><a:noFill/></a:ln>'}
        </p:spPr>
        <p:txBody>
          <a:bodyPr rtlCol="0" anchor="t" tIns="182880" bIns="182880" lIns="228600" rIns="228600"/>
          <a:lstStyle/>`;

  paragraphs.forEach(p => {
    shapeXml += `
          <a:p>
            <a:pPr algn="${p.align || 'l'}" ${p.spaceBefore ? `spcBfr="${p.spaceBefore}"` : ''} ${p.spaceAfter ? `spcAft="${p.spaceAfter}"` : ''}/>
            <a:r>
              <a:rPr lang="en-US" sz="${p.size || 1400}" b="${p.bold ? 1 : 0}">
                <a:solidFill><a:srgbClr val="${p.color || 'FFFFFF'}"/></a:solidFill>
              </a:rPr>
              <a:t>${escapeXml(p.text)}</a:t>
            </a:r>
          </a:p>`;
  });

  shapeXml += `
        </p:txBody>
      </p:sp>`;
  return shapeXml;
}

// Slide Definitions
const slidesData = [
  // 1: Hero
  {
    tag: "AI ACCESSIBILITY PLATFORM",
    title: "SANKETIKA (संकेतिका)",
    subtitle: "One Shared Device. Two-Way Communication.",
    cards: [
      {
        title: "Platform Mission",
        color: "06B6D4",
        bullets: [
          "Real-time bidirectional communication bridging Deaf & Hearing users.",
          "Natural sign language recognition paired with speech synthesis.",
          "Zero proprietary hardware: works on standard consumer laptops, tablets, and kiosks.",
          "Grounded ISL learning platform powered by Google Gemini Flash & RAG."
        ]
      },
      {
        title: "Core Technologies",
        color: "3B82F6",
        bullets: [
          "Computer Vision: MediaPipe 21 3D Hand Landmarks & Spatial Normalization.",
          "Speech AI: Whisper Multilingual Speech-to-Text.",
          "Backend: Python 3.11, FastAPI (Async), SQLAlchemy 2.0 ORM.",
          "Database & Security: MySQL 8.0, JWT Bearer Tokens, Bcrypt Password Hashing."
        ]
      }
    ]
  },
  // 2: Problem
  {
    tag: "THE CHALLENGE",
    title: "The Silent Barrier in Everyday Public Life",
    subtitle: "70M+ Deaf individuals struggle in hospitals, transit, and civic desks.",
    cards: [
      {
        title: "70M+ Population",
        color: "F43F5E",
        bullets: [
          "Over 70 million Deaf people globally; 18M+ in India alone.",
          "Sign language (ISL/ASL) is their native language, not written text.",
          "Severe shortage: 1 interpreter per 10,000 Deaf individuals."
        ]
      },
      {
        title: "Critical Public Spaces",
        color: "F43F5E",
        bullets: [
          "Hospitals & ER: Clinical misdiagnoses and agonizing triage delays.",
          "Transit Stations: Missed announcements, delayed trains, ticket barriers.",
          "Banking & Police: Vulnerability and complete dependence on family escorts."
        ]
      },
      {
        title: "The Human Cost",
        color: "F59E0B",
        bullets: [
          "Pen-and-paper writing takes 15+ minutes and breaks during emergencies.",
          "Persistent social anxiety, loss of personal autonomy, and isolation.",
          "Lack of spontaneous, accessible two-way communication."
        ]
      }
    ]
  },
  // 3: Gap
  {
    tag: "MARKET GAP",
    title: "Why Existing Solutions Fall Short",
    subtitle: "Fragmented tools fail to provide natural, two-way spontaneous communication.",
    cards: [
      {
        title: "Human Interpreters",
        color: "F43F5E",
        bullets: [
          "Exorbitant cost ($50 to $100 per hour).",
          "Requires days of advance scheduling.",
          "Impossible for everyday grocery shopping or unexpected ER visits."
        ]
      },
      {
        title: "Speech-to-Text Apps",
        color: "F43F5E",
        bullets: [
          "One-way only (Hearing speaks -> Deaf reads).",
          "Cannot recognize or translate sign language back to voice.",
          "Deaf individual is forced to type laboriously on a small screen."
        ]
      },
      {
        title: "Hardware Sensor Gloves",
        color: "F59E0B",
        bullets: [
          "Bulky, fragile, and cost $500 to $1,000+.",
          "Requires proprietary sensors and constant recalibration.",
          "Uncomfortable and not accessible to the general public."
        ]
      }
    ]
  },
  // 4: Solution
  {
    tag: "OUR SOLUTION",
    title: "The Sanketika Paradigm: Two-Way Equal Dialogue",
    subtitle: "One shared device placed between two people bridges both worlds.",
    cards: [
      {
        title: "For the Deaf / Speech-Impaired User",
        color: "06B6D4",
        bullets: [
          "Signs naturally in front of a standard webcam or tablet camera.",
          "MediaPipe tracks 21 3D hand keypoints in real time.",
          "Synthesizes natural Text-to-Speech (TTS) audio for the hearing person.",
          "Instant tap-to-sign context cards for medical triage and emergencies."
        ]
      },
      {
        title: "For the Hearing Counterparty (Doctor, Cashier)",
        color: "3B82F6",
        bullets: [
          "Zero sign language knowledge needed: simply speak naturally.",
          "Whisper STT converts spoken words into clear text.",
          "High-contrast 32px accessible typography displayed on screen.",
          "Full conversation history logged in database for audit and clarity."
        ]
      }
    ]
  },
  // 5: Architecture
  {
    tag: "TECHNICAL ARCHITECTURE",
    title: "End-to-End Production System Pipeline",
    subtitle: "4-tier modular architecture designed for sub-150ms roundtrip latency.",
    cards: [
      {
        title: "1. Input Tier",
        color: "06B6D4",
        bullets: [
          "Standard HD Webcam video stream (30+ FPS).",
          "16kHz audio capture from microphone.",
          "Device-agnostic browser interface."
        ]
      },
      {
        title: "2. Perception Tier",
        color: "3B82F6",
        bullets: [
          "MediaPipe 21 hand landmarks tracking.",
          "Spatial scale and wrist origin normalization.",
          "Whisper noise-filtered speech transcription."
        ]
      },
      {
        title: "3. Intelligence Tier",
        color: "10B981",
        bullets: [
          "TensorFlow/Keras sign classifier.",
          "Confidence safety engine (0.70 threshold).",
          "Gemini Flash RAG assistant."
        ]
      },
      {
        title: "4. Service & DB Tier",
        color: "F59E0B",
        bullets: [
          "FastAPI high-concurrency async endpoints.",
          "MySQL 8.0 relational schema (6 tables).",
          "JWT Bearer auth & Bcrypt hashing."
        ]
      }
    ]
  },
  // 6: Feature 1 Sign Recognition
  {
    tag: "CORE FEATURE #1",
    title: "Real-Time Sign Recognition Engine",
    subtitle: "3D landmark topology with strict safety guardrails for public settings.",
    cards: [
      {
        title: "MediaPipe Vision Pipeline",
        color: "06B6D4",
        bullets: [
          "21 topological 3D keypoints tracked per hand at 30+ frames/sec.",
          "Spatial Normalization: Coordinates translated relative to wrist origin.",
          "Invariant to camera distance, hand size, and skin tone.",
          "Transmits lightweight coordinate JSON payloads, not heavy video."
        ]
      },
      {
        title: "Confidence & Safety Guardrails",
        color: "3B82F6",
        bullets: [
          "Strict 70% confidence threshold (> 0.70) prevents medical misclassification.",
          "Graceful retry prompt when confidence < 0.70: 'Low confidence. Please retry.'",
          "On-screen visual skeleton guide provides instant feedback.",
          "Extensible architecture ready for continuous temporal sentence gestures."
        ]
      }
    ]
  },
  // 7: Feature 2 Speech & TTS
  {
    tag: "CORE FEATURE #2",
    title: "Two-Way Voice & Audio Synthesis",
    subtitle: "Closing the loop with Whisper Speech-to-Text and edge vocalization.",
    cards: [
      {
        title: "Whisper Speech-to-Text",
        color: "3B82F6",
        bullets: [
          "Noise-robust acoustic model tuned for busy public environments.",
          "High accuracy in hospital emergency rooms, metro stations, and markets.",
          "Automatic punctuation and capitalization for immediate visual clarity.",
          "Transcript automatically persisted to conversation history database."
        ]
      },
      {
        title: "Natural Voice Synthesis (TTS)",
        color: "06B6D4",
        bullets: [
          "Vocalizes recognized signs aloud so the hearing person can just listen.",
          "Hands-free experience: doctors and clerks continue their work without reading.",
          "Customizable speech rate, pitch, volume, and accent.",
          "Audio replay and mute controls ensure complete clarity."
        ]
      }
    ]
  },
  // 8: Feature 3 Context Decks
  {
    tag: "CORE FEATURE #3",
    title: "Context-Aware Communication Decks",
    subtitle: "Sub-second tap-to-sign phrase cards for high-urgency environments.",
    cards: [
      {
        title: "Hospital & Medical",
        color: "F43F5E",
        bullets: [
          "'Where does it hurt?'",
          "'I have severe chest pain'",
          "'Allergic to Penicillin'",
          "Visual 1-to-10 pain scale"
        ]
      },
      {
        title: "Retail & Transit",
        color: "06B6D4",
        bullets: [
          "'Payment via UPI / Card'",
          "'Which platform for train 12450?'",
          "'Do you have size M?'",
          "'Where is ticket counter?'"
        ]
      },
      {
        title: "Emergency SOS & Civic",
        color: "F59E0B",
        bullets: [
          "1-Tap Police, Fire, Ambulance broadcast",
          "Automated GPS location transmission",
          "'Submit KYC documents'",
          "'Need pension verification'"
        ]
      }
    ]
  },
  // 9: Feature 4 Learning & Gemini RAG
  {
    tag: "CORE FEATURE #4",
    title: "ISL Learning Dashboard & Gemini RAG Tutor",
    subtitle: "Bridges hearing family members and Deaf youth through gamified learning.",
    cards: [
      {
        title: "Gamified ISL Curriculum",
        color: "10B981",
        bullets: [
          "Structured learning modules: Alphabets, Numbers, Greetings, Medical ISL.",
          "Webcam posture validator highlights finger alignment errors in real time.",
          "Daily streak counter, lesson completion percentages, and certificates.",
          "Enables teachers and healthcare workers to master practical sign language."
        ]
      },
      {
        title: "Gemini Flash + RAG Assistant",
        color: "3B82F6",
        bullets: [
          "Retrieval-first architecture grounded strictly in verified ISL curriculum data.",
          "Zero hallucinations: answers only from verified gesture descriptions.",
          "Explains Non-Manual Markers (facial expressions) and spatial grammar.",
          "Dynamically generates interactive practice quizzes."
        ]
      }
    ]
  },
  // 10: Tech Stack
  {
    tag: "ENGINEERING FOUNDATION",
    title: "Production Tech Stack & Database Architecture",
    subtitle: "Robust backend engineering built for reliability and scale.",
    cards: [
      {
        title: "FastAPI Backend",
        color: "06B6D4",
        bullets: [
          "Python 3.11 runtime with async endpoints.",
          "Pydantic v2 schemas for strict payload validation.",
          "CORS whitelisting & request logging middleware.",
          "Centralized exception handling for clean error JSON."
        ]
      },
      {
        title: "MySQL 8.0 & SQLAlchemy",
        color: "3B82F6",
        bullets: [
          "6 relational tables: users, lessons, learning_progress, quiz_results, conversation_history, practice_attempts.",
          "Alembic database migrations for versioning.",
          "Bcrypt password hashing (auto salt).",
          "JWT Bearer authentication with token expiration."
        ]
      },
      {
        title: "AI & Computer Vision",
        color: "10B981",
        bullets: [
          "OpenCV video frame handling.",
          "MediaPipe landmark extraction (21 3D points).",
          "Whisper speech recognition model.",
          "Google Gemini Flash for RAG tutoring."
        ]
      }
    ]
  },
  // 11: Real-World Scenarios
  {
    tag: "REAL-WORLD IMPACT",
    title: "Transforming Public Interactions: Before vs. After",
    subtitle: "Replacing agonizing communication barriers with dignified autonomy.",
    cards: [
      {
        title: "Hospital ER Triage",
        color: "F43F5E",
        bullets: [
          "BEFORE: 15 minutes lost frantically scribbling on doctor's notepad; high risk of clinical error.",
          "WITH SANKETIKA: 45 seconds of fluid, real-time two-way dialogue with instant symptom translation."
        ]
      },
      {
        title: "Metro Station Ticket Counter",
        color: "06B6D4",
        bullets: [
          "BEFORE: Impatient clerks, long lines, and public embarrassment trying to gesture destination.",
          "WITH SANKETIKA: Independent, smooth ticket purchase completed in 20 seconds."
        ]
      },
      {
        title: "University Classroom",
        color: "10B981",
        bullets: [
          "BEFORE: Deaf student sits silently in back, unable to participate or ask questions.",
          "WITH SANKETIKA: Student signs questions into laptop; synthesized audio speaks to professor."
        ]
      }
    ]
  },
  // 12: Market & UN SDG
  {
    tag: "MARKET OPPORTUNITY",
    title: "Market Size & UN SDG Alignment",
    subtitle: "Sustainable B2G and B2B enterprise model driving measurable social impact.",
    cards: [
      {
        title: "B2G Civic Desks",
        color: "06B6D4",
        bullets: [
          "Government citizen centers, police stations, and post offices.",
          "Hospital emergency departments & railway station inquiry booths.",
          "Pre-installed hardware/software kiosk packages on annual SaaS license."
        ]
      },
      {
        title: "B2B Enterprise DEI",
        color: "3B82F6",
        bullets: [
          "Healthcare networks meeting accessibility mandates.",
          "Banks, airports, and retail chains creating inclusive customer desks.",
          "Corporate workplace accessibility tools."
        ]
      },
      {
        title: "UN SDG Alignment",
        color: "10B981",
        bullets: [
          "SDG 3 (Good Health): Eliminating life-threatening triage miscommunication.",
          "SDG 4 (Quality Education): Gamified ISL learning curriculum.",
          "SDG 10 (Reduced Inequalities): Equal civic participation."
        ]
      }
    ]
  },
  // 13: Roadmap
  {
    tag: "STRATEGIC ROADMAP",
    title: "Development Roadmap: Prototype to Nationwide Impact",
    subtitle: "Clear milestones for technology, edge deployment, and linguistic reach.",
    cards: [
      {
        title: "Phase 1 (Completed)",
        color: "10B981",
        bullets: [
          "FastAPI backend foundation",
          "JWT & Bcrypt authentication",
          "6 MySQL database schemas",
          "MediaPipe & Whisper pipeline",
          "Live interactive UI preview"
        ]
      },
      {
        title: "Phase 2 (Q2 2026)",
        color: "06B6D4",
        bullets: [
          "Continuous dynamic sentence sign AI",
          "Progressive Web App (PWA)",
          "30+ context scenario decks",
          "Pilot test in metro hospital ER"
        ]
      },
      {
        title: "Phase 3 (Q3 2026)",
        color: "3B82F6",
        bullets: [
          "Offline edge AI models (TFLite/ONNX)",
          "Zero-internet rural health mode",
          "Schools for Deaf ISL curriculum",
          "Automated gesture grading"
        ]
      },
      {
        title: "Phase 4 (Q4 2026)",
        color: "F59E0B",
        bullets: [
          "Regional sign languages (ASL, BSL)",
          "Wearable haptic alerts",
          "Open-source ISL dataset launch",
          "Public kiosk network rollout"
        ]
      }
    ]
  },
  // 14: Conclusion
  {
    tag: "CLOSING & VISION",
    title: "Communication is a Fundamental Human Right.",
    subtitle: "Sanketika empowers silence and connects worlds — one shared device at a time.",
    cards: [
      {
        title: "Thank You! Questions & Discussion",
        color: "06B6D4",
        bullets: [
          "We welcome your questions on our AI models, pilot deployments, and partnership opportunities.",
          "Platform: sanketika.ai",
          "Repository: github.com/sanketika-ai",
          "Contact: team@sanketika.ai"
        ]
      }
    ]
  }
];

// Generate Slides XML
slidesData.forEach((slide, idx) => {
  const slideNum = idx + 1;
  let spTreeXml = `
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>`;

  // 1. Dark Background Rectangle
  spTreeXml += createShape(
    2, "Background",
    0, 0, INCH * 13.333, INCH * 7.5,
    "0B0F19", null, []
  );

  // 2. Top Header Bar
  const headerPars = [
    { text: slide.tag, size: 1100, bold: true, color: "06B6D4", spaceAfter: 60000 },
    { text: slide.title, size: 2600, bold: true, color: "FFFFFF", spaceAfter: 40000 },
    { text: slide.subtitle, size: 1300, bold: false, color: "94A3B8" }
  ];
  spTreeXml += createShape(
    3, "Header",
    INCH * 0.8, INCH * 0.5, INCH * 11.733, INCH * 1.5,
    null, null, headerPars
  );

  // 3. Render Cards
  const cards = slide.cards;
  const numCards = cards.length;
  const topY = INCH * 2.3;
  const cardHeight = INCH * 4.6;
  const totalWidth = INCH * 11.733;
  const gap = INCH * 0.3;
  const cardWidth = (totalWidth - (gap * (numCards - 1))) / numCards;

  cards.forEach((card, cardIdx) => {
    const cardX = (INCH * 0.8) + (cardIdx * (cardWidth + gap));
    const cardPars = [
      { text: card.title, size: 1600, bold: true, color: "FFFFFF", spaceAfter: 120000 }
    ];
    card.bullets.forEach(b => {
      cardPars.push({
        text: `•  ${b}`,
        size: numCards === 4 ? 1100 : 1250,
        bold: false,
        color: "CBD5E1",
        spaceAfter: 80000
      });
    });

    spTreeXml += createShape(
      10 + cardIdx, `Card_${cardIdx}`,
      cardX, topY, cardWidth, cardHeight,
      "131B2E", card.color || "06B6D4", cardPars
    );
  });

  const slideXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      ${spTreeXml}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>`;

  writeXML(`ppt/slides/slide${slideNum}.xml`, slideXml);

  // Slide rels
  writeXML(`ppt/slides/_rels/slide${slideNum}.xml.rels`, `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
</Relationships>`);
});

console.log("All XML structures generated in " + OUTPUT_DIR);

// Use PowerShell to compress temp_pptx/* into .zip then rename to .pptx
const ZIP_OUTPUT = path.resolve(__dirname, '..', 'Sanketika_Pitch_Deck.zip');
const zipCmd = `powershell -Command "if (Test-Path '${ZIP_OUTPUT}') { Remove-Item '${ZIP_OUTPUT}' -Force }; if (Test-Path '${PPTX_OUTPUT}') { Remove-Item '${PPTX_OUTPUT}' -Force }; Compress-Archive -Path '${OUTPUT_DIR}\\*' -DestinationPath '${ZIP_OUTPUT}' -Force; Move-Item -Path '${ZIP_OUTPUT}' -Destination '${PPTX_OUTPUT}' -Force"`;
console.log("Packaging OpenXML ZIP package into PPTX...");
execSync(zipCmd, { stdio: 'inherit' });

console.log(`\n[SUCCESS] PowerPoint file created at: ${PPTX_OUTPUT}`);
