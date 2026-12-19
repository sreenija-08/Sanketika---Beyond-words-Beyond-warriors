// ISL Academy API client (/api/v1/academy). Every call except the catalog and practice sets needs the login token.
import { getAuthHeaders, API_BASE_URL, fetchJsonWithTimeout } from './api';

const BASE = `${API_BASE_URL}/api/v1/academy`;

async function call(path, { method = 'GET', body, auth = true, timeout = 15000 } = {}) {
  const headers = auth ? { ...getAuthHeaders() } : {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetchJsonWithTimeout(`${BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined
  }, timeout);
  if (!res.ok) {
    const err = new Error(res.unreachable
      ? 'The SANKETIKA server is not reachable. Check that the backend is running, then try again.'
      : res.statusCode === 401 ? 'Your session has expired. Please sign in again.'
      : res.statusCode >= 500 ? `The SANKETIKA server could not complete this (HTTP ${res.statusCode}); it may be restarting or offline. Nothing was changed. Please try again in a moment.`
      : res.errorDetail);
    err.status = res.statusCode;
    throw err;
  }
  return res.data;
}

export const academyApi = {
  catalog: () => call('/catalog', { auth: false }),
  lessonProgress: () => call('/lessons/progress'),
  setLessonStatus: (slug, status) => call(`/lessons/${encodeURIComponent(slug)}/progress`, { method: 'PUT', body: { status } }),
  unmarkLesson: (slug) => call(`/lessons/${encodeURIComponent(slug)}/progress/completed`, { method: 'DELETE' }),
  startQuiz: (key) => call(`/quizzes/${encodeURIComponent(key)}/start`, { method: 'POST' }),
  submitQuiz: (key, body) => call(`/quizzes/${encodeURIComponent(key)}/submit`, { method: 'POST', body, timeout: 20000 }),
  attempts: (key) => call(`/quiz-attempts${key ? `?quiz_key=${encodeURIComponent(key)}` : ''}`),
  attempt: (id) => call(`/quiz-attempts/${encodeURIComponent(id)}`),
  practice: (module) => call(`/practice/${encodeURIComponent(module)}`, { auth: false }),
  dashboard: () => call('/dashboard')
};

// crypto.randomUUID needs a secure context (https or localhost); fall back for plain-http LAN use.
export function newAttemptId() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return crypto.randomUUID();
  const b = new Uint8Array(16);
  (typeof crypto !== 'undefined' ? crypto : window.crypto).getRandomValues(b);
  b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map(x => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}
