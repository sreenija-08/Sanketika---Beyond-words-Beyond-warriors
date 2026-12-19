import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Camera, CameraOff, Mic, Volume2, RefreshCw, Send,
  CheckCircle2, AlertTriangle, ShieldCheck, Sparkles, FlipHorizontal,
  Hand, Activity, Play, Square, Trash2, Wifi, WifiOff, Loader2
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import TeachPanel from './TeachPanel';
import { speak as speakAloud, stopSpeaking, detectTextLanguage } from '../services/speechPlayback';
import SentencePanel from './SentencePanel';
import {
  predictSign,
  predictFrame,
  predictAlphabetFrame,
  predictSequence,
  predictAlphabetLandmarks,
  clearSequenceSession,
  finalizeSequenceSession,
  getSignEngineStatus,
  getTeachStatus,
  speechToText
} from '../services/api';

// MediaPipe 21 Hand Topology Landmark Connections
const HAND_CONNECTIONS = [
  [0, 1], [1, 2], [2, 3], [3, 4],        // Thumb
  [0, 5], [5, 6], [6, 7], [7, 8],        // Index
  [5, 9], [9, 10], [10, 11], [11, 12],   // Middle
  [9, 13], [13, 14], [14, 15], [15, 16], // Ring
  [13, 17], [17, 18], [18, 19], [19, 20],// Pinky
  [0, 17]                                // Palm base
];

/**
 * Generates accurate canonical 1-hand or 2-hand sample landmarks strictly
 * for the Quick Test Preset buttons (matching real ISL joint topology).
 */
const buildSamplePresetPayload = (signKey) => {
  const baseOpenRight = [
    { x: 0.62, y: 0.80, z: 0.00 },
    { x: 0.56, y: 0.74, z: -0.01 }, { x: 0.51, y: 0.68, z: -0.02 }, { x: 0.46, y: 0.63, z: -0.03 }, { x: 0.42, y: 0.58, z: -0.04 },
    { x: 0.58, y: 0.60, z: -0.01 }, { x: 0.58, y: 0.50, z: -0.02 }, { x: 0.58, y: 0.42, z: -0.03 }, { x: 0.58, y: 0.35, z: -0.04 },
    { x: 0.62, y: 0.58, z: -0.01 }, { x: 0.62, y: 0.48, z: -0.02 }, { x: 0.62, y: 0.40, z: -0.03 }, { x: 0.62, y: 0.32, z: -0.04 },
    { x: 0.66, y: 0.60, z: -0.01 }, { x: 0.66, y: 0.51, z: -0.02 }, { x: 0.66, y: 0.43, z: -0.03 }, { x: 0.66, y: 0.35, z: -0.04 },
    { x: 0.70, y: 0.64, z: -0.01 }, { x: 0.70, y: 0.56, z: -0.02 }, { x: 0.70, y: 0.48, z: -0.03 }, { x: 0.70, y: 0.40, z: -0.04 }
  ];

  const mirrorLeft = (pts, shiftX = -0.24) =>
    pts.map(p => ({ x: 1.0 - p.x + shiftX, y: p.y, z: p.z }));

  if (signKey === 'Hello') {
    return { right_hand: baseOpenRight };
  }

  if (signKey === 'Namaste') {
    const rightPalm = baseOpenRight.map(p => ({ ...p, x: p.x - 0.10 }));
    const leftPalm = baseOpenRight.map(p => ({ ...p, x: 0.96 - p.x - 0.04 }));
    return { left_hand: leftPalm, right_hand: rightPalm };
  }

  if (signKey === 'Hospital') {
    const rightRoof = [
      { x: 0.72, y: 0.78, z: 0.0 },
      { x: 0.65, y: 0.70, z: -0.01 }, { x: 0.61, y: 0.63, z: -0.02 }, { x: 0.57, y: 0.57, z: -0.03 }, { x: 0.54, y: 0.52, z: -0.03 },
      { x: 0.64, y: 0.58, z: -0.01 }, { x: 0.60, y: 0.49, z: -0.02 }, { x: 0.56, y: 0.41, z: -0.03 }, { x: 0.52, y: 0.34, z: -0.04 },
      { x: 0.67, y: 0.56, z: -0.01 }, { x: 0.62, y: 0.47, z: -0.02 }, { x: 0.57, y: 0.39, z: -0.03 }, { x: 0.52, y: 0.32, z: -0.04 },
      { x: 0.71, y: 0.59, z: -0.01 }, { x: 0.66, y: 0.50, z: -0.02 }, { x: 0.61, y: 0.43, z: -0.03 }, { x: 0.56, y: 0.36, z: -0.04 },
      { x: 0.74, y: 0.63, z: -0.01 }, { x: 0.70, y: 0.55, z: -0.02 }, { x: 0.66, y: 0.48, z: -0.03 }, { x: 0.61, y: 0.42, z: -0.04 }
    ];
    const leftRoof = rightRoof.map(p => ({ x: 1.0 - p.x, y: p.y, z: p.z }));
    return { left_hand: leftRoof, right_hand: rightRoof };
  }

  if (signKey === 'Water') {
    const wHand = baseOpenRight.map(p => ({ ...p }));
    wHand[4] = { x: 0.57, y: 0.68, z: 0.01 };
    wHand[18] = { x: 0.68, y: 0.67, z: 0.01 };
    wHand[19] = { x: 0.68, y: 0.69, z: 0.02 };
    wHand[20] = { x: 0.68, y: 0.72, z: 0.02 };
    return { right_hand: wHand };
  }

  if (signKey === 'Yes') {
    const fist = [
      { x: 0.55, y: 0.80, z: 0.00 },
      { x: 0.50, y: 0.74, z: -0.01 }, { x: 0.47, y: 0.70, z: -0.02 }, { x: 0.49, y: 0.68, z: -0.02 }, { x: 0.51, y: 0.67, z: -0.02 },
      { x: 0.52, y: 0.65, z: -0.01 }, { x: 0.52, y: 0.70, z: 0.01 }, { x: 0.52, y: 0.73, z: 0.02 }, { x: 0.52, y: 0.76, z: 0.03 },
      { x: 0.55, y: 0.65, z: -0.01 }, { x: 0.55, y: 0.70, z: 0.01 }, { x: 0.55, y: 0.73, z: 0.02 }, { x: 0.55, y: 0.76, z: 0.03 },
      { x: 0.58, y: 0.65, z: -0.01 }, { x: 0.58, y: 0.70, z: 0.01 }, { x: 0.58, y: 0.73, z: 0.02 }, { x: 0.58, y: 0.76, z: 0.03 },
      { x: 0.61, y: 0.66, z: -0.01 }, { x: 0.61, y: 0.71, z: 0.01 }, { x: 0.61, y: 0.74, z: 0.02 }, { x: 0.61, y: 0.77, z: 0.03 }
    ];
    return { right_hand: fist };
  }

  if (signKey === 'Help') {
    const basePalm = mirrorLeft(baseOpenRight, 0.04).map(p => ({ ...p, y: p.y + 0.08 }));
    const thumbUpFist = [
      { x: 0.52, y: 0.72, z: 0.00 },
      { x: 0.46, y: 0.64, z: -0.01 }, { x: 0.43, y: 0.58, z: -0.02 }, { x: 0.41, y: 0.49, z: -0.03 }, { x: 0.40, y: 0.40, z: -0.04 },
      { x: 0.49, y: 0.57, z: -0.01 }, { x: 0.49, y: 0.62, z: 0.01 }, { x: 0.49, y: 0.65, z: 0.02 }, { x: 0.49, y: 0.68, z: 0.03 },
      { x: 0.52, y: 0.57, z: -0.01 }, { x: 0.52, y: 0.62, z: 0.01 }, { x: 0.52, y: 0.65, z: 0.02 }, { x: 0.52, y: 0.68, z: 0.03 },
      { x: 0.55, y: 0.57, z: -0.01 }, { x: 0.55, y: 0.62, z: 0.01 }, { x: 0.55, y: 0.65, z: 0.02 }, { x: 0.55, y: 0.68, z: 0.03 },
      { x: 0.58, y: 0.58, z: -0.01 }, { x: 0.58, y: 0.63, z: 0.01 }, { x: 0.58, y: 0.66, z: 0.02 }, { x: 0.58, y: 0.69, z: 0.03 }
    ];
    return { left_hand: basePalm, right_hand: thumbUpFist };
  }

  if (signKey === 'Doctor') {
    const leftWristHand = baseOpenRight.map(p => ({ x: 1.0 - p.x, y: p.y, z: p.z }));
    const rightPulseHand = [
      { x: 0.60, y: 0.76, z: 0.00 },
      { x: 0.56, y: 0.70, z: -0.01 }, { x: 0.53, y: 0.66, z: -0.02 }, { x: 0.54, y: 0.68, z: -0.02 }, { x: 0.56, y: 0.71, z: -0.02 },
      { x: 0.50, y: 0.68, z: -0.01 }, { x: 0.46, y: 0.72, z: -0.02 }, { x: 0.42, y: 0.76, z: -0.03 }, { x: 0.39, y: 0.80, z: -0.03 },
      { x: 0.51, y: 0.72, z: -0.01 }, { x: 0.46, y: 0.75, z: -0.02 }, { x: 0.42, y: 0.78, z: -0.03 }, { x: 0.39, y: 0.81, z: -0.03 },
      { x: 0.53, y: 0.76, z: -0.01 }, { x: 0.55, y: 0.75, z: 0.01 }, { x: 0.57, y: 0.76, z: 0.02 }, { x: 0.58, y: 0.76, z: 0.03 },
      { x: 0.55, y: 0.79, z: -0.01 }, { x: 0.57, y: 0.78, z: 0.01 }, { x: 0.58, y: 0.78, z: 0.02 }, { x: 0.59, y: 0.78, z: 0.03 }
    ];
    return { left_hand: leftWristHand, right_hand: rightPulseHand };
  }

  // Thank You (flat closed fingers)
  const thankYouHand = [
    { x: 0.55, y: 0.80, z: 0.00 },
    { x: 0.51, y: 0.73, z: -0.01 }, { x: 0.50, y: 0.66, z: -0.02 }, { x: 0.50, y: 0.61, z: -0.02 }, { x: 0.51, y: 0.56, z: -0.02 },
    { x: 0.52, y: 0.60, z: -0.01 }, { x: 0.52, y: 0.50, z: -0.02 }, { x: 0.52, y: 0.42, z: -0.03 }, { x: 0.52, y: 0.35, z: -0.04 },
    { x: 0.55, y: 0.58, z: -0.01 }, { x: 0.55, y: 0.48, z: -0.02 }, { x: 0.55, y: 0.40, z: -0.03 }, { x: 0.55, y: 0.32, z: -0.04 },
    { x: 0.58, y: 0.60, z: -0.01 }, { x: 0.58, y: 0.51, z: -0.02 }, { x: 0.58, y: 0.43, z: -0.03 }, { x: 0.58, y: 0.35, z: -0.04 },
    { x: 0.61, y: 0.64, z: -0.01 }, { x: 0.61, y: 0.56, z: -0.02 }, { x: 0.61, y: 0.48, z: -0.03 }, { x: 0.61, y: 0.40, z: -0.04 }
  ];
  return { right_hand: thankYouHand };
};

