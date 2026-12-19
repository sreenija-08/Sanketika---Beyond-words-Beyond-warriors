// Universal Translator (/api/v1/translator). All calls need the login token. No keys live in the frontend:
// the backend talks to Google Cloud Translation / Gemini.
import { API_BASE_URL, getAuthHeaders, fetchJsonWithTimeout, synthesizeSpeech } from './api';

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

async function call(path, { method = 'GET', body, timeout = 45000 } = {}) {
  const headers = { ...getAuthHeaders() };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetchJsonWithTimeout(`${BASE}${path}`, {
    method, headers, body: body !== undefined ? JSON.stringify(body) : undefined,
  }, timeout);
  if (!res.ok) throw toError(res);
  return res.data;
}

export const translatorApi = {
  capabilities: () => call('/capabilities'),
  translate: (payload) => call('/translate', { method: 'POST', body: payload }),
  history: (conversationId) => call(`/history${conversationId ? `?conversation_id=${encodeURIComponent(conversationId)}` : ''}`),
  deleteEntry: (id) => call(`/history/${id}`, { method: 'DELETE' }),
  clearHistory: () => call('/history', { method: 'DELETE' }),

  async speech(blob, fields) {
    const form = new FormData();
    const ext = (blob.type || '').includes('ogg') ? 'ogg' : (blob.type || '').includes('mp4') ? 'm4a' : 'webm';
    form.append('audio_file', blob, `recording.${ext}`);
    Object.entries(fields).forEach(([k, v]) => { if (v !== undefined && v !== null) form.append(k, String(v)); });
    let res;
    try {
      res = await fetch(`${BASE}/speech`, { method: 'POST', headers: { ...getAuthHeaders() }, body: form });
    } catch {
      throw toError({ unreachable: true, statusCode: 0 });
    }
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      throw toError({ statusCode: res.status, data, unreachable: res.status >= 502 && !data,
                      errorDetail: `HTTP ${res.status}` });
    }
    return data;
  },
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

/** Picks the device's voice for a language. Returns null when this browser has none (common for Telugu). */
export function voiceFor(voices, code) {
  const lang = TR_LANGUAGES.find(l => l.code === code)?.bcp47 || code;
  const prefix = lang.slice(0, 2).toLowerCase();
  const exact = voices.filter(v => (v.lang || '').toLowerCase().replace('_', '-') === lang.toLowerCase());
  const same = voices.filter(v => (v.lang || '').toLowerCase().startsWith(prefix));
  const pool = exact.length ? exact : same;
  return pool.find(v => /natural|online|google/i.test(v.name)) || pool[0] || null;
}

/** English only: the server's own (English) voice, used when the browser has no English voice. */
export async function serverSpeak(text) {
  const r = await synthesizeSpeech(text, 'en-IN');
  return new Audio(`data:audio/${r.format === 'wav' ? 'wav' : 'mpeg'};base64,${r.audio_base64}`);
}
