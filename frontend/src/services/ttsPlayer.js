// Read-aloud player for the Universal Translator. One session at a time: starting anything stops what was playing.
//
// Why it exists (root causes of "no sound", "plays only after toggling" and "clicks interfere"):
//  * The old button showed a mute icon labelled "Stop speaking" while the server was still generating the audio
//    (5-10 s for Telugu/Hindi). People clicked it again; that cancelled the pending audio, so nothing played. The next
//    click hit the now-cached audio and played at once.
//  * Server audio was generated for the whole text before anything played.
// Here every state is explicit (idle / loading / playing / paused / ended / stopped / error), a click while loading is
// ignored instead of cancelling, the server reads sentence by sentence (the first sentence plays while the next is
// being made), and stale work is dropped by a session token, never played.
//
// Voices: the device's own voice for the language when it has one (instant), else the server's voice for that
// language (offline MMS-TTS for Telugu/Hindi, server voice for English). A language is never read with another
// language's voice: when neither exists the state is an error that says so.
//
// The core is plain JS with injected dependencies so it is tested in Node (tests/ttsPlayer.test.mjs).

import { splitForSpeech } from './voiceMatch.js';

export const RATES = [0.75, 1, 1.25];
const DEVICE_BASE_RATE = 0.95;             // device voices read a little fast for translated text
const DEVICE_START_TIMEOUT_MS = 5000;
const VOICE_WAIT_MS = 1500;

/** Sentences for the server voice. A piece of one or two words is joined to its neighbour: the Telugu/Hindi voices
 * mispronounce a lone word, and very short requests waste a round trip. */
export function segmentsForServer(text, max = 220) {
  const parts = splitForSpeech(text, max);
  const out = [];
  const words = (s) => s.split(/\s+/).filter(Boolean).length;
  for (const p of parts) {
    const last = out[out.length - 1];
    if (last && (words(last) < 3 || words(p) < 3) && last.length + 1 + p.length <= max) out[out.length - 1] = `${last} ${p}`;
    else out.push(p);
  }
  return out;
}

const IDLE = Object.freeze({ key: null, status: 'idle', error: null, notice: null, source: null, segment: 0, segments: 0 });

/**
 * deps:
 *   synth                speechSynthesis-like ({speak, cancel, getVoices}) or null
 *   makeUtterance(text)  -> SpeechSynthesisUtterance-like
 *   pickVoice(voices, lang) -> voice or null (never another language)
 *   fetchAudio(text, lang, signal) -> Promise<{url, skipped}>   server voice for one segment
 *   makeAudio(url)       -> HTMLAudioElement-like (play() returns a promise, pause(), playbackRate, onended, onerror)
 *   serverLanguages()    -> ['te', 'hi', ...] languages the server can read
 *   langName(code)       -> 'Telugu'
 *   setTimeout/clearTimeout (optional, for tests)
 */
