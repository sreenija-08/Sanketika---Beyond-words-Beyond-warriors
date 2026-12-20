// Universal Translator (/api/v1/translator). All calls need the login token. No keys live in the frontend:
// the backend talks to Google Cloud Translation / Gemini.
import { API_BASE_URL, getAuthHeaders, fetchJsonWithTimeout } from './api';
import { pickVoice } from './voiceMatch';

const BASE = `${API_BASE_URL}/api/v1/translator`;

export const TR_LANGUAGES = [
  { code: 'en', label: 'English', native: 'English', bcp47: 'en-IN' },
  { code: 'te', label: 'Telugu', native: 'తెలుగు', bcp47: 'te-IN' },
  { code: 'hi', label: 'Hindi', native: 'हिन्दी', bcp47: 'hi-IN' },
];
export const langName = (code) => TR_LANGUAGES.find(l => l.code === code)?.label || code;

function toError(res) {
  const d = res.data || {};
  const err = new Error(res.unreachable
    ? 'The SANKETIKA server is not reachable. Check that the backend is running, then try again.'
    : res.statusCode === 401 ? 'Your session has ended. Please sign in again.'
    : (typeof d.detail === 'string' && d.detail) || res.errorDetail || 'Something went wrong. Please try again.');
  err.status = res.statusCode;
  err.code = d.code || null;
  err.transcript = d.transcript || null;            // speech was recognised but translation failed
  err.transcriptLanguage = d.transcript_language || null;
  return err;
}

async function call(path, { method = 'GET', body, timeout = 45000, signal } = {}) {
  if (signal) return request(path, { method, body, timeout, signal });
  const headers = { ...getAuthHeaders() };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetchJsonWithTimeout(`${BASE}${path}`, {
    method, headers, body: body !== undefined ? JSON.stringify(body) : undefined,
  }, timeout);
  if (!res.ok) throw toError(res);
  return res.data;
}

function abortError() {
  const e = new Error('Cancelled.');
  e.name = 'AbortError';
  return e;
}

/** fetch that can be cancelled by the caller (a newer recording or translation) as well as by its own time limit.
 * A cancelled request rejects with name 'AbortError'; the page ignores those. */
async function request(path, { method = 'GET', body, form, timeout = 45000, signal } = {}) {
  if (signal?.aborted) throw abortError();
  const ctl = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; ctl.abort(); }, timeout);
  const onAbort = () => ctl.abort();
  signal?.addEventListener('abort', onAbort);
  const headers = { ...getAuthHeaders() };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  let res;
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body: form || (body !== undefined ? JSON.stringify(body) : undefined), signal: ctl.signal });
  } catch {
    if (signal?.aborted) throw abortError();
    if (timedOut) {
      const e = new Error('The server took too long to answer. Try again.');
      e.code = 'timeout';
      throw e;
    }
    throw toError({ unreachable: true, statusCode: 0 });
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', onAbort);
  }
  const data = await res.json().catch(() => null);
  if (signal?.aborted) throw abortError();
  if (!res.ok) throw toError({ statusCode: res.status, data, unreachable: res.status >= 502 && !data, errorDetail: `HTTP ${res.status}` });
  return data;
}

function recordingForm(blob, fields) {
  const form = new FormData();
  const ext = (blob.type || '').includes('ogg') ? 'ogg' : (blob.type || '').includes('mp4') ? 'm4a' : 'webm';
  form.append('audio_file', blob, `recording.${ext}`);
  Object.entries(fields).forEach(([k, v]) => { if (v !== undefined && v !== null) form.append(k, String(v)); });
  return form;
}

export const translatorApi = {
  capabilities: () => call('/capabilities'),
  translate: (payload, signal) => call('/translate', { method: 'POST', body: payload, signal }),
  history: (conversationId) => call(`/history${conversationId ? `?conversation_id=${encodeURIComponent(conversationId)}` : ''}`),
  deleteEntry: (id) => call(`/history/${id}`, { method: 'DELETE' }),
  clearHistory: () => call('/history', { method: 'DELETE' }),
  /** Server voice for one piece of text: Telugu/Hindi (offline MMS-TTS) or English (server voice). Rejects with code
   * voice_missing etc. One sentence takes about 1-3 s to make on the server. */
  tts: (text, lang, signal) => request('/tts', { method: 'POST', body: { text, lang }, timeout: 60000, signal }),

  /** Recording -> { transcript, language, engine, confidence, timings }. The page shows the transcript at once and then
   * calls translate() with it, so the person sees what was heard before the translation is ready. */
  transcribe: (blob, sourceLang, signal) => request('/speech/transcribe', { method: 'POST', form: recordingForm(blob, { source_lang: sourceLang }), timeout: 60000, signal }),

  /** Recording -> transcript -> translation in one request (kept for simple clients). */
  speech: (blob, fields, signal) => request('/speech', { method: 'POST', form: recordingForm(blob, fields), timeout: 90000, signal }),
};

export function newConversationId() {
  const rnd = (window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`).replace(/[^A-Za-z0-9-]/g, '');
  return `c-${rnd}`.slice(0, 64);
}

export async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch { /* fall back below */ }
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  document.body.removeChild(ta);
  return ok;
}

/** The device's own voice for a language (see voiceMatch.js), or null when it has none. Never another language. */
export function voiceFor(voices, code) {
  return pickVoice(voices, code);
}

// Server audio per sentence, kept for replay: same text + language plays again without asking the server. The cache
// holds the request itself, so a sentence that is still being made is never requested twice (prefetch + replay).
const audioCache = new Map();
const AUDIO_CACHE_MAX = 80;

function base64ToBlob(b64, type) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type });
}

/** { url, skipped, engine } for the server's reading of text in lang (cached object URL). A cancelled request is not
 * cached, and a request another caller still waits for is not cancelled by this caller's signal. */
export function serverAudio(text, lang, signal) {
  const key = `${lang}\u0000${text}`;
  const hit = audioCache.get(key);
  if (hit) {
    audioCache.delete(key);
    audioCache.set(key, hit);
    hit.users += 1;
    return withSignal(hit, signal);
  }
  const ctl = new AbortController();
  const entry = { users: 1, ctl, url: null };
  entry.promise = translatorApi.tts(text, lang, ctl.signal).then((r) => {
    if (!r?.audio_base64) throw new Error('The server returned no audio.');
    const type = r.format === 'wav' ? 'audio/wav' : 'audio/mpeg';
    entry.url = URL.createObjectURL(base64ToBlob(r.audio_base64, type));
    return { url: entry.url, skipped: r.skipped_characters || [], engine: r.engine };
  });
  entry.promise.catch(() => { if (audioCache.get(key) === entry) audioCache.delete(key); });
  audioCache.set(key, entry);
  while (audioCache.size > AUDIO_CACHE_MAX) {
    const [oldKey, old] = audioCache.entries().next().value;
    if (old.url) URL.revokeObjectURL(old.url);
    audioCache.delete(oldKey);
  }
  return withSignal(entry, signal);
}

function withSignal(entry, signal) {
  if (!signal) return entry.promise;
  return new Promise((resolve, reject) => {
    const onAbort = () => {
      entry.users -= 1;
      if (entry.users <= 0 && !entry.url) entry.ctl.abort();     // nobody else waits: stop the request
      reject(abortError());
    };
    if (signal.aborted) { onAbort(); return; }
    signal.addEventListener('abort', onAbort, { once: true });
    entry.promise.then((v) => { signal.removeEventListener('abort', onAbort); entry.users -= 1; resolve(v); },
                       (e) => { signal.removeEventListener('abort', onAbort); entry.users -= 1; reject(e); });
  });
}
