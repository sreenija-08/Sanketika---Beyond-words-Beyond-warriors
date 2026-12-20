// The badge and the note under the microphone must name the engine the server really uses for each language, and say
// plainly when a recording is sent to Google.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { speechRouting, speechBadge } from '../src/services/speechRouting.js';

const SR = { available: true, engine: 'Whisper (small)', engines: { en: 'Whisper', te: 'Gemini', hi: 'Gemini' }, sent_to_google: ['te', 'hi'], gemini_ready: true };

test('badge: English on Whisper, Telugu and Hindi on Google Gemini', () => {
  assert.equal(speechBadge(SR), 'English: Whisper (small) · Telugu, Hindi: Google Gemini');
  assert.equal(speechBadge({ ...SR, engines: { en: 'Whisper', te: 'Gemini', hi: 'Whisper' }, sent_to_google: ['te'] }),
    'English, Hindi: Whisper (small) · Telugu: Google Gemini');
  assert.equal(speechBadge({ ...SR, available: false }), 'unavailable');
  assert.equal(speechBadge(null), 'unavailable');
});

test('note for each chosen language says where the recording goes', () => {
  assert.deepEqual(speechRouting(SR, 'hi'), { text: 'Hindi recordings are sent to Google Gemini to be written down.', google: true, missing: null });
  assert.equal(speechRouting(SR, 'te').text, 'Telugu recordings are sent to Google Gemini to be written down.');
  const en = speechRouting(SR, 'en');
  assert.equal(en.google, false);
  assert.equal(en.text, 'English recordings are recognised on this server (Whisper (small)); they are not sent to Google.');
});

test('note for detected language explains both paths', () => {
  const r = speechRouting(SR, 'auto');
  assert.equal(r.google, true);
  assert.match(r.text, /detected on this server/);
  assert.match(r.text, /Telugu and Hindi recordings are then sent to Google Gemini/);
  assert.match(r.text, /English recordings stay on this server/);
});

test('without a Gemini key the note says Hindi/Telugu speech cannot work, instead of failing later', () => {
  const off = { ...SR, gemini_ready: false };
  assert.match(speechRouting(off, 'hi').missing, /Hindi speech needs Gemini, which is not configured/);
  assert.match(speechRouting(off, 'auto').missing, /Telugu and Hindi speech needs Gemini/);
  assert.equal(speechRouting(off, 'en').missing, null);
  assert.equal(speechRouting(undefined, 'hi'), null);
});
