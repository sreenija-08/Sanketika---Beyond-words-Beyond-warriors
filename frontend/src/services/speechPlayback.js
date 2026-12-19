// Shared text-to-speech playback for SANKETIKA.
//
// Primary engine: the browser's SpeechSynthesis API (the same engine the Live Hub
// already uses), with a voice chosen per language (English / Telugu / Hindi).
// Fallback: the existing backend endpoint POST /api/speech/synthesize, used only when
// the browser has no SpeechSynthesis at all. Its server voices are English-only, so the
// fallback is limited to English text.
//
// Only one playback runs at a time: starting a new one stops the previous one, and the
// previous owner is told through its onStopped callback.
import { synthesizeSpeech } from './api';

export const SPEECH_LANGUAGES = {
  en: 'English',
  te: 'Telugu',
  hi: 'Hindi'
};

let activeToken = 0;
let activeAudio = null;
let activeCallbacks = null;

export function isSpeechSynthesisSupported() {
  return (
    typeof window !== 'undefined' &&
    Boolean(window.speechSynthesis) &&
    typeof window.SpeechSynthesisUtterance === 'function'
  );
}

/** Two-letter language of a text, from its script (Telugu, Devanagari, otherwise English). */
export function detectTextLanguage(text = '') {
  if (/[ఀ-౿]/.test(text)) return 'te';
  if (/[ऀ-ॿ]/.test(text)) return 'hi';
  return 'en';
}

function baseLang(lang) {
  return (lang || 'en').toLowerCase().replace('_', '-').split('-')[0];
}

/** Resolves with the browser's voices; waits briefly for them to load if needed. */
export function loadVoices(timeoutMs = 1500) {
  if (!isSpeechSynthesisSupported()) return Promise.resolve([]);
  const synth = window.speechSynthesis;
  const now = synth.getVoices();
  if (now.length) return Promise.resolve(now);
  return new Promise((resolve) => {
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      synth.removeEventListener?.('voiceschanged', finish);
      resolve(synth.getVoices());
    };
    synth.addEventListener?.('voiceschanged', finish);
    setTimeout(finish, timeoutMs);
  });
}

/** Best voice for a language: an Indian (xx-IN) voice first, then the default, then any. */
export function pickVoice(voices, lang) {
  const base = baseLang(lang);
  const norm = (v) => (v.lang || '').toLowerCase().replace('_', '-');
  const matches = (voices || []).filter((v) => norm(v).split('-')[0] === base);
  if (!matches.length) return null;
  return matches.find((v) => norm(v) === `${base}-in`) || matches.find((v) => v.default) || matches[0];
}

/**
 * Splits text into speakable pieces in their original order, keeping all punctuation.
 * Long single utterances are cut off by some browsers, so pieces stay short.
 */
export function splitForSpeech(text, maxLen = 180) {
  const sentences = text
    .replace(/\r\n/g, '\n')
    .split(/(?<=[.!?।॥])\s+|\n+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const pieces = [];
  for (const sentence of sentences) {
    if (sentence.length <= maxLen) {
      pieces.push(sentence);
      continue;
    }
    let current = '';
    for (const word of sentence.split(/(?<=[,;:])\s+|\s+/)) {
      if (current && (current + ' ' + word).length > maxLen) {
        pieces.push(current);
        current = word;
      } else {
        current = current ? `${current} ${word}` : word;
      }
    }
    if (current) pieces.push(current);
  }
  return pieces;
}

/** Stops whatever is being spoken right now and tells its owner it was stopped. */
export function stopSpeaking() {
  activeToken += 1;
  const callbacks = activeCallbacks;
  activeCallbacks = null;
  if (activeAudio) {
    activeAudio.onended = null;
    activeAudio.onerror = null;
    activeAudio.pause();
    activeAudio = null;
  }
  if (isSpeechSynthesisSupported()) window.speechSynthesis.cancel();
  callbacks?.onStopped?.();
}

/**
 * Speaks text aloud. Callbacks: onStart({ voiceName, engine }), onEnd(), onStopped(), onError(message).
 * Exactly one of onEnd / onStopped / onError is called for each started playback.
 */
export async function speak(text, { lang = 'en', rate = 0.95, onStart, onEnd, onStopped, onError } = {}) {
  stopSpeaking();
  const token = ++activeToken;
  const isCurrent = () => token === activeToken;
  const finish = (cb, arg) => {
    if (!isCurrent()) return;
    activeToken += 1;
    activeCallbacks = null;
    activeAudio = null;
    cb?.(arg);
  };

  const trimmed = (text || '').trim();
  if (!trimmed) {
    onError?.('There is no text to speak.');
    return;
  }
  const base = baseLang(lang);
  const label = SPEECH_LANGUAGES[base] || base;
  activeCallbacks = { onStopped };

  if (isSpeechSynthesisSupported()) {
    const voices = await loadVoices();
    if (!isCurrent()) return;
    const voice = pickVoice(voices, base);
    if (!voice) {
      finish(onError, `This browser has no ${label} voice. Open SANKETIKA in Microsoft Edge, which includes ${label} voices, or add a ${label} voice in your device's speech settings. Type ${label} in its own script for correct pronunciation.`);
      return;
    }
    const synth = window.speechSynthesis;
    const pieces = splitForSpeech(trimmed);
    synth.cancel();
    pieces.forEach((piece, index) => {
      const utterance = new SpeechSynthesisUtterance(piece);
      utterance.voice = voice;
      utterance.lang = voice.lang;
      utterance.rate = rate;
      if (index === 0) {
        utterance.onstart = () => {
          if (isCurrent()) onStart?.({ voiceName: voice.name, engine: 'browser' });
        };
      }
      if (index === pieces.length - 1) {
        utterance.onend = () => finish(onEnd);
      }
      utterance.onerror = (event) => {
        if (!isCurrent()) return;
        if (event.error === 'interrupted' || event.error === 'canceled') {
          // Something else cancelled the browser's speech queue.
          finish(onStopped);
          return;
        }
        synth.cancel();
        finish(onError, `Speech playback failed (${event.error || 'unknown error'}).`);
      };
      synth.speak(utterance);
    });
    // Some browsers leave the queue paused after an earlier cancel().
    if (synth.paused) synth.resume();
    return;
  }

  // No browser speech engine: fall back to the existing server TTS (English voices only).
  if (base !== 'en') {
    finish(onError, `This browser cannot speak text, and the server voice supports English only, so ${label} text cannot be spoken here.`);
    return;
  }
  try {
    const res = await synthesizeSpeech(trimmed, 'en-IN');
    if (!isCurrent()) return;
    const audio = new Audio(`data:audio/${res.format || 'mp3'};base64,${res.audio_base64}`);
    activeAudio = audio;
    audio.onended = () => finish(onEnd);
    audio.onerror = () => finish(onError, 'The synthesized audio could not be played.');
    await audio.play();
    if (isCurrent()) onStart?.({ voiceName: 'Server voice', engine: 'server' });
  } catch (err) {
    finish(onError, err?.message || 'Speech synthesis failed.');
  }
}
