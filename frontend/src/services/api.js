/**
 * Centralized API Client for Sanketika FastAPI Backend (Port 8000)
 * Uses Vite's same-origin /api proxy in development (zero CORS/IPv6 issues)
 * or explicit VITE_API_URL / 127.0.0.1:8000 in production builds.
 */

const API_BASE_URL =
  import.meta.env.VITE_API_URL || (import.meta.env.DEV ? '' : 'http://127.0.0.1:8000');

export const AUTH_TOKEN_KEY = 'sanketika_access_token';
export const AUTH_USER_KEY = 'sanketika_auth_user';

export function getStoredAuthToken() {
  return localStorage.getItem(AUTH_TOKEN_KEY) || sessionStorage.getItem(AUTH_TOKEN_KEY) || null;
}

export function getAuthHeaders(explicitToken = null) {
  const token = explicitToken || getStoredAuthToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

// Turns the backend's error body into a short, readable sentence. Validation errors (422) carry per-field reasons; show the first one instead of the generic title.
function describeApiError(data, status) {
  const details = data?.error?.details;
  if (Array.isArray(details) && details.length > 0) {
    const d = details[0];
    const field = Array.isArray(d.loc) ? String(d.loc[d.loc.length - 1]).replace(/_/g, ' ') : '';
    const msg = String(d.msg || '').replace(/^Value error, /, '').replace(/^value is not a valid email address: /i, 'Email: ');
    if (msg) return field && !/^email:/i.test(msg) && field !== 'body' ? `${field.charAt(0).toUpperCase() + field.slice(1)}: ${msg}` : msg;
  }
  return data?.error?.message || data?.detail || `HTTP ${status}`;
}

async function fetchJsonWithTimeout(url, options = {}, timeoutMs = 4500) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { ...options, signal: controller.signal });
    clearTimeout(timer);

    // Vite returns 502/504/500 with empty/non-JSON body when backend port 8000 is offline
    const contentType = res.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) {
      const text = await res.text().catch(() => '');
      return {
        ok: false,
        statusCode: res.status,
        unreachable: res.status >= 502 || res.status === 0,
        errorDetail: text || `HTTP ${res.status}`
      };
    }

    const data = await res.json();
    if (!res.ok) {
      return {
        ok: false,
        statusCode: res.status,
        unreachable: false,
        errorDetail: describeApiError(data, res.status),
        data
      };
    }
    return { ok: true, statusCode: res.status, unreachable: false, data };
  } catch (err) {
    clearTimeout(timer);
    return {
      ok: false,
      statusCode: 0,
      unreachable: true,
      errorDetail: err?.name === 'AbortError' ? 'Request timed out' : (err?.message || 'Network error')
    };
  }
}

// options.anonymous: send without the login token so the backend does not log the result as a practice attempt (used for the built-in sample presets, which are test gestures).
export async function predictSign(payload, options = {}) {
  const body = Array.isArray(payload) ? { landmarks: payload } : payload;
  const result = await fetchJsonWithTimeout(`${API_BASE_URL}/api/predict-sign`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(options.anonymous ? {} : getAuthHeaders()) },
    body: JSON.stringify(body)
  });

  if (!result.ok) {
    return {
      message: result.unreachable
        ? 'Backend sequence service unreachable. Verify FastAPI is running on port 8000.'
        : (result.errorDetail || 'Low confidence. Please retry.'),
      status: result.unreachable ? 'unreachable' : 'error',
      unreachable: result.unreachable
    };
  }
  return result.data;
}

// ISL alphabet (A-Z) / digit (1-10) recogniser: the server extracts landmarks from the frame itself, using the same pipeline and image aspect ratio as training.
export async function predictAlphabetFrame(imageBase64) {
  const result = await fetchJsonWithTimeout(`${API_BASE_URL}/api/predict-alphabet-frame`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
    body: JSON.stringify({ image_base64: imageBase64 })
  }, 8000);
  if (!result.ok) {
    return {
      message: result.unreachable
        ? 'Backend service unreachable. Verify FastAPI is running on port 8000.'
        : (result.errorDetail || 'Unable to recognize letter.'),
      status: result.unreachable ? 'unreachable' : 'error',
      unreachable: result.unreachable
    };
  }
  return result.data;
}