export function createTtsPlayer(deps) {
  const {
    synth = null, makeUtterance, pickVoice, fetchAudio, makeAudio,
    serverLanguages = () => [], langName = (c) => c,
    setTimeout: later = globalThis.setTimeout.bind(globalThis), clearTimeout: cancelLater = globalThis.clearTimeout.bind(globalThis),
    deviceStartTimeoutMs = DEVICE_START_TIMEOUT_MS, voiceWaitMs = VOICE_WAIT_MS,
  } = deps;

  let state = IDLE;
  let rate = 1;
  let session = null;                  // { id, key, text, lang, abort, audio, mode, index, parts, fetches }
  let nextId = 0;
  const listeners = new Set();

  const emit = (patch) => {
    state = Object.freeze({ ...state, ...patch, rate });
    listeners.forEach((fn) => { try { fn(state); } catch { /* a listener's problem is not the player's */ } });
  };
  const live = (s) => s && session === s;

  function teardown() {
    const s = session;
    session = null;
    if (!s) return;
    s.abort?.abort();
    if (s.timer) cancelLater(s.timer);
    if (s.audio) { s.audio.onended = null; s.audio.onerror = null; try { s.audio.pause(); } catch { /* ignore */ } }
    if (s.mode === 'device' && synth) { try { synth.cancel(); } catch { /* ignore */ } }
  }

  function fail(s, message) {
    if (!live(s)) return;
    teardown();
    emit({ key: s.key, status: 'error', error: message, source: s.mode });
  }

  // ---------------------------------------------------------------- device voice

  async function waitForVoices() {
    if (!synth) return [];
    let list = synth.getVoices() || [];
    const until = Date.now() + voiceWaitMs;
    while (!list.length && Date.now() < until) {
      await new Promise((r) => later(r, Math.max(1, Math.min(100, until - Date.now()))));
      list = synth.getVoices() || [];
    }
    return list;
  }

  /** Speaks parts[s.index] and onwards, one utterance at a time (so pause/resume and speed changes work per sentence). */
  function speakDevice(s) {
    if (!live(s)) return;
    const text = s.parts[s.index];
    const u = makeUtterance(text);
    u.voice = s.voice;
    u.lang = s.voice.lang;
    u.rate = DEVICE_BASE_RATE * rate;
    let started = false;
    s.timer = later(() => {
      if (!live(s) || started) return;
      // The voice never started (Chrome sometimes drops the first utterance, or an online voice is offline).
      try { synth.cancel(); } catch { /* ignore */ }
      if (s.index === 0 && !s.everStarted) fallbackToServer(s, 'did not start');
      else fail(s, `This device's ${langName(s.lang)} voice stopped responding. Press Retry.`);
    }, deviceStartTimeoutMs);
    u.onstart = () => {
      if (!live(s)) return;
      started = true;
      s.everStarted = true;
      cancelLater(s.timer);
      emit({ key: s.key, status: 'playing', source: 'device', segment: s.index, segments: s.parts.length, error: null });
    };
    u.onend = () => {
      if (!live(s) || s.utterance !== u) return;
      cancelLater(s.timer);
      if (s.index + 1 < s.parts.length) { s.index += 1; speakDevice(s); return; }
      session = null;
      emit({ key: s.key, status: 'ended', segment: 0 });
    };
    u.onerror = (ev) => {
      if (!live(s) || s.utterance !== u) return;           // cancelled by pause/stop/new session: not an error
      cancelLater(s.timer);
      const why = ev?.error || 'error';
      if (why === 'interrupted' || why === 'canceled') return;
      if (!s.everStarted) fallbackToServer(s, why);
      else fail(s, `This device's ${langName(s.lang)} voice failed (${why}). Press Retry.`);
    };
    s.utterance = u;
    synth.speak(u);
  }

  function fallbackToServer(s, why) {
    if (!live(s)) return;
    if (serverLanguages().includes(s.lang)) { startServer(s); return; }
    fail(s, `This device's ${langName(s.lang)} voice did not start (${why}), and the server has no ${langName(s.lang)} voice.`);
  }

  // ---------------------------------------------------------------- server voice

  function fetchPart(s, i) {
    if (!s.fetches[i]) {
      s.fetches[i] = Promise.resolve().then(() => fetchAudio(s.parts[i], s.lang, s.abort.signal));
      s.fetches[i].then(() => { s.ready[i] = true; }, () => {});   // errors are handled where awaited
    }
    return s.fetches[i];
  }

  function startServer(s) {
    s.mode = 'server';
    s.parts = segmentsForServer(s.text);
    s.fetches = [];
    s.ready = [];
    s.index = 0;
    s.skipped = [];
    emit({ key: s.key, status: 'loading', source: 'server', segment: 0, segments: s.parts.length, error: null });
    playServerPart(s);
  }

  async function playServerPart(s) {
    if (!live(s)) return;
    const i = s.index;
    let got;
    try {
      got = await fetchPart(s, i);
    } catch (e) {
      if (!live(s) || e?.name === 'AbortError') return;
      fail(s, e?.message || `The ${langName(s.lang)} audio could not be prepared.`);
      return;
    }
    if (!live(s)) return;
    if (i + 1 < s.parts.length) fetchPart(s, i + 1);     // prepare the next sentence while this one plays
    (got.skipped || []).forEach((c) => { if (!s.skipped.includes(c)) s.skipped.push(c); });
    const audio = makeAudio(got.url);
    audio.playbackRate = rate;
    if ('preservesPitch' in audio) audio.preservesPitch = true;
    s.audio = audio;
    audio.onended = () => {
      if (!live(s) || s.audio !== audio) return;
      if (s.index + 1 < s.parts.length) {
        s.index += 1;
        s.audio = null;
        emit({ key: s.key, status: s.ready[s.index] ? 'playing' : 'loading', segment: s.index });
        playServerPart(s);
        return;
      }
      session = null;
      emit({ key: s.key, status: 'ended', segment: 0, notice: skippedNotice(s) });
    };
    audio.onerror = () => fail(s, `The ${langName(s.lang)} audio could not be played in this browser.`);
    if (s.pausedBeforeStart) { emit({ key: s.key, status: 'paused' }); return; }
    try {
      await audio.play();
    } catch (e) {
      if (!live(s) || s.audio !== audio) return;
      if (e?.name === 'AbortError') return;                // paused/stopped before it began
      fail(s, e?.name === 'NotAllowedError'
        ? 'The browser blocked automatic playback. Press Retry to listen.'
        : `The ${langName(s.lang)} audio could not be played: ${e?.message || e}`);
      return;
    }
    if (!live(s) || s.audio !== audio) return;
    if (s.paused) return;
    emit({ key: s.key, status: 'playing', segment: i, notice: skippedNotice(s), error: null });
  }

  function skippedNotice(s) {
    if (!s.skipped?.length) return null;
    const list = s.skipped.slice(0, 6).map((c) => `“${c}”`).join(' ');
    return `The server's ${langName(s.lang)} voice cannot pronounce ${list}, so ${s.skipped.length === 1 ? 'that was' : 'those were'} skipped.`;
  }

  // ---------------------------------------------------------------- public API

  /** Starts reading text in lang from the beginning (stopping anything else). Resolves once the attempt is decided. */
  async function play(key, text, lang) {
    teardown();
    const clean = String(text || '').trim();
    if (!clean) { emit({ ...IDLE, key, status: 'error', error: 'There is no text to read aloud.' }); return; }
    const s = { id: ++nextId, key, text: clean, lang, abort: new AbortController(), fetches: [], index: 0, everStarted: false };
    session = s;
    emit({ ...IDLE, key, status: 'loading' });
    const voices = await waitForVoices();
    if (!live(s)) return;
    const voice = synth ? pickVoice(voices, lang) : null;
    if (voice) {
      s.mode = 'device';
      s.voice = voice;
      s.parts = splitForSpeech(clean);
      try { synth.cancel(); } catch { /* ignore */ }
      speakDevice(s);
      return;
    }
    if (serverLanguages().includes(lang)) { startServer(s); return; }
    fail(s, `No ${langName(lang)} voice is available on this device or on the server, so this translation can only be read as text.`);
  }

  function pause() {
    const s = session;
    if (!s || state.status !== 'playing') return;
    s.paused = true;
    if (s.mode === 'device') {
      // speechSynthesis.pause() is unreliable (ignored on Android, stops for good in some Chrome builds), so the
      // current sentence is cancelled and read again from its start on resume.
      s.utterance = null;
      cancelLater(s.timer);
      try { synth.cancel(); } catch { /* ignore */ }
    } else if (s.audio) {
      s.audio.pause();                                      // keeps currentTime: resume continues mid-sentence
    } else {
      s.pausedBeforeStart = true;
    }
    emit({ key: s.key, status: 'paused' });
  }

  function resume() {
    const s = session;
    if (!s || state.status !== 'paused') return;
    s.paused = false;
    if (s.mode === 'device') { speakDevice(s); return; }
    s.pausedBeforeStart = false;
    if (!s.audio) { emit({ key: s.key, status: 'loading' }); playServerPart(s); return; }
    s.audio.playbackRate = rate;
    emit({ key: s.key, status: 'playing' });
    Promise.resolve(s.audio.play()).catch((e) => {
      if (live(s) && e?.name !== 'AbortError') fail(s, `The ${langName(s.lang)} audio could not be resumed: ${e?.message || e}`);
    });
  }

  function stop() {
    const s = session;
    teardown();
    if (s) emit({ key: s.key, status: 'stopped', segment: 0 });
  }

  /** Forget everything (e.g. the translation it belonged to was replaced). */
  function reset() {
    teardown();
    emit({ ...IDLE });
  }

  function setRate(r) {
    if (!RATES.includes(r)) return;
    rate = r;
    if (session?.audio) session.audio.playbackRate = r;     // server audio changes at once; device voice from next sentence
    emit({});
  }

  return {
    play, pause, resume, stop, reset, setRate,
    getState: () => state,
    getRate: () => rate,
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
  };
}
