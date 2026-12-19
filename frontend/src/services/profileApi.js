// Profile of the signed-in user (/api/v1/profile) and password change (/api/auth/profile). All calls need the login token.
import { getAuthHeaders, API_BASE_URL, fetchJsonWithTimeout } from './api';

async function call(url, { method = 'GET', body, timeout = 15000 } = {}) {
  const headers = { ...getAuthHeaders() };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetchJsonWithTimeout(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined }, timeout);
  if (!res.ok) {
    const err = new Error(res.unreachable
      ? 'The SANKETIKA server is not reachable. Check that the backend is running, then try again.'
      : res.statusCode === 401 ? 'Your session has ended. Please sign in again.'
      : res.statusCode >= 500 ? `The server could not complete this (HTTP ${res.statusCode}). Nothing was changed; please try again.`
      : res.errorDetail);
    err.status = res.statusCode;
    throw err;
  }
  return res.data;
}

const BASE = `${API_BASE_URL}/api/v1/profile`;

export const profileApi = {
  get: () => call(BASE),
  update: (fields) => call(BASE, { method: 'PATCH', body: fields }),
  uploadAvatar: (dataUrl) => call(`${BASE}/avatar`, { method: 'PUT', body: { data_url: dataUrl }, timeout: 30000 }),
  removeAvatar: () => call(`${BASE}/avatar`, { method: 'DELETE' }),
  changePassword: ({ currentPassword, newPassword, confirmPassword }) => call(`${API_BASE_URL}/api/auth/profile`, {
    method: 'PUT',
    body: { current_password: currentPassword, new_password: newPassword, new_password_confirmation: confirmPassword }
  }),
  // The picture needs the login token, so it is fetched and shown through a temporary object URL.
  async avatarObjectUrl() {
    const res = await fetch(`${BASE}/avatar`, { headers: { ...getAuthHeaders() }, cache: 'no-store' });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return URL.createObjectURL(await res.blob());
  }
};

export const LANGUAGE_OPTIONS = [
  { code: 'en', label: 'English' },
  { code: 'te', label: 'Telugu (తెలుగు)' },
  { code: 'hi', label: 'Hindi (हिन्दी)' }
];

// Same rules as the server (app/schemas/profile.py), so most mistakes are shown before saving.
export function phoneError(value) {
  const v = (value || '').trim();
  if (!v) return null;
  if (!/^\+?[0-9 ()-]{7,25}$/.test(v)) return 'Use digits only, optionally starting with + (spaces, hyphens and brackets are allowed).';
  const digits = v.replace(/\D/g, '');
  if (digits.length < 7 || digits.length > 15) return 'A phone number has 7 to 15 digits.';
  if (!v.startsWith('+') && digits.length === 10 && !'6789'.includes(digits[0])) return 'A 10-digit Indian mobile number starts with 6, 7, 8 or 9 (or add the country code with +).';
  return null;
}

export function nameError(value) {
  const v = (value || '').split(/\s+/).filter(Boolean).join(' ');
  if (v.length < 2) return 'Full name must have at least 2 characters.';
  if (v.length > 150) return 'Full name can have at most 150 characters.';
  if (!/\p{L}/u.test(v)) return 'Full name must contain letters.';
  return null;
}

// Shrinks a chosen picture in the browser before upload (the server re-encodes it to 256x256 anyway).
export function pictureToDataUrl(file, maxSide = 640) {
  return new Promise((resolve, reject) => {
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) { reject(new Error('Choose a JPEG, PNG or WebP picture.')); return; }
    if (file.size > 10 * 1024 * 1024) { reject(new Error('Choose a picture smaller than 10 MB.')); return; }
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
      const c = document.createElement('canvas');
      c.width = Math.round(img.width * scale); c.height = Math.round(img.height * scale);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      resolve(c.toDataURL('image/jpeg', 0.88));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('That file could not be read as a picture.')); };
    img.src = url;
  });
}

// Email verification (/api/v1/email-verification). Errors keep the server's message, code and retry_after.
const VERIFY_BASE = `${API_BASE_URL}/api/v1/email-verification`;

async function verificationCall(path, { method = 'GET', body, auth = true } = {}) {
  const headers = auth ? { ...getAuthHeaders() } : {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const res = await fetchJsonWithTimeout(`${VERIFY_BASE}${path}`, {
    method, headers, body: body !== undefined ? JSON.stringify(body) : undefined,
  }, 30000);
  if (!res.ok) {
    const d = res.data || {};
    const err = new Error(res.unreachable
      ? 'The SANKETIKA server is not reachable. Check that the backend is running, then try again.'
      : res.statusCode === 401 ? 'Your session has ended. Please sign in again.'
      : (typeof d.detail === 'string' && d.detail) || res.errorDetail || 'Something went wrong. Please try again.');
    err.status = res.statusCode;
    err.code = d.code || null;
    err.retryAfter = Number(d.retry_after) || 0;
    throw err;
  }
  return res.data;
}

export const verificationApi = {
  status: () => verificationCall('/status'),
  send: () => verificationCall('/send', { method: 'POST' }),
  // Opening the emailed link needs no sign-in: the single-use token itself proves the mailbox.
  confirm: (token) => verificationCall('/confirm', { method: 'POST', body: { token }, auth: false }),
};