export async function predictFrame(imageBase64) {
  const result = await fetchJsonWithTimeout(`${API_BASE_URL}/api/predict-frame`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
    body: JSON.stringify({ image_base64: imageBase64 })
  }, 6000);

  if (!result.ok) {
    return {
      message: result.unreachable
        ? 'Backend service unreachable. Verify FastAPI is running on port 8000.'
        : (result.errorDetail || 'Unable to recognize sign.'),
      status: result.unreachable ? 'unreachable' : 'error',
      unreachable: result.unreachable
    };
  }
  return result.data;
}

// Streaming engine for a demo, without any UI change: in the browser console run
//   localStorage.setItem('sanketika_stream_engine', 'model')    -> trained colour/season model only
//   localStorage.setItem('sanketika_stream_engine', 'builtin')  -> original built-in signs (Hello, Namaste, Help, ...)
//   localStorage.removeItem('sanketika_stream_engine')          -> server default
function getStreamEngine() {
  try {
    const v = typeof localStorage !== 'undefined' ? localStorage.getItem('sanketika_stream_engine') : null;
    return v === 'model' || v === 'builtin' ? v : null;
  } catch {
    return null;
  }
}

// Live Letter/Digit mode: browser landmarks -> ISLAN alphabet/digit model (never returns colour/season or built-in words). `aspect` = video width/height.
export async function predictAlphabetLandmarks(payload) {
  const result = await fetchJsonWithTimeout(`${API_BASE_URL}/api/predict-alphabet`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },   // sent without the login token on purpose: per-frame calls must not be saved as practice attempts
    body: JSON.stringify(payload)
  }, 4500);
  if (!result.ok) {
    return {
      status: result.unreachable ? 'unreachable' : 'error',
      unreachable: result.unreachable,
      message: result.unreachable
        ? 'Backend service unreachable. Check FastAPI server on port 8000.'
        : `Letter/digit service error (${result.errorDetail}).`
    };
  }
  return { ...result.data, unreachable: false };
}

export async function predictSequence(payload) {
  const engine = payload?.engine || getStreamEngine();
  const result = await fetchJsonWithTimeout(`${API_BASE_URL}/api/predict-sequence`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
    body: JSON.stringify(engine ? { ...payload, engine } : payload)
  }, 4500);

  if (!result.ok) {
    return {
      status: result.unreachable ? 'unreachable' : 'error',
      unreachable: result.unreachable,
      message: result.unreachable
        ? 'Backend sequence service unreachable. Check FastAPI server on port 8000.'
        : `Sequence service error (${result.errorDetail}).`,
      left_hand_detected: false,
      right_hand_detected: false
    };
  }
  return { ...result.data, unreachable: false };
}

export async function clearSequenceSession(sessionId = 'live_hub_default') {
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/sign-recognition/session/${encodeURIComponent(sessionId)}/clear`,
    { method: 'POST' }
  );
  if (!result.ok) {
    return { cleared: false, unreachable: result.unreachable };
  }
  return result.data;
}

export async function finalizeSequenceSession(sessionId = 'live_hub_default') {
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/sign-recognition/session/${encodeURIComponent(sessionId)}/finalize`,
    { method: 'POST' }
  );
  if (!result.ok) {
    return { finalized: false, unreachable: result.unreachable, sentence: '' };
  }
  return result.data;
}

export async function getSignEngineStatus() {
  const result = await fetchJsonWithTimeout(`${API_BASE_URL}/api/sign-recognition/status`, {}, 3500);
  if (!result.ok) {
    return { unreachable: true, error: result.errorDetail };
  }
  return { ...result.data, unreachable: false };
}

