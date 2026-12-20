// Run with: npm test   (Node's built-in test runner; no extra packages)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseLangTag, pickVoice, voicesForLanguage, splitForSpeech } from '../src/services/voiceMatch.js';

const v = (name, lang, extra = {}) => ({ name, lang, localService: true, ...extra });

// Voice lists as real browsers report them.
const WINDOWS_CHROME = [v('Microsoft David - English (United States)', 'en-US'), v('Microsoft Zira - English (United States)', 'en-US'),
  v('Google US English', 'en-US', { localService: false }), v('Google हिन्दी', 'hi-IN', { localService: false })];
const EDGE = [v('Microsoft Heera - English (India)', 'en-IN'), v('Microsoft Shruti Online (Natural) - Telugu (India)', 'te-IN', { localService: false }),
  v('Microsoft Mohan Online (Natural) - Telugu (India)', 'te-IN', { localService: false }), v('Microsoft Swara Online (Natural) - Hindi (India)', 'hi-IN', { localService: false })];
const ANDROID_OLD = [v('English United States', 'en_US'), v('Telugu India', 'te_IN'), v('Hindi India', 'hi_IN')];
const ANDROID_3 = [v('tel-ind-x-tef-local', 'tel-IND'), v('eng-usa-x-sfg', 'eng-USA')];

test('parses tag variants', () => {
  assert.deepEqual(parseLangTag('te-IN'), { lang: 'te', region: 'in' });
  assert.deepEqual(parseLangTag('te_IN'), { lang: 'te', region: 'in' });
  assert.deepEqual(parseLangTag('TE-in'), { lang: 'te', region: 'in' });
  assert.deepEqual(parseLangTag('te'), { lang: 'te', region: '' });
  assert.deepEqual(parseLangTag('tel-IND'), { lang: 'te', region: 'in' });
  assert.deepEqual(parseLangTag('en-US-x-sfg'), { lang: 'en', region: 'us' });
  assert.deepEqual(parseLangTag(''), { lang: '', region: '' });
  assert.deepEqual(parseLangTag(undefined), { lang: '', region: '' });
});

test('finds Telugu voices in every tag form', () => {
  assert.equal(pickVoice(EDGE, 'te').lang, 'te-IN');
  assert.equal(pickVoice(ANDROID_OLD, 'te').name, 'Telugu India');
  assert.equal(pickVoice(ANDROID_3, 'te').name, 'tel-ind-x-tef-local');
  assert.equal(pickVoice([v('Telugu', 'te')], 'te').name, 'Telugu');
});

test('never substitutes another language for a missing one', () => {
  assert.equal(pickVoice(WINDOWS_CHROME, 'te'), null);             // English + Hindi only -> no Telugu
  assert.equal(pickVoice([v('Microsoft Zira', 'en-US')], 'hi'), null);
  assert.equal(pickVoice([], 'te'), null);
  assert.equal(pickVoice(undefined, 'te'), null);
  // names mentioning a language do not count; only the voice's tag does
  assert.equal(pickVoice([v('Telugu (India) fallback', 'en-US')], 'te'), null);
  // "tet" / "hil" are other languages, not prefixes of te / hi
  assert.equal(pickVoice([v('Tetum', 'tet'), v('Hiligaynon', 'hil-PH')], 'te'), null);
  assert.equal(pickVoice([v('Hiligaynon', 'hil-PH')], 'hi'), null);
});

test('prefers Indian and natural voices', () => {
  assert.equal(pickVoice(WINDOWS_CHROME, 'hi').name, 'Google हिन्दी');
  assert.equal(pickVoice(EDGE, 'en').name, 'Microsoft Heera - English (India)');
  assert.equal(pickVoice(WINDOWS_CHROME, 'en').name, 'Google US English');   // no en-IN -> natural en-US
  assert.equal(voicesForLanguage(EDGE, 'te').length, 2);
});

test('splits text into speakable sentences', () => {
  assert.deepEqual(splitForSpeech('సుప్రభాతం. మీరు ఎలా ఉన్నారు?'), ['సుప్రభాతం.', 'మీరు ఎలా ఉన్నారు?']);
  assert.deepEqual(splitForSpeech('हाँ। सीधे जाइए।'), ['हाँ।', 'सीधे जाइए।']);
  assert.deepEqual(splitForSpeech(''), []);
  const long = Array(80).fill('word').join(' ');
  assert.ok(splitForSpeech(long, 50).every(s => s.length <= 50));
  assert.equal(splitForSpeech(long, 50).join(' '), long);
});