const LiveHub = () => {
  const { currentLang, t, translateSign, TRILINGUAL_DICTIONARY } = useLanguage();

  // Webcam & recognition states
  const [isCameraOn, setIsCameraOn] = useState(false);
  const [isRecognitionActive, setIsRecognitionActive] = useState(false);
  const [isMirrored, setIsMirrored] = useState(true);
  const [cameraError, setCameraError] = useState(null);

  // Two-hand detection states
  const [leftHandDetected, setLeftHandDetected] = useState(false);
  const [rightHandDetected, setRightHandDetected] = useState(false);

  // Backend connection states
  const [backendStatus, setBackendStatus] = useState('checking'); // checking | connected | unreachable
  const [backendError, setBackendError] = useState(null);

  // Recognition & continuous sequence states (NEVER defaults to "Hello")
  const [recognitionStatus, setRecognitionStatus] = useState('idle'); // idle | no_hand | buffering | transition | recognized | low_confidence | sentence_completed | unreachable | error
  const [statusMessage, setStatusMessage] = useState('Turn camera on and click Start Recognition.');
  const [currentSign, setCurrentSign] = useState(null);
  const [confidence, setConfidence] = useState(null);
  const [isSnapshotLoading, setIsSnapshotLoading] = useState(false);
  const [lastCapturedTime, setLastCapturedTime] = useState(null);
  const [sequenceProgress, setSequenceProgress] = useState({
    bufferFill: 0,
    bufferCapacity: 30,
    stabilityCount: 0,
    stabilityRequired: 3,
    pauseFrames: 0,
    pauseCompleteThreshold: 8
  });

  // Accumulated continuous sentence state
  const [glossSequence, setGlossSequence] = useState([]);
  const [accumulatedSentence, setAccumulatedSentence] = useState('');
  const [accumulatedSentenceTe, setAccumulatedSentenceTe] = useState('');
  const [accumulatedSentenceHi, setAccumulatedSentenceHi] = useState('');
  const [grammarMatched, setGrammarMatched] = useState(false);
  const [engineInfo, setEngineInfo] = useState({
    engine_mode: 'heuristic_geometric',
    sequence_mode: 'temporal_smoothed_static',
    sequence_model_loaded: false
  });

  // Hearing voice states
  // voiceState: 'idle' | 'requesting' (waiting for mic permission) | 'recording' | 'processing'
  const [voiceState, setVoiceState] = useState('idle');
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [voiceError, setVoiceError] = useState('');
  const [voiceNotice, setVoiceNotice] = useState('');
  const [spokenText, setSpokenText] = useState('');
  const [speechConfidence, setSpeechConfidence] = useState(null);
  // Playback of the transcript (Section 1) and of typed text (Section 2):
  // 'ready' | 'speaking' | 'stopped' | 'completed' | 'error'
  const [transcriptPlayback, setTranscriptPlayback] = useState('ready');
  const [transcriptPlaybackError, setTranscriptPlaybackError] = useState('');
  const [ttsText, setTtsText] = useState('');
  const [ttsStatus, setTtsStatus] = useState('ready');
  const [ttsError, setTtsError] = useState('');
  const [ttsVoiceName, setTtsVoiceName] = useState('');
  const voiceStateRef = useRef('idle');
  const mediaRecorderRef = useRef(null);
  const micStreamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const recordingStartRef = useRef(0);
  const recordingTimerRef = useRef(null);

  // Chat conversation log
  const [messages, setMessages] = useState([]);
  const [customInput, setCustomInput] = useState('');

  // Refs for camera, canvas, MediaPipe, and throttled backend sequence streaming
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const handsRef = useRef(null);
  const animFrameRef = useRef(null);
  const isCameraOnRef = useRef(false);
  const isRecognitionActiveRef = useRef(false);
  const isMirroredRef = useRef(true);
  // Teach mode (words mode only): while a word is set, each finished sign is saved as the user's sample of that word instead of being recognised.
  const [teachWord, setTeachWord] = useState(null);
  const teachWordRef = useRef(null);
  const [teachTick, setTeachTick] = useState(0);
  // Last server answer while teaching (saved / too short / did not move), shown inside the Teach panel next to the button
  const [teachNote, setTeachNote] = useState(null);
  const handleTeachWordChange = useCallback((w) => { teachWordRef.current = w; setTeachWord(w); }, []);
  const latestHandsRef = useRef({ left_hand: null, right_hand: null });
  const sequenceInFlightRef = useRef(false);
  // Recognition mode: 'colour' = trained INCLUDE word model only (262 words since 2026-12-16; key name kept; since 2026-12-17 the server decides once per sign, when the hands are lowered) | 'builtin' = rule-based built-in words only | 'letter' = ISLAN alphabet/digit model only.
  const [recogMode, setRecogMode] = useState('colour');
  // Sentences mode: the 3 closest sentences from the last decision, so the signer can tap the right one
  const [sentenceChoices, setSentenceChoices] = useState({ items: [], picked: false });
  // Number of words the deployed word model knows (from the server), for the mode button label
  const [wordCount, setWordCount] = useState(null);
  useEffect(() => { getTeachStatus().then(r => { if (r && r.vocabulary_size) setWordCount(r.vocabulary_size); }); }, []);
  const recogModeRef = useRef('colour');
  const letterVotesRef = useRef([]);        // last few Letter/Digit answers (stability vote)
  const lastLetterShownRef = useRef(null);
  const lastSequenceSentTsRef = useRef(0);
  const lastNoHandSentCountRef = useRef(0);
  const glossSequenceRef = useRef([]);
  const sessionIdRef = useRef(`live_${Math.random().toString(36).slice(2, 10)}`);

  useEffect(() => {
    glossSequenceRef.current = glossSequence;
  }, [glossSequence]);

  useEffect(() => {
    isCameraOnRef.current = isCameraOn;
  }, [isCameraOn]);

  useEffect(() => {
    isRecognitionActiveRef.current = isRecognitionActive;
  }, [isRecognitionActive]);

  useEffect(() => {
    isMirroredRef.current = isMirrored;
  }, [isMirrored]);

  const checkBackendConnection = useCallback(async () => {
    const status = await getSignEngineStatus();
    if (status && !status.unreachable) {
      setBackendStatus('connected');
      setBackendError(null);
      setEngineInfo({
        engine_mode: status.engine_mode || 'heuristic_geometric',
        sequence_mode: status.sequence_engine_mode || 'temporal_smoothed_static',
        sequence_model_loaded: Boolean(status.sequence_model_loaded)
      });
      return true;
    }
    setBackendStatus('unreachable');
    setBackendError('Backend sequence service unreachable. Start FastAPI on port 8000 (automatic reconnect active).');
    return false;
  }, []);

  // Query backend engine status on mount & auto-retry every 3s if unreachable
  useEffect(() => {
    checkBackendConnection();
  }, [checkBackendConnection]);

  useEffect(() => {
    if (backendStatus !== 'unreachable') return;
    const retryTimer = setInterval(() => {
      checkBackendConnection();
    }, 3000);
    return () => clearInterval(retryTimer);
  }, [backendStatus, checkBackendConnection]);

  // Web Speech Synthesis (TTS)
  const speakText = useCallback((text) => {
    if (!text) return;
    if ('speechSynthesis' in window) {
      stopSpeaking();
      const utterance = new SpeechSynthesisUtterance(text);
      if (currentLang === 'te') utterance.lang = 'te-IN';
      else if (currentLang === 'hi') utterance.lang = 'hi-IN';
      else utterance.lang = 'en-IN';
      utterance.rate = 0.95;
      window.speechSynthesis.speak(utterance);
    }
  }, [currentLang]);

  const appendDeafMessage = useCallback((signLabel, displayText, conf, speechText) => {
    setMessages(prev => [
      ...prev,
      {
        id: Date.now() + Math.random(),
        sender: 'deaf',
        sign: signLabel,
        text: displayText,
        confidence: conf ?? null,
        time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }
    ]);
    if (speechText) {
      speakText(speechText);
    }
  }, [speakText]);

  // Draw skeletal overlay for Left and/or Right hand with distinct color coding
  const drawTwoHandsOverlay = useCallback((ctx, leftHand, rightHand, width, height) => {
    ctx.save();
    ctx.clearRect(0, 0, width, height);

    const drawSingle = (landmarks, boneColor, tipColor, tag) => {
      if (!landmarks || landmarks.length < 21) return;

      ctx.lineWidth = 3.5;
      ctx.strokeStyle = boneColor;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.shadowColor = boneColor;
      ctx.shadowBlur = 8;

      for (const [startIdx, endIdx] of HAND_CONNECTIONS) {
        const p1 = landmarks[startIdx];
        const p2 = landmarks[endIdx];
        if (p1 && p2) {
          ctx.beginPath();
          ctx.moveTo(p1.x * width, p1.y * height);
          ctx.lineTo(p2.x * width, p2.y * height);
          ctx.stroke();
        }
      }

      ctx.shadowBlur = 0;
      for (let i = 0; i < landmarks.length; i++) {
        const lm = landmarks[i];
        const x = lm.x * width;
        const y = lm.y * height;
        const isTip = [4, 8, 12, 16, 20].includes(i);
        const isWrist = i === 0;

        ctx.beginPath();
        ctx.arc(x, y, isTip ? 6 : (isWrist ? 7.5 : 4), 0, 2 * Math.PI);
        ctx.fillStyle = isTip ? tipColor : (isWrist ? '#f43f5e' : '#ffffff');
        ctx.fill();
        ctx.lineWidth = 1.5;
        ctx.strokeStyle = '#0f172a';
        ctx.stroke();
      }

      // Draw L / R label near wrist (keep upright even if canvas is CSS-mirrored)
      const wrist = landmarks[0];
      ctx.save();
      const wx = wrist.x * width;
      const wy = Math.min(height - 14, wrist.y * height + 20);
      ctx.translate(wx, wy);
      if (isMirroredRef.current) {
        ctx.scale(-1, 1);
      }
      ctx.fillStyle = 'rgba(15, 23, 42, 0.85)';
      ctx.fillRect(-26, -12, 52, 18);
      ctx.fillStyle = boneColor;
      ctx.font = 'bold 11px monospace';
      ctx.textAlign = 'center';
      ctx.fillText(tag, 0, 1);
      ctx.restore();
    };

    if (leftHand) drawSingle(leftHand, '#06b6d4', '#facc15', 'LEFT');
    if (rightHand) drawSingle(rightHand, '#10b981', '#facc15', 'RIGHT');

    ctx.restore();
  }, []);

  // Stream rolling frame to /api/predict-sequence (~6-7 FPS when active)
  const streamFrameToSequenceBackend = useCallback(async (leftHand, rightHand) => {
    if (!isRecognitionActiveRef.current) return;
    const now = Date.now();
    if (sequenceInFlightRef.current || now - lastSequenceSentTsRef.current < 150) {
      return;
    }

    const hasAnyHand = Boolean(leftHand || rightHand);
    const hasPendingSentence = glossSequenceRef.current.length > 0;
    if (!hasAnyHand) {
      // If glosses are accumulated, send pause heartbeats up to pauseCompleteThreshold+1 so sentence auto-completes;
      // otherwise stop polling after 2 no-hand frames to avoid redundant traffic.
      // Words mode decides a sign after 4 frames without a hand (server SEQUENCE_SEGMENT_END_NO_HAND_FRAMES), so it needs at least 4 no-hand frames.
      // A pending sentence ends after 16 hand-free frames on the server (SEQUENCE_SENTENCE_PAUSE_FRAMES, ~2.4 s), so keep polling a little longer than that.
      // Sentences mode ends a sentence after 6 hand-free frames (server SENTENCE_SEGMENT_END_NO_HAND_FRAMES).
      const maxNoHandPolls = hasPendingSentence ? 18 : (recogModeRef.current === 'sentence' ? 8 : recogModeRef.current === 'colour' ? 4 : 2);
      if (lastNoHandSentCountRef.current >= maxNoHandPolls) {
        setRecognitionStatus('no_hand');
        if (recogModeRef.current === 'colour' || recogModeRef.current === 'sentence') {
          // Words mode decides when the hands are lowered: keep the last word (or "Not sure" message) on screen until the next sign.
          return;
        }
        setStatusMessage('No hand detected. Hold left, right, or both hands in view.');
        setCurrentSign(null);
        setConfidence(null);
        return;
      }
      lastNoHandSentCountRef.current += 1;
    } else {
      lastNoHandSentCountRef.current = 0;
    }

    sequenceInFlightRef.current = true;
    lastSequenceSentTsRef.current = now;

    try {
      // ---- Letter / Digit mode: ISLAN alphabet+digit model only; never a colour/season or built-in word, never touches the sentence buffer ----
      if (recogModeRef.current === 'letter') {
        if (!hasAnyHand) {
          letterVotesRef.current = [];
          lastLetterShownRef.current = null;
          return;
        }
        const v = videoRef.current;
        const aspect = v && v.videoWidth && v.videoHeight ? v.videoWidth / v.videoHeight : undefined;
        const ares = await predictAlphabetLandmarks({ left_hand: leftHand, right_hand: rightHand, ...(aspect ? { aspect } : {}) });
        if (recogModeRef.current !== 'letter' || !ares) return;
        if (ares.unreachable || ares.status === 'error') {
          letterVotesRef.current = [];
          setCurrentSign(null);
          setConfidence(null);
          setBackendStatus(ares.unreachable ? 'unreachable' : 'connected');
          setRecognitionStatus(ares.unreachable ? 'unreachable' : 'error');
          setStatusMessage(ares.message || 'Letter/digit service error.');
          return;
        }
        setBackendStatus('connected');
        setBackendError(null);
        const votes = letterVotesRef.current;
        votes.push(ares.status === 'recognized' && ares.sign ? ares.sign : null);
        if (votes.length > 5) votes.shift();
        const last3 = votes.slice(-3);
        const stable = last3.length === 3 && last3[0] && last3.every(x => x === last3[0]) ? last3[0] : null;
        if (stable) {
          setRecognitionStatus('recognized');
          setCurrentSign(stable);
          setConfidence(ares.sign === stable ? (ares.confidence ?? null) : null);
          setStatusMessage(`Letter/digit: ${stable}`);
          if (lastLetterShownRef.current !== stable) {
            lastLetterShownRef.current = stable;
            setLastCapturedTime(new Date().toLocaleTimeString());
            const tr = translateSign(stable);
            appendDeafMessage(stable, tr.text, ares.sign === stable ? ares.confidence : null, tr.speech);
          }
        } else {
          setCurrentSign(null);
          setConfidence(null);
          setRecognitionStatus(ares.status === 'no_hand' ? 'no_hand' : 'low_confidence');
          setStatusMessage(ares.status === 'recognized' ? 'Hold the letter/digit steady...' : 'Sign not recognized as a letter or digit.');
          if (!ares.sign || ares.status !== 'recognized') lastLetterShownRef.current = null;
        }
        return;
      }

      const vid = videoRef.current;
      const camAspect = vid && vid.videoWidth && vid.videoHeight ? vid.videoWidth / vid.videoHeight : undefined;
      const res = await predictSequence({
        session_id: sessionIdRef.current,
        left_hand: leftHand,
        right_hand: rightHand,
        timestamp_ms: now,
        engine: recogModeRef.current === 'builtin' ? 'builtin' : recogModeRef.current === 'sentence' ? 'sentence' : 'model',
        ...(camAspect ? { aspect: camAspect } : {}),
        ...(recogModeRef.current === 'colour' && teachWordRef.current ? { teach_label: teachWordRef.current } : {})
      });

      if (!res) return;

      if (res.unreachable || res.status === 'error') {
        // Never keep showing an old word when the service fails: clear it and say what failed.
        setCurrentSign(null);
        setConfidence(null);
        setBackendStatus(res.unreachable ? 'unreachable' : 'connected');
        setBackendError(res.unreachable ? (res.message || 'Backend sequence service unreachable.') : null);
        setRecognitionStatus(res.unreachable ? 'unreachable' : 'error');
        setStatusMessage(res.message || 'Backend sequence service unreachable.');
        return;
      }

      setBackendStatus('connected');
      setBackendError(null);
      setRecognitionStatus(res.status || 'uncertain');
      setStatusMessage(res.message || '');
      setEngineInfo({
        engine_mode: res.engine_mode || 'heuristic_geometric',
        sequence_mode: res.sequence_mode || 'temporal_smoothed_static',
        sequence_model_loaded: Boolean(res.sequence_model_loaded)
      });

      setSequenceProgress({
        bufferFill: res.buffer_fill ?? 0,
        bufferCapacity: res.buffer_capacity ?? 30,
        stabilityCount: res.stability_count ?? 0,
        stabilityRequired: res.stability_required ?? 3,
        pauseFrames: res.pause_frames ?? 0,
        pauseCompleteThreshold: res.pause_complete_threshold ?? 8
      });

      if (recogModeRef.current === 'sentence' && Array.isArray(res.candidates) && res.candidates.length > 0
          && (res.status === 'low_confidence' || res.status === 'sentence_completed')) {
        setSentenceChoices({ items: res.candidates.map(c => ({ text: c.word, p: c.probability })), picked: res.status === 'sentence_completed' ? res.sign : false });
      }

      if (teachWordRef.current && recogModeRef.current === 'colour' && (res.status === 'teach_saved' || res.status === 'low_confidence')) {
        setTeachNote({ ok: res.status === 'teach_saved', text: res.message });
      }

      if (res.status === 'teach_saved') {
        setCurrentSign(null);
        setConfidence(null);
        setTeachTick(t => t + 1);
      } else if (res.status === 'recognized' && res.sign) {
        setCurrentSign(res.sign);
        setConfidence(res.confidence ?? null);
        setLastCapturedTime(new Date().toLocaleTimeString());
      } else if (res.status === 'sentence_completed' && res.sign) {   // Sentences mode: the recognised sentence
        setCurrentSign(res.sign);
        setConfidence(res.confidence ?? null);
        setLastCapturedTime(new Date().toLocaleTimeString());
      } else if (res.status === 'no_hand' || res.status === 'sentence_completed') {
        if (recogModeRef.current !== 'colour' && recogModeRef.current !== 'sentence') {   // words mode: keep the last decided word visible while the hands are down
          setCurrentSign(null);
          setConfidence(null);
        }
      } else if (res.status === 'low_confidence' || res.status === 'uncertain') {
        setCurrentSign(null);
        setConfidence(res.confidence ?? null);
      } else if (res.status === 'transition') {
        setCurrentSign(null);
        setConfidence(null);
      } else if (res.status === 'buffering' && res.sign) {
        setCurrentSign(res.sign);
        setConfidence(res.confidence ?? null);
      }

      if (Array.isArray(res.gloss_sequence)) {
        setGlossSequence(res.gloss_sequence);
      }
      if (typeof res.sentence === 'string') {
        setAccumulatedSentence(res.sentence);
        setAccumulatedSentenceTe(res.telugu_sentence || '');
        setAccumulatedSentenceHi(res.hindi_sentence || '');
        setGrammarMatched(Boolean(res.grammar_matched));
      }

      // Speak brief cue for each newly detected sign
      if (res.new_token_emitted && res.sign) {
        const tr = translateSign(res.sign);
        if (tr.speech) speakText(tr.speech);
      }

      // Commit COMPLETED continuous sentence to Conversation Stream after end-of-sentence pause
      if (res.sentence_completed && res.completed_sentence) {
        const completedText =
          currentLang === 'te' && res.completed_sentence_te
            ? res.completed_sentence_te
            : currentLang === 'hi' && res.completed_sentence_hi
            ? res.completed_sentence_hi
            : res.completed_sentence;
        const glossLabel = (res.completed_gloss_sequence || []).join(' · ');
        appendDeafMessage(glossLabel || 'ISL Sentence', completedText, res.confidence ?? null, completedText);
        if (recogModeRef.current === 'sentence') speakText(completedText);
        lastNoHandSentCountRef.current = 0;
      }
    } finally {
      sequenceInFlightRef.current = false;
    }
  }, [currentLang, speakText, translateSign, appendDeafMessage]);

  // Extract Left and Right hands cleanly from MediaPipe multiHandLandmarks + multiHandedness
  const onMediaPipeResults = useCallback((results) => {
    if (!canvasRef.current || !videoRef.current) return;
    const canvas = canvasRef.current;
    const ctx = canvas.getContext('2d');
    const width = videoRef.current.videoWidth || 640;
    const height = videoRef.current.videoHeight || 360;

    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }

    const rawHands = results.multiHandLandmarks || [];
    const rawHandedness = results.multiHandedness || [];

    let leftHand = null;
    let rightHand = null;
    const unassigned = [];

    for (let i = 0; i < rawHands.length; i++) {
      const lms = rawHands[i];
      if (!lms || lms.length < 21) continue;

      const pts = lms.map(lm => ({ x: lm.x, y: lm.y, z: lm.z || 0 }));
      let label = rawHandedness[i]?.label || rawHandedness[i]?.categoryName || '';

      // The frame given to MediaPipe is ALWAYS the raw (un-mirrored) camera buffer; the mirror button only flips the on-screen CSS.
      // MediaPipe JS assumes a selfie-mirrored input, so its label is the opposite of the left/right slot used by the server and by training
      // (measured 2026-12-16 on 32 upright single-hand photos: raw label differed from the server slot in 32/32). Always swap, whatever the mirror button says,
      // otherwise toggling "Mirror" would silently swap the two hand slots and break recognition.
      if (label === 'Left') label = 'Right';
      else if (label === 'Right') label = 'Left';

      if (label === 'Left' && !leftHand) {
        leftHand = pts;
      } else if (label === 'Right' && !rightHand) {
        rightHand = pts;
      } else {
        unassigned.push(pts);
      }
    }

    // Resolve collisions gracefully
    for (const pts of unassigned) {
      if (!leftHand && !rightHand) {
        if (pts[0].x < 0.5) leftHand = pts;
        else rightHand = pts;
      } else if (!leftHand) {
        leftHand = pts;
      } else if (!rightHand) {
        rightHand = pts;
      }
    }

    latestHandsRef.current = { left_hand: leftHand, right_hand: rightHand };
    setLeftHandDetected(Boolean(leftHand));
    setRightHandDetected(Boolean(rightHand));

    if (leftHand || rightHand) {
      drawTwoHandsOverlay(ctx, leftHand, rightHand, width, height);
    } else {
      ctx.clearRect(0, 0, width, height);
    }

    if (isRecognitionActiveRef.current) {
      streamFrameToSequenceBackend(leftHand, rightHand);
    }
  }, [drawTwoHandsOverlay, streamFrameToSequenceBackend]);

  // Initialize MediaPipe Hands with maxNumHands = 2
  const initMediaPipe = useCallback(() => {
    if (window.Hands) {
      try {
        const hands = new window.Hands({
          locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}`
        });

        hands.setOptions({
          maxNumHands: 2,
          modelComplexity: 1,
          minDetectionConfidence: 0.55,
          minTrackingConfidence: 0.55
        });

        hands.onResults(onMediaPipeResults);
        handsRef.current = hands;
        return hands;
      } catch (err) {
        console.error("Failed to initialize MediaPipe Hands (2-hand):", err);
      }
    }
    return null;
  }, [onMediaPipeResults]);

  const processFrame = useCallback(async () => {
    if (!isCameraOnRef.current) return;

    if (videoRef.current && videoRef.current.readyState >= 2 && handsRef.current) {
      try {
        await handsRef.current.send({ image: videoRef.current });
      } catch (e) {
        // Skip busy frame
      }
    }

    if (isCameraOnRef.current) {
      animFrameRef.current = requestAnimationFrame(processFrame);
    }
  }, []);

  // Start Webcam
  const startCamera = useCallback(async () => {
    setCameraError(null);
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error("Camera API is not supported in this browser. Please use Chrome.");
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 640 },
          height: { ideal: 360 },
          facingMode: 'user'
        },
        audio: false
      });

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        return new Promise((resolve) => {
          videoRef.current.onloadedmetadata = () => {
            videoRef.current.play();
            setIsCameraOn(true);
            isCameraOnRef.current = true;
            setStatusMessage('Camera active. Click Start Recognition to translate ISL.');

            let hands = handsRef.current;
            if (!hands) hands = initMediaPipe();

            if (hands) {
              animFrameRef.current = requestAnimationFrame(processFrame);
            } else {
              setTimeout(() => {
                if (isCameraOnRef.current) {
                  const retried = initMediaPipe();
                  if (!retried) {
                    setStatusMessage('Live hand tracking could not load (it needs internet for the MediaPipe files). Capture Snapshot and Letter / Digit still work without it.');
                  }
                  animFrameRef.current = requestAnimationFrame(processFrame);
                }
              }, 1000);
            }
            resolve(true);
          };
        });
      }
    } catch (err) {
      console.error("Camera access error:", err);
      setCameraError(err.message || "Could not access webcam. Please allow camera permissions in Chrome.");
      setIsCameraOn(false);
      isCameraOnRef.current = false;
      return false;
    }
    return false;
  }, [initMediaPipe, processFrame]);

  // Stop Webcam
  const stopCamera = useCallback(() => {
    setIsRecognitionActive(false);
    isRecognitionActiveRef.current = false;

    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }

    if (videoRef.current && videoRef.current.srcObject) {
      const stream = videoRef.current.srcObject;
      stream.getTracks().forEach(track => track.stop());
      videoRef.current.srcObject = null;
    }

    if (canvasRef.current) {
      const ctx = canvasRef.current.getContext('2d');
      ctx.clearRect(0, 0, canvasRef.current.width, canvasRef.current.height);
    }

    latestHandsRef.current = { left_hand: null, right_hand: null };
    setIsCameraOn(false);
    isCameraOnRef.current = false;
    setLeftHandDetected(false);
    setRightHandDetected(false);
    setRecognitionStatus('idle');
    setStatusMessage('Camera stopped.');
  }, []);

  useEffect(() => {
    return () => {
      stopCamera();
    };
  }, [stopCamera]);

  // Start / Stop Continuous Recognition Controls
  const handleStartRecognition = async () => {
    if (!isCameraOnRef.current) {
      const started = await startCamera();
      if (!started) return;
    }
    lastNoHandSentCountRef.current = 0;
    setIsRecognitionActive(true);
    isRecognitionActiveRef.current = true;
    setRecognitionStatus('buffering');
    setStatusMessage('Listening for one-hand or two-hand ISL signs...');
  };

  const handleFinalizeSentenceToStream = useCallback(async () => {
    if (glossSequenceRef.current.length === 0) return;
    const fin = await finalizeSequenceSession(sessionIdRef.current);
    if (fin && fin.finalized && fin.sentence) {
      const localized =
        currentLang === 'te' && fin.telugu_sentence
          ? fin.telugu_sentence
          : currentLang === 'hi' && fin.hindi_sentence
          ? fin.hindi_sentence
          : fin.sentence;
      const glossLabel = (fin.gloss_sequence || []).join(' · ');
      appendDeafMessage(glossLabel || 'ISL Sentence', localized, 0.92, localized);
      setGlossSequence([]);
      setAccumulatedSentence('');
      setAccumulatedSentenceTe('');
      setAccumulatedSentenceHi('');
      setGrammarMatched(false);
      setSequenceProgress(prev => ({ ...prev, bufferFill: 0, stabilityCount: 0, pauseFrames: 0 }));
      setStatusMessage('Completed sentence added to Conversation Stream.');
    }
  }, [currentLang, appendDeafMessage]);

  const handleStopRecognition = async () => {
    setIsRecognitionActive(false);
    isRecognitionActiveRef.current = false;
    await handleFinalizeSentenceToStream();
    setRecognitionStatus('idle');
    setStatusMessage('Recognition stopped.');
  };

  // Switch recognition mode. Each mode answers ONLY from its own vocabulary; switching resets the rolling buffer so frames of one mode never leak into another.
  const MODE_LABELS = {
    colour: 'Words (trained model: INCLUDE + ISL60 datasets). Sign ONE word, then lower your hands out of view',
    builtin: 'Built-in words (rule-based, unverified)',
    letter: 'Letter / Digit (ISLAN model)',
    sentence: 'Sentences: sign one whole sentence, then lower your hands (fixed list of ISL-CSLTR sentences)'
  };
  const handleModeChange = async (mode) => {
    if (mode === recogModeRef.current) return;
    recogModeRef.current = mode;
    setRecogMode(mode);
    letterVotesRef.current = [];
    lastLetterShownRef.current = null;
    lastNoHandSentCountRef.current = 0;
    handleTeachWordChange(null);
    setSentenceChoices({ items: [], picked: false });
    await clearSequenceSession(sessionIdRef.current);
    setGlossSequence([]);
    setAccumulatedSentence('');
    setAccumulatedSentenceTe('');
    setAccumulatedSentenceHi('');
    setGrammarMatched(false);
    setCurrentSign(null);
    setConfidence(null);
    setSequenceProgress(prev => ({ ...prev, bufferFill: 0, stabilityCount: 0, pauseFrames: 0 }));
    setRecognitionStatus(isRecognitionActiveRef.current ? 'buffering' : 'idle');
    setStatusMessage(`Mode: ${MODE_LABELS[mode]}.`);
  };

  // Teach button: switches to Words mode and starts the camera + recognition if needed, so the next finished sign is saved.
  const handleTeachToggle = async (w) => {
    setTeachNote(null);
    if (!w) { handleTeachWordChange(null); return; }
    if (recogModeRef.current !== 'colour') await handleModeChange('colour');
    handleTeachWordChange(w);
    if (!isRecognitionActiveRef.current) await handleStartRecognition();
    setStatusMessage(`Teaching '${w}': sign it once, then drop your hands below the camera view.`);
  };

  // Clear Sentence & Rolling Buffer
  const handleClearSentence = async () => {
    await clearSequenceSession(sessionIdRef.current);
    setGlossSequence([]);
    setAccumulatedSentence('');
    setAccumulatedSentenceTe('');
    setAccumulatedSentenceHi('');
    setGrammarMatched(false);
    setCurrentSign(null);
    setConfidence(null);
    setSequenceProgress(prev => ({ ...prev, bufferFill: 0, stabilityCount: 0, pauseFrames: 0 }));
    setStatusMessage(isRecognitionActive ? 'Sentence cleared. Ready for next sign.' : 'Sentence cleared.');
  };

  // Manual Snapshot Verification (tests server-side MediaPipe or 2-hand classifier)
  const captureSnapshotSign = async () => {
    if (!isCameraOn) return;
    setIsSnapshotLoading(true);
    try {
      const { left_hand, right_hand } = latestHandsRef.current;
      let res;
      if (left_hand || right_hand) {
        res = await predictSign({ left_hand, right_hand });
      } else if (videoRef.current) {
        const video = videoRef.current;
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth || 640;
        canvas.height = video.videoHeight || 360;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        res = await predictFrame(canvas.toDataURL('image/jpeg', 0.85));
      }

      if (res && res.unreachable) {
        setBackendStatus('unreachable');
        setBackendError(res.message);
        setRecognitionStatus('unreachable');
        setStatusMessage(res.message);
      } else if (res && res.sign) {
        setBackendStatus('connected');
        setBackendError(null);
        setCurrentSign(res.sign);
        setConfidence(res.confidence ?? null);
        setRecognitionStatus('recognized');
        setStatusMessage(`Snapshot recognized: ${res.sign}`);
        setLastCapturedTime(new Date().toLocaleTimeString());
        const tr = translateSign(res.sign);
        appendDeafMessage(res.sign, tr.text, res.confidence ?? null, tr.speech);
      } else {
        setBackendStatus('connected');
        setBackendError(null);
        setCurrentSign(null);
        setConfidence(null);
        setRecognitionStatus(res?.status || 'low_confidence');
        setStatusMessage(res?.message || 'Unable to recognize sign. Hold hand clearly.');
      }
    } catch (err) {
      console.error('Snapshot capture error:', err);
      setRecognitionStatus('error');
      setStatusMessage('Unable to verify sign with backend.');
    } finally {
      setIsSnapshotLoading(false);
    }
  };

  // Letter / digit snapshot (ISL alphabet A-Z and 1-10, trained on ISLAN). Additive: the word engines above are untouched.
  const captureAlphabetSnapshot = async () => {
    if (!isCameraOn || !videoRef.current) return;
    setIsSnapshotLoading(true);
    try {
      const video = videoRef.current;
      const canvas = document.createElement('canvas');
      canvas.width = video.videoWidth || 640;
      canvas.height = video.videoHeight || 480;
      canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
      const res = await predictAlphabetFrame(canvas.toDataURL('image/jpeg', 0.85));
      if (res && res.unreachable) {
        setBackendStatus('unreachable');
        setBackendError(res.message);
        setRecognitionStatus('unreachable');
        setStatusMessage(res.message);
      } else if (res && res.status === 'recognized' && res.sign) {
        setBackendStatus('connected');
        setBackendError(null);
        setCurrentSign(res.sign);
        setConfidence(res.confidence);
        setRecognitionStatus('recognized');
        const alt = (res.top || []).slice(1, 3).map(t => `${t.sign} ${Math.round(t.confidence * 100)}%`).join(', ');
        setStatusMessage(`Letter/digit: ${res.sign} (${Math.round(res.confidence * 100)}%)${alt ? ` - also possible: ${alt}` : ''}`);
        setLastCapturedTime(new Date().toLocaleTimeString());
        const tr = translateSign(res.sign);
        appendDeafMessage(res.sign, tr.text, res.confidence, tr.speech);
      } else {
        setBackendStatus('connected');
        setBackendError(null);
        setCurrentSign(null);
        setConfidence(null);
        setRecognitionStatus(res?.status === 'no_hand' ? 'no_hand' : 'low_confidence');
        setStatusMessage(res?.message || 'Unable to recognize letter. Hold the sign steady and retry.');
      }
    } catch (err) {
      console.error('Alphabet snapshot error:', err);
      setRecognitionStatus('error');
      setStatusMessage('Unable to verify letter with backend.');
    } finally {
      setIsSnapshotLoading(false);
    }
  };

  // Sample Preset Sign Tester (sends accurate two-hand or one-hand coordinates)
  const handlePresetSign = async (signKey) => {
    setIsSnapshotLoading(true);
    try {
      const payload = buildSamplePresetPayload(signKey);
      const res = await predictSign(payload, { anonymous: true });   // sample presets are test gestures: not logged as practice
      if (res && res.unreachable) {
        setBackendStatus('unreachable');
        setBackendError(res.message);
        setRecognitionStatus('unreachable');
        setStatusMessage(res.message);
      } else if (res && res.sign) {
        setBackendStatus('connected');
        setBackendError(null);
        setCurrentSign(res.sign);
        setConfidence(res.confidence ?? null);
        setRecognitionStatus('recognized');
        setStatusMessage(`Sample verified: ${res.sign} (${res.handedness_mode || 'preset'})`);
        setLastCapturedTime(new Date().toLocaleTimeString());
        const tr = translateSign(res.sign);
        appendDeafMessage(res.sign, tr.text, res.confidence ?? null, tr.speech);
      } else {
        setCurrentSign(null);
        setConfidence(null);
        setRecognitionStatus('low_confidence');
        setStatusMessage(res?.message || 'Unable to recognize sample sign.');
      }
    } finally {
      setIsSnapshotLoading(false);
    }
  };

  // Hearing User Voice Input: user-controlled Start / Stop recording.
  // Audio is captured with MediaRecorder and sent to the Whisper endpoint only after Stop.
  const MIN_RECORDING_MS = 500;

  const updateVoiceState = (next) => {
    voiceStateRef.current = next;
    setVoiceState(next);
  };

  const clearRecordingTimer = () => {
    if (recordingTimerRef.current) {
      clearInterval(recordingTimerRef.current);
      recordingTimerRef.current = null;
    }
  };

  const releaseMicrophone = () => {
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((track) => track.stop());
      micStreamRef.current = null;
    }
  };

  const pickRecorderMimeType = () => {
    if (typeof window.MediaRecorder?.isTypeSupported !== 'function') return '';
    const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'];
    return candidates.find((type) => window.MediaRecorder.isTypeSupported(type)) || '';
  };

  const transcribeRecording = async (audioBlob, language) => {
    updateVoiceState('processing');
    try {
      const res = await speechToText(audioBlob, language);
      if (res.is_mock) {
        setVoiceError('The speech service is running in test mode, so no real transcription was produced.');
        return;
      }
      const transcript = (res.transcript || '').trim();
      const conf = typeof res.confidence === 'number' ? Math.round(res.confidence * 100) / 100 : null;
      if (!transcript || (conf === 0 && /^no speech detected/i.test(transcript))) {
        setSpokenText('');
        setSpeechConfidence(null);
        setVoiceNotice('No speech was detected in the recording. Speak clearly into the microphone and try again.');
        return;
      }
      setSpokenText(transcript);
      setTranscriptPlayback('ready');
      setTranscriptPlaybackError('');
      setSpeechConfidence(conf);
      setMessages(prev => [
        ...prev,
        {
          id: Date.now(),
          sender: 'hearing',
          text: transcript,
          confidence: conf,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        }
      ]);
    } catch (err) {
      setVoiceError(err?.message || 'Transcription failed. Please try again.');
    } finally {
      updateVoiceState('idle');
    }
  };

  const startRecording = async () => {
    // Only one recording session at a time.
    if (voiceStateRef.current !== 'idle') return;
    // Don't let the microphone pick up our own speech playback.
    stopSpeaking();
    setVoiceError('');
    setVoiceNotice('');

    if (!window.isSecureContext) {
      setVoiceError('The browser blocks the microphone on this address. Open SANKETIKA over https or on localhost to record voice, or type the message instead.');
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof window.MediaRecorder === 'undefined') {
      setVoiceError('Voice recording is not supported in this browser. Use a recent Chrome, Edge, Firefox or Safari, or type the message instead.');
      return;
    }

    updateVoiceState('requesting');
    const language = currentLang;
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      const name = err?.name || '';
      if (name === 'NotAllowedError' || name === 'SecurityError') {
        setVoiceError('Microphone permission was denied. Allow microphone access for this site in the browser settings, then press Start Recording again.');
      } else if (name === 'NotFoundError' || name === 'OverconstrainedError') {
        setVoiceError('No microphone was found. Connect a microphone and try again.');
      } else if (name === 'NotReadableError') {
        setVoiceError('The microphone is being used by another application. Close it and try again.');
      } else {
        setVoiceError(`Could not start the microphone${err?.message ? `: ${err.message}` : '.'}`);
      }
      updateVoiceState('idle');
      return;
    }

    // The component may have been left while the permission prompt was open.
    if (voiceStateRef.current !== 'requesting') {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    micStreamRef.current = stream;

    const mimeType = pickRecorderMimeType();
    let recorder;
    try {
      recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
    } catch {
      releaseMicrophone();
      setVoiceError('This browser cannot record audio in a format the speech service accepts (WebM, Ogg or MP4).');
      updateVoiceState('idle');
      return;
    }

    audioChunksRef.current = [];
    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) audioChunksRef.current.push(event.data);
    };
    recorder.onerror = (event) => {
      clearRecordingTimer();
      releaseMicrophone();
      audioChunksRef.current = [];
      mediaRecorderRef.current = null;
      setVoiceError(`Recording failed${event?.error?.message ? `: ${event.error.message}` : '.'}`);
      updateVoiceState('idle');
    };
    recorder.onstop = () => {
      // Every chunk, in order, becomes one complete file; nothing was uploaded before this point.
      const chunks = audioChunksRef.current;
      audioChunksRef.current = [];
      mediaRecorderRef.current = null;
      releaseMicrophone();
      const elapsedMs = Date.now() - recordingStartRef.current;
      const audioBlob = new Blob(chunks, { type: recorder.mimeType || mimeType || 'audio/webm' });
      if (audioBlob.size === 0 || elapsedMs < MIN_RECORDING_MS) {
        setVoiceNotice('The recording was empty or too short. Press Start Recording, speak, then press Stop Recording.');
        updateVoiceState('idle');
        return;
      }
      transcribeRecording(audioBlob, language);
    };

    mediaRecorderRef.current = recorder;
    recordingStartRef.current = Date.now();
    setRecordingSeconds(0);
    // A timeslice keeps data flowing into audioChunksRef; all chunks are combined on Stop.
    recorder.start(1000);
    recordingTimerRef.current = setInterval(() => {
      setRecordingSeconds(Math.floor((Date.now() - recordingStartRef.current) / 1000));
    }, 250);
    updateVoiceState('recording');
  };

  const stopRecording = () => {
    const recorder = mediaRecorderRef.current;
    if (voiceStateRef.current !== 'recording' || !recorder) return;
    clearRecordingTimer();
    updateVoiceState('processing');
    if (recorder.state !== 'inactive') recorder.stop();
    // Turn the microphone off immediately; the recorder still delivers its final chunk to onstop.
    releaseMicrophone();
  };

  // Leaving the page while recording: discard the audio (never upload it) and release the microphone.
  useEffect(() => () => {
    clearRecordingTimer();
    const recorder = mediaRecorderRef.current;
    if (recorder) {
      recorder.onstop = null;
      recorder.ondataavailable = null;
      if (recorder.state !== 'inactive') recorder.stop();
      mediaRecorderRef.current = null;
    }
    audioChunksRef.current = [];
    releaseMicrophone();
    voiceStateRef.current = 'idle';
  }, []);

  // Section 1: listen to the transcript (only when the user asks; never automatic).
  const speakTranscript = () => {
    if (!spokenText || voiceStateRef.current !== 'idle') return;
    // English only for now: Telugu/Hindi voices are missing in most browsers.
    if (detectTextLanguage(spokenText) !== 'en') {
      setTranscriptPlayback('error');
      setTranscriptPlaybackError('Only English can be spoken for now; this transcript is not in English.');
      return;
    }
    setTranscriptPlaybackError('');
    setTranscriptPlayback('speaking');
    speakAloud(spokenText, {
      lang: 'en',
      onEnd: () => setTranscriptPlayback('completed'),
      onStopped: () => setTranscriptPlayback('stopped'),
      onError: (message) => {
        setTranscriptPlayback('error');
        setTranscriptPlaybackError(message);
      }
    });
  };

  // Section 2: speak exactly what the user typed (English only for now).
  const speakTypedText = () => {
    if (!ttsText.trim()) return;
    if (detectTextLanguage(ttsText) !== 'en') {
      setTtsStatus('error');
      setTtsError('Only English can be spoken for now. Please type the message in English letters.');
      return;
    }
    setTtsError('');
    setTtsVoiceName('');
    setTtsStatus('speaking');
    speakAloud(ttsText, {
      lang: 'en',
      onStart: ({ voiceName }) => setTtsVoiceName(voiceName || ''),
      onEnd: () => setTtsStatus('completed'),
      onStopped: () => setTtsStatus('stopped'),
      onError: (message) => {
        setTtsStatus('error');
        setTtsError(message);
      }
    });
  };

  const clearTypedText = () => {
    if (ttsStatus === 'speaking') stopSpeaking();
    setTtsText('');
    setTtsError('');
    setTtsVoiceName('');
    setTtsStatus('ready');
  };

  // Stop any playback when leaving the Live Hub.
  useEffect(() => () => stopSpeaking(), []);

  const formatRecordingTime = (totalSeconds) => {
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  };

  const currentTranslation = currentSign ? translateSign(currentSign) : null;
  const activeSentenceDisplay =
    currentLang === 'te' && accumulatedSentenceTe
      ? accumulatedSentenceTe
      : currentLang === 'hi' && accumulatedSentenceHi
      ? accumulatedSentenceHi
      : accumulatedSentence;

  const statusBadgeColor =
    recognitionStatus === 'recognized'
      ? 'bg-emerald-950/90 text-emerald-300 border-emerald-500/60'
      : recognitionStatus === 'transition' || recognitionStatus === 'buffering'
      ? 'bg-sky-950/90 text-sky-300 border-sky-500/60'
      : recognitionStatus === 'low_confidence' || recognitionStatus === 'error'
      ? 'bg-rose-950/90 text-rose-300 border-rose-500/60'
      : 'bg-slate-900/90 text-slate-300 border-slate-700';

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">

      {/* Platform Title Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between bg-gradient-to-r from-teal-900 to-slate-900 text-white rounded-3xl p-6 shadow-md gap-4">
        <div>
          <div className="flex items-center space-x-2 text-teal-300 text-xs font-bold uppercase tracking-wider mb-1">
            <ShieldCheck className="w-4 h-4" />
            <span>Two-Hand & Continuous ISL AI Platform</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Live Communication Hub
          </h1>
          <p className="text-xs sm:text-sm text-slate-300 mt-1">
            Two-hand MediaPipe tracking, continuous sequence smoothing & ISL sentence decoding in English, Telugu & Hindi.
          </p>
        </div>

        {/* Sample Gesture Verification Presets */}
        <div className="flex flex-wrap items-center gap-2">
          {["Hello", "Namaste", "Doctor", "Hospital", "Water", "Help", "Yes", "Thank You"].map(s => (
            <button
              key={s}
              onClick={() => handlePresetSign(s)}
              disabled={isSnapshotLoading}
              className="px-3 py-1.5 rounded-xl bg-white/10 hover:bg-white/20 border border-white/20 text-xs font-bold transition flex items-center space-x-1"
            >
              <span>{s}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Main Two-Way Interaction Splitter */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">

        {/* LEFT COLUMN: Two-Hand ISL Camera Feed & Continuous Recognition (7 Cols) */}
        <div className="lg:col-span-7 space-y-4">

          <div className="bg-white rounded-3xl p-5 border border-slate-200 shadow-xs relative overflow-hidden">

            {/* Camera Header with Controls */}
            <div className="flex flex-wrap items-center justify-between mb-3 gap-2">
              <div className="flex items-center space-x-2">
                <span className={`w-2.5 h-2.5 rounded-full ${isCameraOn ? 'bg-emerald-500 animate-ping' : 'bg-slate-400'}`}></span>
                <span className="font-bold text-sm text-slate-900 flex items-center space-x-1.5">
                  <Camera className="w-4 h-4 text-teal-600" />
                  <span>{t('cameraStatus')}</span>
                </span>
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                  isCameraOn ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-500'
                }`}>
                  {isCameraOn ? 'Live Webcam Connected' : 'Camera Off'}
                </span>
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full flex items-center space-x-1 ${
                  backendStatus === 'connected'
                    ? 'bg-teal-50 text-teal-700 border border-teal-200'
                    : backendStatus === 'unreachable'
                    ? 'bg-rose-50 text-rose-700 border border-rose-200'
                    : 'bg-slate-100 text-slate-500'
                }`}>
                  {backendStatus === 'unreachable' ? <WifiOff className="w-3 h-3" /> : <Wifi className="w-3 h-3" />}
                  <span>
                    {backendStatus === 'connected'
                      ? 'Backend Online'
                      : backendStatus === 'unreachable'
                      ? 'Backend Offline'
                      : 'Checking API...'}
                  </span>
                </span>
              </div>

              {/* Camera & Recognition Action Buttons */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => setIsMirrored(prev => !prev)}
                  title="Mirror Camera Feed"
                  className={`p-1.5 rounded-xl border text-xs transition ${
                    isMirrored ? 'border-teal-300 bg-teal-50 text-teal-700' : 'border-slate-200 text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  <FlipHorizontal className="w-4 h-4" />
                </button>

                <div className="flex items-center rounded-xl border border-slate-200 overflow-hidden text-[11px] font-bold" role="group" aria-label="Recognition mode">
                  {[['colour', wordCount ? `Words (${wordCount})` : 'Words'], ['sentence', 'Sentences'], ['builtin', 'Built-in words'], ['letter', 'Letter / Digit']].map(([key, label]) => (
                    <button
                      key={key}
                      onClick={() => handleModeChange(key)}
                      aria-pressed={recogMode === key}
                      title={MODE_LABELS[key]}
                      className={`px-2.5 py-1.5 transition ${recogMode === key ? 'bg-teal-600 text-white' : 'bg-white text-slate-600 hover:bg-slate-100'}`}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {!isRecognitionActive ? (
                  <button
                    onClick={handleStartRecognition}
                    className="px-3 py-1.5 rounded-xl text-xs font-bold bg-royal-600 hover:bg-royal-700 text-white transition flex items-center space-x-1.5 shadow-xs"
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>Start Recognition</span>
                  </button>
                ) : (
                  <button
                    onClick={handleStopRecognition}
                    className="px-3 py-1.5 rounded-xl text-xs font-bold bg-amber-500 hover:bg-amber-600 text-white transition flex items-center space-x-1.5 shadow-xs"
                  >
                    <Square className="w-3.5 h-3.5" />
                    <span>Stop Recognition</span>
                  </button>
                )}

                <button
                  onClick={() => (isCameraOn ? stopCamera() : startCamera())}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 ${
                    isCameraOn
                      ? 'bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100'
                      : 'bg-teal-600 text-white hover:bg-teal-700 shadow-xs'
                  }`}
                >
                  {isCameraOn ? <CameraOff className="w-3.5 h-3.5" /> : <Camera className="w-3.5 h-3.5" />}
                  <span>{isCameraOn ? 'Stop Camera' : 'Turn Camera On'}</span>
                </button>
              </div>
            </div>

            {/* Two-Hand & Recognition Status Bar */}
            <div className="mb-3 grid grid-cols-3 gap-2 text-[11px]">
              <div className={`px-3 py-1.5 rounded-xl border font-bold flex items-center justify-between ${
                leftHandDetected ? 'bg-cyan-50 border-cyan-300 text-cyan-800' : 'bg-slate-50 border-slate-200 text-slate-500'
              }`}>
                <span className="flex items-center space-x-1.5">
                  <Hand className="w-3.5 h-3.5" />
                  <span>Left Hand</span>
                </span>
                <span>{leftHandDetected ? 'Detected' : 'Not Detected'}</span>
              </div>

              <div className={`px-3 py-1.5 rounded-xl border font-bold flex items-center justify-between ${
                rightHandDetected ? 'bg-emerald-50 border-emerald-300 text-emerald-800' : 'bg-slate-50 border-slate-200 text-slate-500'
              }`}>
                <span className="flex items-center space-x-1.5">
                  <Hand className="w-3.5 h-3.5" />
                  <span>Right Hand</span>
                </span>
                <span>{rightHandDetected ? 'Detected' : 'Not Detected'}</span>
              </div>

              <div className="px-3 py-1.5 rounded-xl border border-slate-200 bg-slate-50 text-slate-700 font-bold flex items-center justify-between">
                <span className="flex items-center space-x-1.5">
                  <Activity className="w-3.5 h-3.5 text-teal-600" />
                  <span>Status</span>
                </span>
                <span className="uppercase text-[10px]">{recognitionStatus}</span>
              </div>
            </div>

            {backendStatus === 'unreachable' && backendError && (
              <div className="mb-3 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-900 text-xs flex items-center justify-between gap-2">
                <div className="flex items-center space-x-2">
                  <WifiOff className="w-4 h-4 text-rose-600 shrink-0" />
                  <span>{backendError}</span>
                </div>
                <button
                  onClick={checkBackendConnection}
                  className="px-2.5 py-1 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-[11px] font-bold shrink-0 transition"
                >
                  Retry
                </button>
              </div>
            )}

            {cameraError && (
              <div className="mb-3 p-3 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center space-x-2">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                <span>{cameraError}</span>
              </div>
            )}

            {/* LIVE WEBCAM VIDEO VIEWPORT WITH TWO-HAND SKELETAL CANVAS OVERLAY */}
            <div className="relative aspect-video rounded-2xl bg-slate-950 overflow-hidden border border-slate-800 flex items-center justify-center">

              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`w-full h-full object-cover ${isMirrored ? 'scale-x-[-1]' : ''} ${!isCameraOn ? 'hidden' : ''}`}
              />

              <canvas
                ref={canvasRef}
                className={`absolute inset-0 w-full h-full object-cover pointer-events-none ${isMirrored ? 'scale-x-[-1]' : ''} ${!isCameraOn ? 'hidden' : ''}`}
              />

              {!isCameraOn && (
                <div className="text-center p-6 space-y-3">
                  <div className="w-16 h-16 rounded-3xl bg-slate-800 text-slate-400 mx-auto flex items-center justify-center">
                    <Camera className="w-8 h-8 text-teal-400" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-200">Webcam Not Started</h4>
                    <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
                      Click "Start Recognition" or "Turn Camera On" above for real-time two-hand ISL recognition.
                    </p>
                  </div>
                  <button
                    onClick={handleStartRecognition}
                    className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold transition shadow-md"
                  >
                    Start Two-Hand Recognition
                  </button>
                </div>
              )}

              {/* Hand Detection Target Zone HUD */}
              {isCameraOn && (
                <div className="absolute inset-x-6 inset-y-5 pointer-events-none border-2 border-dashed border-teal-400/35 rounded-2xl flex flex-col justify-between p-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className={`px-3 py-1 rounded-xl border text-xs font-mono flex items-center space-x-2 backdrop-blur-md ${statusBadgeColor}`}>
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>
                        {currentSign && confidence !== null
                          ? `Sign: ${currentSign} (${Math.round(confidence * 100)}%)`
                          : statusMessage}
                      </span>
                    </div>

                    <div className="text-[10px] font-mono px-2.5 py-1 rounded-md bg-slate-950/80 text-teal-300 border border-slate-700">
                      {leftHandDetected && rightHandDetected
                        ? '2 Hands (128-D)'
                        : leftHandDetected || rightHandDetected
                        ? '1 Hand Active'
                        : '0 Hands'}
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-[10px] font-mono text-teal-300/80">
                    <span className="bg-slate-950/70 px-2 py-0.5 rounded">
                      Static: {engineInfo.engine_mode}
                    </span>
                    <span className="bg-slate-950/70 px-2 py-0.5 rounded">
                      Seq: {engineInfo.sequence_model_loaded ? engineInfo.sequence_mode : 'Temporal Smoothed'}
                    </span>
                  </div>
                </div>
              )}

              {/* Low confidence / no-hand banner */}
              {isCameraOn && isRecognitionActive && (recognitionStatus === 'low_confidence' || recognitionStatus === 'uncertain') && (
                <div className="absolute inset-x-4 bottom-4 bg-rose-950/90 text-rose-100 p-2.5 rounded-xl border border-rose-500/60 text-xs flex items-center space-x-2">
                  <AlertTriangle className="w-4 h-4 text-rose-300 shrink-0" />
                  <span>{statusMessage || 'Unable to recognize sign cleanly. Please retry.'}</span>
                </div>
              )}
            </div>

            {/* Camera Snapshot & Toolbar */}
            {isCameraOn && (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 p-2 bg-slate-50 rounded-2xl border border-slate-200">
                <div className="flex items-center space-x-2">
                  <button
                    onClick={captureSnapshotSign}
                    disabled={isSnapshotLoading}
                    title="One-shot check of the current hand pose against the built-in (rule-based) words only"
                    className="px-3.5 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold flex items-center space-x-1.5 transition shadow-xs disabled:opacity-50"
                  >
                    {isSnapshotLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                    <span>{isSnapshotLoading ? 'Analyzing...' : 'Capture Snapshot'}</span>
                  </button>
                  <button
                    onClick={captureAlphabetSnapshot}
                    disabled={isSnapshotLoading}
                    title="Recognise an ISL alphabet letter (A-Z) or digit (1-10) shown to the camera"
                    className="px-3.5 py-2 rounded-xl bg-slate-700 hover:bg-slate-800 text-white text-xs font-bold flex items-center space-x-1.5 transition shadow-xs disabled:opacity-50"
                  >
                    <span>Letter / Digit</span>
                  </button>
                  <span className="text-[11px] text-slate-500 font-medium">
                    {isRecognitionActive ? 'Continuous streaming active' : 'Recognition paused'}
                  </span>
                </div>

                {lastCapturedTime && (
                  <span className="text-[11px] text-slate-400 font-mono">
                    Last Sign: {lastCapturedTime}
                  </span>
                )}
              </div>
            )}

            {/* Accumulated Continuous Sentence & Gloss Sequence Panel */}
            <div className="mt-4 p-4 rounded-2xl bg-slate-900 text-white space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-bold text-teal-300 uppercase tracking-wider">
                  Continuous ISL Sentence Output
                </span>
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    onClick={handleFinalizeSentenceToStream}
                    disabled={glossSequence.length === 0}
                    className="px-2.5 py-1 rounded-lg bg-royal-600 hover:bg-royal-700 disabled:opacity-40 text-white text-xs font-bold flex items-center space-x-1 transition"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Send Sentence</span>
                  </button>
                  <button
                    onClick={() => speakText(activeSentenceDisplay)}
                    disabled={!activeSentenceDisplay}
                    className="px-2.5 py-1 rounded-lg bg-teal-600 hover:bg-teal-700 disabled:opacity-40 text-white text-xs font-bold flex items-center space-x-1 transition"
                  >
                    <Volume2 className="w-3.5 h-3.5" />
                    <span>Speak Sentence</span>
                  </button>
                  <button
                    onClick={handleClearSentence}
                    className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-bold flex items-center space-x-1 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Clear Sentence</span>
                  </button>
                </div>
              </div>

              {/* Continuous Recognition Progress Bar */}
              <div className="grid grid-cols-3 gap-2 text-[10px] font-mono text-slate-300">
                <div className="bg-slate-950/70 px-2.5 py-1.5 rounded-lg border border-slate-800">
                  <div className="flex justify-between mb-1">
                    <span>Hold Stability</span>
                    <span>{sequenceProgress.stabilityCount}/{sequenceProgress.stabilityRequired}</span>
                  </div>
                  <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-emerald-400 transition-all"
                      style={{ width: `${Math.min(100, (sequenceProgress.stabilityCount / Math.max(1, sequenceProgress.stabilityRequired)) * 100)}%` }}
                    />
                  </div>
                </div>

                <div className="bg-slate-950/70 px-2.5 py-1.5 rounded-lg border border-slate-800">
                  <div className="flex justify-between mb-1">
                    <span>Rolling Window</span>
                    <span>{sequenceProgress.bufferFill}/{sequenceProgress.bufferCapacity}</span>
                  </div>
                  <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-cyan-400 transition-all"
                      style={{ width: `${Math.min(100, (sequenceProgress.bufferFill / Math.max(1, sequenceProgress.bufferCapacity)) * 100)}%` }}
                    />
                  </div>
                </div>

                <div className="bg-slate-950/70 px-2.5 py-1.5 rounded-lg border border-slate-800">
                  <div className="flex justify-between mb-1">
                    <span>Pause Finish</span>
                    <span>{sequenceProgress.pauseFrames}/{sequenceProgress.pauseCompleteThreshold}</span>
                  </div>
                  <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-amber-400 transition-all"
                      style={{ width: `${Math.min(100, (sequenceProgress.pauseFrames / Math.max(1, sequenceProgress.pauseCompleteThreshold)) * 100)}%` }}
                    />
                  </div>
                </div>
              </div>

              {/* Gloss tokens */}
              <div className="flex flex-wrap items-center gap-1.5 min-h-[24px]">
                <span className="text-[10px] font-mono text-slate-400 uppercase mr-1">Glosses:</span>
                {glossSequence.length === 0 ? (
                  <span className="text-xs text-slate-500 italic">No signs accumulated yet...</span>
                ) : (
                  glossSequence.map((g, idx) => (
                    <span
                      key={`${g}-${idx}`}
                      className="px-2 py-0.5 rounded-md bg-teal-500/20 border border-teal-400/40 text-teal-200 text-[11px] font-mono font-bold"
                    >
                      {g}
                    </span>
                  ))
                )}
              </div>

              {/* Decoded sentence */}
              <div className="p-3 rounded-xl bg-slate-950/80 border border-slate-800 text-sm font-semibold text-white min-h-[44px] flex items-center justify-between">
                <span>
                  {activeSentenceDisplay || <span className="text-slate-500 font-normal">Perform consecutive ISL signs to build a sentence...</span>}
                </span>
                {accumulatedSentence && (
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded ml-2 shrink-0 ${
                    grammarMatched ? 'bg-emerald-500/20 text-emerald-300' : 'bg-slate-800 text-slate-400'
                  }`}>
                    {grammarMatched ? 'ISL Grammar Matched' : 'Raw Gloss Order'}
                  </span>
                )}
              </div>
            </div>

            {/* Trilingual Current Sign Display Card (No hardcoded Hello default) */}
            <div className="mt-4 p-4 rounded-2xl bg-teal-50 border border-teal-200 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-teal-800 uppercase tracking-wider flex items-center space-x-1.5">
                  <Hand className="w-3.5 h-3.5 text-teal-600" />
                  <span>Current Recognized ISL Sign</span>
                </span>
                <button
                  onClick={() => currentTranslation && speakText(currentTranslation.speech)}
                  disabled={!currentTranslation}
                  className="px-2.5 py-1 rounded-lg bg-teal-600 hover:bg-teal-700 disabled:opacity-40 text-white text-xs font-bold flex items-center space-x-1 transition shadow-xs"
                >
                  <Volume2 className="w-3.5 h-3.5" />
                  <span>{t('speakAloud')}</span>
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
                <div className="bg-white p-2.5 rounded-xl border border-teal-100 shadow-2xs">
                  <span className="text-[10px] font-bold text-slate-400 block uppercase">English</span>
                  <span className="text-sm font-extrabold text-teal-900">
                    {currentSign || 'No sign detected'}
                  </span>
                </div>
                <div className="bg-white p-2.5 rounded-xl border border-teal-100 shadow-2xs">
                  <span className="text-[10px] font-bold text-slate-400 block uppercase">Telugu (తెలుగు)</span>
                  <span className="text-sm font-extrabold text-teal-900">
                    {currentSign ? (TRILINGUAL_DICTIONARY[currentSign]?.te || currentSign) : '—'}
                  </span>
                </div>
                <div className="bg-white p-2.5 rounded-xl border border-teal-100 shadow-2xs">
                  <span className="text-[10px] font-bold text-slate-400 block uppercase">Hindi (हिन्दी)</span>
                  <span className="text-sm font-extrabold text-teal-900">
                    {currentSign ? (TRILINGUAL_DICTIONARY[currentSign]?.hi || currentSign) : '—'}
                  </span>
                </div>
              </div>
            </div>

            {recogMode === 'sentence' && sentenceChoices.items.length > 0 && (
              <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-3">
                <p className="text-xs font-bold text-slate-800 mb-2">
                  {sentenceChoices.picked ? 'Sent. Wrong sentence? Tap the right one:' : 'Not sure - tap the sentence you signed:'}
                </p>
                <div className="flex flex-col gap-1.5">
                  {sentenceChoices.items.map(c => (
                    <button
                      key={c.text}
                      disabled={sentenceChoices.picked === c.text}
                      onClick={() => {
                        appendDeafMessage('ISL Sentence (chosen)', c.text, null, c.text);
                        speakText(c.text);
                        setCurrentSign(c.text);
                        setSentenceChoices(prev => ({ ...prev, picked: c.text }));
                      }}
                      className={`text-left px-3 py-2 rounded-xl text-xs border transition ${sentenceChoices.picked === c.text ? 'bg-emerald-100 border-emerald-300 text-emerald-900' : 'bg-white border-slate-200 hover:bg-amber-100 text-slate-800'}`}
                    >
                      {c.text} <span className="text-slate-400">({Math.round(100 * c.p)}%)</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {recogMode === 'sentence' && <SentencePanel />}

            {recogMode === 'colour' && (
              <TeachPanel teachWord={teachWord} onTeachWordChange={handleTeachToggle} refreshKey={teachTick} recognitionActive={isRecognitionActive}
                          handsVisible={leftHandDetected || rightHandDetected} note={teachNote} />
            )}

          </div>

          {/* HEARING USER VOICE INPUT SECTION */}
          <div className="bg-white rounded-3xl p-5 border border-slate-200 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div className="flex items-center space-x-2">
                <Mic className="w-4 h-4 text-sky-600" />
                <span className="font-bold text-sm text-slate-900">{t('micStatus')}</span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={startRecording}
                  disabled={voiceState !== 'idle'}
                  className="px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 bg-sky-600 text-white hover:bg-sky-700 disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  <Mic className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Start Recording</span>
                </button>
                <button
                  type="button"
                  onClick={stopRecording}
                  disabled={voiceState !== 'recording'}
                  className="px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 bg-rose-500 text-white hover:bg-rose-600 disabled:bg-slate-100 disabled:text-slate-400 disabled:cursor-not-allowed"
                >
                  <Square className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Stop Recording</span>
                </button>
              </div>
            </div>

            <div role="status" aria-live="polite" className="min-h-[1.5rem] mb-2 text-xs font-semibold">
              {voiceState === 'requesting' && (
                <span className="inline-flex items-center space-x-1.5 text-slate-600">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                  <span>Waiting for microphone permission...</span>
                </span>
              )}
              {voiceState === 'recording' && (
                <span className="inline-flex items-center space-x-2 text-rose-600">
                  <span className="relative flex w-2.5 h-2.5" aria-hidden="true">
                    <span className="absolute inline-flex w-full h-full rounded-full bg-rose-400 opacity-75 animate-ping" />
                    <span className="relative inline-flex w-2.5 h-2.5 rounded-full bg-rose-500" />
                  </span>
                  <span>Recording...</span>
                  <span className="font-mono tabular-nums">{formatRecordingTime(recordingSeconds)}</span>
                </span>
              )}
              {voiceState === 'processing' && (
                <span className="inline-flex items-center space-x-1.5 text-sky-700">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                  <span>Transcribing your speech...</span>
                </span>
              )}
              {voiceState === 'idle' && (
                <span className={voiceError ? 'text-rose-600' : 'text-slate-500'}>
                  {voiceError
                    ? 'Error. See the message below; you can try again.'
                    : spokenText
                      ? 'Transcription completed. You can listen to it or record again.'
                      : 'Press Start Recording, speak, then press Stop Recording.'}
                </span>
              )}
            </div>

            <div className="p-3.5 rounded-2xl bg-sky-50/70 border border-sky-100 text-sm text-sky-950 font-medium">
              {spokenText ? (
                <>
                  "{spokenText}"
                  {speechConfidence !== null && (
                    <span className="block mt-1 text-[11px] font-semibold text-sky-700">
                      Confidence: {Math.round(speechConfidence * 100)}%
                    </span>
                  )}
                </>
              ) : (
                <span className="text-slate-400 font-normal">Your transcribed speech will appear here.</span>
              )}
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={speakTranscript}
                disabled={!spokenText || voiceState !== 'idle'}
                aria-label="Speak the transcribed text aloud"
                className="px-3 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 bg-sky-50 text-sky-700 border border-sky-200 hover:bg-sky-100 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <Volume2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Speak Text</span>
              </button>
              <button
                type="button"
                onClick={stopSpeaking}
                disabled={transcriptPlayback !== 'speaking'}
                aria-label="Stop speaking the transcribed text"
                className="px-3 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 bg-white text-slate-700 border border-slate-200 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <Square className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Stop Speaking</span>
              </button>
              <span className="text-[11px] font-semibold text-slate-500" aria-live="polite">
                {transcriptPlayback === 'speaking' && 'Speaking...'}
                {transcriptPlayback === 'stopped' && 'Stopped.'}
                {transcriptPlayback === 'completed' && 'Finished speaking.'}
              </span>
            </div>
            {transcriptPlaybackError && (
              <p role="alert" className="mt-2 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2">
                {transcriptPlaybackError}
              </p>
            )}

            {voiceError && (
              <p role="alert" className="mt-2 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2 flex items-start space-x-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{voiceError}</span>
              </p>
            )}
            {voiceNotice && !voiceError && (
              <p className="mt-2 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
                {voiceNotice}
              </p>
            )}
          </div>

          {/* TEXT-TO-SPEECH OUTPUT SECTION (typed text) */}
          <section aria-labelledby="tts-output-heading" className="bg-white rounded-3xl p-5 border border-slate-200 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div className="flex items-center space-x-2">
                <Volume2 className="w-4 h-4 text-sky-600" aria-hidden="true" />
                <h3 id="tts-output-heading" className="font-bold text-sm text-slate-900">Text-to-Speech Output</h3>
              </div>
              <span
                role="status"
                aria-live="polite"
                className={`text-[11px] font-bold px-2.5 py-1 rounded-full border flex items-center space-x-1.5 ${
                  {
                    ready: 'bg-slate-50 text-slate-600 border-slate-200',
                    speaking: 'bg-sky-50 text-sky-700 border-sky-200',
                    stopped: 'bg-amber-50 text-amber-800 border-amber-200',
                    completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
                    error: 'bg-rose-50 text-rose-700 border-rose-200'
                  }[ttsStatus]
                }`}
              >
                {ttsStatus === 'speaking' && <span className="w-2 h-2 rounded-full bg-sky-500 animate-pulse" aria-hidden="true" />}
                <span>
                  {{ ready: 'Ready', speaking: 'Speaking', stopped: 'Stopped', completed: 'Completed', error: 'Error' }[ttsStatus]}
                </span>
              </span>
            </div>

            <label htmlFor="tts-output-text" className="sr-only">Text to speak aloud</label>
            <textarea
              id="tts-output-text"
              rows={4}
              maxLength={3000}
              value={ttsText}
              onChange={(e) => {
                setTtsText(e.target.value);
                if (ttsStatus !== 'speaking') {
                  setTtsStatus('ready');
                  setTtsError('');
                }
              }}
              placeholder="Type what you want to communicate..."
              className="w-full resize-y rounded-2xl bg-slate-50 border border-slate-200 px-3.5 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-300"
            />

            <div className="mt-2 flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-slate-500">Spoken in English</span>
              <span className="text-[11px] text-slate-400">{ttsText.length}/3000</span>
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={speakTypedText}
                disabled={!ttsText.trim()}
                aria-label="Speak the typed text aloud"
                className="px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 bg-sky-600 text-white hover:bg-sky-700 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <Volume2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Speak Text</span>
              </button>
              <button
                type="button"
                onClick={stopSpeaking}
                disabled={ttsStatus !== 'speaking'}
                aria-label="Stop speaking the typed text"
                className="px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 bg-rose-500 text-white hover:bg-rose-600 disabled:bg-slate-100 disabled:text-slate-400 disabled:cursor-not-allowed"
              >
                <Square className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Stop Speaking</span>
              </button>
              <button
                type="button"
                onClick={clearTypedText}
                disabled={!ttsText}
                aria-label="Clear the typed text"
                className="px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 bg-white text-slate-700 border border-slate-200 hover:bg-slate-50 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Clear Text</span>
              </button>
            </div>

            {ttsStatus === 'speaking' && ttsVoiceName && (
              <p className="mt-2 text-[11px] text-slate-500">Voice: {ttsVoiceName}</p>
            )}
            {ttsError && (
              <p role="alert" className="mt-2 text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2 flex items-start space-x-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{ttsError}</span>
              </p>
            )}
          </section>

        </div>

        {/* RIGHT COLUMN: Real-Time Conversation Stream (5 Cols) */}
        <div className="lg:col-span-5 bg-white rounded-3xl p-5 border border-slate-200 shadow-xs flex flex-col h-[700px]">

          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div>
              <h3 className="font-bold text-sm text-slate-900">Conversation Stream</h3>
              <p className="text-[11px] text-slate-500">Live bidirectional dialogue history</p>
            </div>
            <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
              {messages.length} Messages
            </span>
          </div>

          {/* Dialogue Messages Scroll Area */}
          <div className="flex-1 overflow-y-auto py-4 space-y-3">
            {messages.length === 0 ? (
              <div className="text-center text-xs text-slate-400 py-12">
                No conversation turns recorded yet. Start signing or record voice to begin dialogue.
              </div>
            ) : (
              messages.map(msg => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${msg.sender === 'deaf' ? 'items-start' : 'items-end'}`}
                >
                  <div className={`flex items-center space-x-1 text-[11px] font-bold mb-1 ${
                    msg.sender === 'deaf' ? 'text-teal-700' : 'text-sky-700'
                  }`}>
                    <span>{msg.sender === 'deaf' ? 'Deaf User (ISL Camera)' : 'Hearing User (Voice)'}</span>
                    <span className="text-slate-400 font-normal">· {msg.time}</span>
                  </div>

                  <div className={`p-3 rounded-2xl text-xs sm:text-sm font-medium max-w-[88%] shadow-xs ${
                    msg.sender === 'deaf'
                      ? 'bg-teal-50 text-teal-950 border border-teal-200 rounded-tl-xs'
                      : 'bg-sky-50 text-sky-950 border border-sky-200 rounded-tr-xs'
                  }`}>
                    "{msg.text}"
                    {msg.sender === 'deaf' && (
                      <div className="mt-1 flex items-center space-x-2 text-[10px] text-teal-700">
                        <span>{typeof msg.confidence === "number" ? `Match: ${(msg.confidence * 100).toFixed(0)}%` : "Typed / no model score"}</span>
                        <button
                          onClick={() => speakText(msg.text)}
                          className="hover:underline flex items-center space-x-0.5"
                        >
                          <Volume2 className="w-3 h-3 ml-1" />
                          <span>Speak</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Custom Typed Message Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!customInput.trim()) return;
              setMessages(prev => [
                ...prev,
                {
                  id: Date.now(),
                  sender: 'deaf',
                  text: customInput,
                  confidence: null,
                  time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
                }
              ]);
              speakText(customInput);
              setCustomInput('');
            }}
            className="pt-3 border-t border-slate-100 flex items-center space-x-2"
          >
            <input
              type="text"
              value={customInput}
              onChange={(e) => setCustomInput(e.target.value)}
              placeholder="Type custom text to speak aloud..."
              className="flex-1 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs focus:outline-teal-500"
            />
            <button
              type="submit"
              className="p-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white transition"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>

        </div>

      </div>

    </div>
  );
};

export default LiveHub;