// File extension for a recorded Blob, so the backend's Whisper/FFmpeg pipeline
// gets a name that matches the real container (Chrome/Edge/Firefox: webm or ogg; Safari: mp4).
function audioExtensionFor(mimeType = '') {
  const type = mimeType.toLowerCase();
  if (type.includes('webm')) return 'webm';
  if (type.includes('ogg')) return 'ogg';
  if (type.includes('mp4') || type.includes('m4a') || type.includes('aac')) return 'm4a';
  if (type.includes('mpeg') || type.includes('mp3')) return 'mp3';
  if (type.includes('wav')) return 'wav';
  return 'webm';
}

/**
 * Sends one complete recording to the Whisper speech-to-text endpoint.
 * Resolves with the backend response ({ transcript, confidence, language, engine_mode, is_mock, ... }).
 * Throws an Error with a user-readable message on network failure or a non-2xx response;
 * it never invents a transcript.
 */
export async function speechToText(audioBlob, language = 'en') {
  const formData = new FormData();
  formData.append('audio_file', audioBlob, `mic_recording.${audioExtensionFor(audioBlob?.type)}`);
  if (language) formData.append('language', language);

  let res;
  try {
    res = await fetch(`${API_BASE_URL}/api/speech-to-text`, {
      method: 'POST',
      headers: { ...getAuthHeaders() },
      body: formData
    });
  } catch (err) {
    console.error('speechToText network error:', err);
    throw new Error('Could not reach the speech service. Check your connection and that the backend is running, then try again.');
  }

  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    const detail = data?.error?.message || data?.detail;
    if (typeof detail === 'string' && detail) console.error('speechToText server error:', detail);
    // Decoder errors carry raw FFmpeg output (versions, temp paths); show a short message instead.
    const firstLine = typeof detail === 'string' ? detail.split(/\r?\n/)[0].trim() : '';
    const technical = /ffmpeg|failed to load audio|invalid data|traceback/i.test(detail || '');
    let message;
    if (technical) {
      message = 'Transcription failed: the recorded audio could not be decoded. Please record again.';
    } else if (firstLine) {
      message = `Transcription failed: ${firstLine.length > 200 ? `${firstLine.slice(0, 200)}...` : firstLine}`;
    } else {
      message = `Transcription failed (server responded ${res.status}).`;
    }
    throw new Error(message);
  }
  if (!data || typeof data.transcript !== 'string') {
    throw new Error('The speech service returned an unexpected response.');
  }
  return data;
}

/**
 * Existing server text-to-speech (pyttsx3 voices on the server). Resolves with
 * { audio_base64, format, duration_seconds }; throws a user-readable Error on failure.
 */
export async function synthesizeSpeech(text, language = 'en-IN') {
  let res;
  try {
    res = await fetch(`${API_BASE_URL}/api/speech/synthesize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ text, language })
    });
  } catch (err) {
    console.error('synthesizeSpeech network error:', err);
    throw new Error('Could not reach the speech service. Check your connection and that the backend is running, then try again.');
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok || !data?.audio_base64) {
    const detail = data?.error?.message;
    const firstLine = typeof detail === 'string' ? detail.split(/\r?\n/)[0].trim().slice(0, 200) : '';
    throw new Error(firstLine ? `Speech synthesis failed: ${firstLine}` : `Speech synthesis failed (server responded ${res.status}).`);
  }
  return data;
}

// history: earlier turns of the current chat, oldest first, as [{ role: 'user' | 'assistant', content }] (for follow-up questions).
export async function askAiAssistant(query, history = [], topicHint = null) {
  try {
    const res = await fetch(`${API_BASE_URL}/api/ai-assistant/ask-ai`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ query, history, topic_hint: topicHint })
    });
    const data = await res.json().catch(() => null);
    if (!res.ok || !data || typeof data.answer !== 'string') {
      return {
        answer: `Mitra could not answer right now (server error ${res.status}). Please try again.`,
        grounded: false,
        retrieved_sources: [],
        error: true
      };
    }
    return data;
  } catch (err) {
    console.error('askAiAssistant error:', err);
    return {
      answer: 'Service temporarily unavailable. Please verify backend connection.',
      grounded: false,
      retrieved_sources: [],
      error: true
    };
  }
}

export async function generateQuiz(topic = 'healthcare', numQuestions = 3) {
  try {
    const res = await fetch(`${API_BASE_URL}/api/ai-assistant/generate-quiz`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ topic, num_questions: numQuestions })
    });
    return await res.json();
  } catch (err) {
    console.error('generateQuiz error:', err);
    return null;
  }
}

export async function submitQuizResult(quizScore, totalQuestions) {
  // Saves one quiz attempt for the signed-in user (POST /api/v1/quizzes/results). Returns the saved row, or null when
  // the user is not signed in or the backend is unreachable (the quiz itself keeps working either way).
  const headers = getAuthHeaders();
  if (!headers.Authorization) return null;
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/quizzes/results`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify({ quiz_score: quizScore, total_questions: totalQuestions })
    });
    return res.ok ? await res.json() : null;
  } catch (err) {
    console.error('submitQuizResult error:', err);
    return null;
  }
}

// Practice attempts are recorded server-side by /predict-sign and /predict-frame whenever the request carries the login token.
export async function getMyPracticeAttempts(limit = 50) {
  const headers = getAuthHeaders();
  if (!headers.Authorization) return [];
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/practice/attempts/me?limit=${limit}`, { headers });
    return res.ok ? await res.json() : [];
  } catch (err) {
    console.error('getMyPracticeAttempts error:', err);
    return [];
  }
}

export async function getMyQuizResults(limit = 5) {
  const headers = getAuthHeaders();
  if (!headers.Authorization) return [];
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/quizzes/results/me?limit=${limit}`, { headers });
    return res.ok ? await res.json() : [];
  } catch (err) {
    console.error('getMyQuizResults error:', err);
    return [];
  }
}

// Read-only learning summary from stored data (quizzes, practised signs, lesson progress). Null when signed out or on any error.
export async function getMyProgressSummary() {
  const headers = getAuthHeaders();
  if (!headers.Authorization) return null;
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/progress/summary`, { headers });
    return res.ok ? await res.json() : null;
  } catch (err) {
    console.error('getMyProgressSummary error:', err);
    return null;
  }
}

export async function getAiHistory(limit = 10) {
  try {
    const res = await fetch(`${API_BASE_URL}/api/ai-assistant/history?limit=${limit}`, {
      headers: { ...getAuthHeaders() }
    });
    return await res.json();
  } catch (err) {
    console.error('getAiHistory error:', err);
    return { total: 0, history: [] };
  }
}

export async function getVerifiedVideos(category = null) {
  try {
    const url = category
      ? `${API_BASE_URL}/api/videos/catalog?category=${category}`
      : `${API_BASE_URL}/api/videos/catalog`;
    const res = await fetch(url);
    return await res.json();
  } catch (err) {
    console.error('getVerifiedVideos error:', err);
    return [];
  }
}

export async function registerUser({ name, email, password, password_confirmation }) {
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/auth/register`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password, password_confirmation })
    },
    10000
  );
  if (!result.ok) {
    return {
      ok: false,
      statusCode: result.statusCode,
      unreachable: result.unreachable,
      message: result.errorDetail === 'Request timed out'
        ? 'The server did not answer in time, so we cannot tell whether your account was created. Try logging in first; if that fails, register again.'
        : result.unreachable
        ? 'Unable to reach Sanketika authentication server. Check backend connection.'
        : (result.errorDetail || 'Registration failed. Please check your details.')
    };
  }
  return { ok: true, user: result.data };
}

export async function loginUser({ email, password }) {
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/auth/login`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password })
    },
    10000
  );
  if (!result.ok) {
    return {
      ok: false,
      statusCode: result.statusCode,
      unreachable: result.unreachable,
      message: result.unreachable
        ? 'Unable to reach Sanketika authentication server. Check backend connection.'
        : (result.errorDetail || 'Invalid email or password.')
    };
  }
  return { ok: true, tokenData: result.data };
}

export async function getCurrentUserProfile(token = null) {
  const authHeaders = getAuthHeaders(token);
  if (!authHeaders.Authorization) {
    return { ok: false, statusCode: 401, message: 'Not authenticated' };
  }
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/auth/me`,
    {
      method: 'GET',
      headers: { ...authHeaders }
    },
    8000
  );
  if (!result.ok) {
    return {
      ok: false,
      statusCode: result.statusCode,
      unreachable: result.unreachable,
      message: result.errorDetail || 'Session expired.'
    };
  }
  return { ok: true, user: result.data };
}

export async function requestForgotPassword({ email }) {
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/auth/forgot-password`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email })
    },
    15000
  );
  if (!result.ok) {
    return {
      ok: false,
      statusCode: result.statusCode,
      unreachable: result.unreachable,
      message: result.unreachable
        ? 'Unable to reach Sanketika authentication server. Check backend connection.'
        : (result.errorDetail || 'Unable to process password reset request.')
    };
  }
  return { ok: true, message: result.data?.message };
}

export async function verifyResetToken(token) {
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/auth/verify-reset-token?token=${encodeURIComponent(token || '')}`,
    { method: 'GET' },
    8000
  );
  if (!result.ok) {
    return {
      ok: false,
      valid: false,
      message: result.unreachable
        ? 'Unable to reach Sanketika server to verify reset link.'
        : (result.errorDetail || 'Invalid or expired password reset link.')
    };
  }
  return {
    ok: true,
    valid: Boolean(result.data?.valid),
    message: result.data?.message || ''
  };
}

export async function submitResetPassword({ token, new_password, new_password_confirmation }) {
  const result = await fetchJsonWithTimeout(
    `${API_BASE_URL}/api/auth/reset-password`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token, new_password, new_password_confirmation })
    },
    10000
  );
  if (!result.ok) {
    return {
      ok: false,
      statusCode: result.statusCode,
      unreachable: result.unreachable,
      message: result.unreachable
        ? 'Unable to reach Sanketika authentication server.'
        : (result.errorDetail || 'Could not reset password. Your reset link may have expired.')
    };
  }
  return { ok: true, message: result.data?.message };
}

// ---------------- Teach mode (personal word model) ----------------
async function teachResult(result) {
  if (!result.ok) {
    return { error: result.unreachable ? 'Backend unreachable.' : `Teach service error (${result.errorDetail}).` };
  }
  return result.data;
}
export const getTeachStatus = async () =>
  teachResult(await fetchJsonWithTimeout(`${API_BASE_URL}/api/sign-recognition/teach`, { method: 'GET' }, 8000));
export const startTeachTraining = async () =>
  teachResult(await fetchJsonWithTimeout(`${API_BASE_URL}/api/sign-recognition/teach/train`, { method: 'POST' }, 8000));
export const resetTeachModel = async () =>
  teachResult(await fetchJsonWithTimeout(`${API_BASE_URL}/api/sign-recognition/teach/reset-model`, { method: 'POST' }, 8000));
export const deleteTeachWord = async (word) =>
  teachResult(await fetchJsonWithTimeout(`${API_BASE_URL}/api/sign-recognition/teach/samples/${encodeURIComponent(word)}`, { method: 'DELETE' }, 8000));

// Sentences mode: the fixed sentences the sentence model can recognise
export const getSentenceList = async () =>
  teachResult(await fetchJsonWithTimeout(`${API_BASE_URL}/api/sign-recognition/sentences`, { method: 'GET' }, 8000));

// Shared with services/academyApi.js.
export { API_BASE_URL, fetchJsonWithTimeout };
