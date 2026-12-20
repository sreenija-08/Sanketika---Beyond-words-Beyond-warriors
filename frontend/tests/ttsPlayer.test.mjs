// Read-aloud player: every state, every failure, and that two things never play at once.
// Fakes stand in for the browser (speechSynthesis, <audio>) and the server's /tts; the player logic is the real code.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createTtsPlayer, segmentsForServer } from '../src/services/ttsPlayer.js';
import { pickVoice } from '../src/services/voiceMatch.js';

const tick = (ms = 0) => new Promise((r) => setTimeout(r, ms));
const NAMES = { en: 'English', te: 'Telugu', hi: 'Hindi' };

class FakeSynth {
  constructor(voices = [], { autoStart = true } = {}) { this.voices = voices; this.autoStart = autoStart; this.queue = []; this.spoken = []; }
  getVoices() { return typeof this.voices === 'function' ? this.voices() : this.voices; }
  speak(u) {
    this.queue.push(u); this.spoken.push(u);
    if (this.autoStart) setTimeout(() => { if (this.queue[0] === u) u.onstart?.(); }, 1);
  }
  cancel() { const q = this.queue; this.queue = []; q.forEach((u) => u.onerror?.({ error: 'interrupted' })); }
  finishCurrent() { const u = this.queue.shift(); u?.onend?.(); }
}

class FakeAudio {
  static all = [];
  constructor(url, { reject } = {}) { this.url = url; this.paused = true; this.currentTime = 0; this.playbackRate = 1; this.reject = reject; this.plays = 0; FakeAudio.all.push(this); }
  play() {
    this.plays += 1;
    if (this.reject) { const e = new Error('blocked'); e.name = this.reject; return Promise.reject(e); }
    this.paused = false; return Promise.resolve();
  }
  pause() { this.paused = true; }
  advance(sec) { this.currentTime += sec; }
  finish() { this.paused = true; this.onended?.(); }
}
const playing = () => FakeAudio.all.filter((a) => !a.paused);

/** Server voice whose answers the test releases one by one. */
function fakeServer() {
  const calls = [];
  const fetchAudio = (text, lang, signal) => new Promise((resolve, reject) => {
    const call = { text, lang, signal, resolve: () => resolve({ url: `blob:${lang}:${text}`, skipped: [] }), reject };
    signal?.addEventListener('abort', () => { const e = new Error('Cancelled.'); e.name = 'AbortError'; reject(e); });
    calls.push(call);
  });
  return { calls, fetchAudio };
}

function makePlayer({ voices = [], server = fakeServer(), serverLangs = ['te', 'hi'], synthOpts, audioOpts } = {}) {
  FakeAudio.all = [];
  const synth = new FakeSynth(voices, synthOpts);
  const player = createTtsPlayer({
    synth, pickVoice, fetchAudio: server.fetchAudio, serverLanguages: () => serverLangs, langName: (c) => NAMES[c] || c,
    makeUtterance: (text) => ({ text }), makeAudio: (url) => new FakeAudio(url, audioOpts),
    deviceStartTimeoutMs: 60, voiceWaitMs: 40,
  });
  const seen = [];
  player.subscribe((s) => seen.push(`${s.key}:${s.status}`));
  return { player, synth, server, seen };
}

const EN_VOICE = { name: 'Microsoft Zira - English (United States)', lang: 'en-US', localService: true };
const TE_VOICE = { name: 'Microsoft Shruti Online (Natural) - Telugu (India)', lang: 'te-IN', localService: false };
const TELUGU = 'దయచేసి ఇక్కడ వేచి ఉండండి. డాక్టర్ గారు మిమ్మల్ని త్వరలో చూస్తారు. మీ పేరు ఇక్కడ రాయండి.';

test('segmentsForServer: one request per sentence, lone words joined to a neighbour', () => {
  assert.deepEqual(segmentsForServer(TELUGU).length, 3);
  assert.deepEqual(segmentsForServer('నమస్కారం. మీరు ఎలా ఉన్నారు ఈ రోజు?'), ['నమస్కారం. మీరు ఎలా ఉన్నారు ఈ రోజు?']);
  assert.deepEqual(segmentsForServer(''), []);
  const long = Array.from({ length: 30 }, (_, i) => `वाक्य संख्या ${i} यहाँ है।`).join(' ');
  const parts = segmentsForServer(long);
  assert.equal(parts.join(' ').replace(/\s+/g, ' '), long.replace(/\s+/g, ' '));   // long text: nothing cut off
  assert.ok(parts.every((p) => p.length <= 220));
});

test('Telugu with no device voice: server voice, sentence by sentence, next one prepared while this one plays', async () => {
  const { player, server, seen } = makePlayer({ voices: [EN_VOICE] });
  const done = player.play('k', TELUGU, 'te');
  await done;
  assert.equal(player.getState().status, 'loading');
  assert.equal(server.calls.length, 1, 'only the first sentence is requested before playback');
  assert.equal(server.calls[0].lang, 'te');
  server.calls[0].resolve(); await tick();
  assert.equal(player.getState().status, 'playing');
  assert.equal(playing().length, 1);
  assert.equal(server.calls.length, 2, 'second sentence prefetched while the first plays');
  server.calls[1].resolve(); await tick();
  FakeAudio.all[0].finish(); await tick();
  assert.equal(player.getState().status, 'playing');
  assert.equal(playing().length, 1);
  assert.equal(server.calls.length, 3);
  server.calls[2].resolve(); await tick();
  FakeAudio.all[1].finish(); await tick();
  FakeAudio.all[2].finish(); await tick();
  assert.equal(player.getState().status, 'ended');
  assert.ok(seen.includes('k:loading') && seen.includes('k:playing') && seen.at(-1) === 'k:ended');
  assert.ok(!server.calls.some((c) => c.lang !== 'te'), 'never another language');
});

test('English with a device voice: device speech, one sentence at a time, then ended', async () => {
  const { player, synth, server } = makePlayer({ voices: [EN_VOICE] });
  await player.play('e', 'Where is the doctor? I need water.', 'en');
  await tick(5);
  assert.equal(player.getState().status, 'playing');
  assert.equal(player.getState().source, 'device');
  assert.equal(synth.spoken[0].voice, EN_VOICE);
  synth.finishCurrent(); await tick(5);
  assert.equal(synth.spoken.length, 2);
  synth.finishCurrent(); await tick(5);
  assert.equal(player.getState().status, 'ended');
  assert.equal(server.calls.length, 0);
});

test('a missing voice is reported, never replaced by another language\'s voice', async () => {
  const { player, synth } = makePlayer({ voices: [EN_VOICE], serverLangs: [] });
  await player.play('t', TELUGU, 'te');
  const s = player.getState();
  assert.equal(s.status, 'error');
  assert.match(s.error, /No Telugu voice/);
  assert.equal(synth.spoken.length, 0, 'the English voice was not used for Telugu');
});

test('device Telugu voice is used when the device has one; a late voice list is waited for', async () => {
  let ready = false;
  setTimeout(() => { ready = true; }, 15);
  const { player, synth, server } = makePlayer({ voices: () => (ready ? [EN_VOICE, TE_VOICE] : []) });
  await player.play('t', TELUGU, 'te');
  await tick(5);
  assert.equal(synth.spoken[0]?.voice, TE_VOICE);
  assert.equal(server.calls.length, 0);
});

test('a device voice that never starts falls back to the server voice for the same language', async () => {
  const { player, server } = makePlayer({ voices: [TE_VOICE], synthOpts: { autoStart: false } });
  await player.play('t', TELUGU, 'te');
  await tick(90);
  assert.equal(server.calls.length, 1);
  assert.equal(server.calls[0].lang, 'te');
  server.calls[0].resolve(); await tick();
  assert.equal(player.getState().status, 'playing');
  assert.equal(player.getState().source, 'server');
});

test('pause keeps the position, resume continues the same audio; speed applies at once', async () => {
  const { player, server } = makePlayer();
  await player.play('h', 'मुझे पानी चाहिए। डॉक्टर कहाँ हैं?', 'hi');
  server.calls[0].resolve(); await tick();
  const a = FakeAudio.all[0];
  a.advance(1.2);
  player.pause();
  assert.equal(player.getState().status, 'paused');
  assert.equal(a.paused, true);
  player.setRate(1.25);
  assert.equal(a.playbackRate, 1.25);
  player.resume(); await tick();
  assert.equal(player.getState().status, 'playing');
  assert.equal(FakeAudio.all.length, 1, 'same audio element: not restarted');
  assert.equal(a.currentTime, 1.2);
  assert.equal(a.paused, false);
  player.setRate(0.6);                                       // not offered: ignored
  assert.equal(player.getRate(), 1.25);
});

test('device voice pause cancels the sentence and resume reads that sentence again', async () => {
  const { player, synth } = makePlayer({ voices: [EN_VOICE] });
  await player.play('e', 'First sentence here. Second sentence here.', 'en');
  await tick(5);
  synth.finishCurrent(); await tick(5);                       // now on sentence 2
  player.pause();
  assert.equal(player.getState().status, 'paused');
  assert.equal(synth.queue.length, 0);
  player.resume(); await tick(5);
  assert.equal(synth.spoken.at(-1).text, 'Second sentence here.');
  assert.equal(player.getState().status, 'playing');
});

test('stop, then Listen again starts from the beginning', async () => {
  const { player, server } = makePlayer();
  await player.play('h', 'मुझे पानी चाहिए। डॉक्टर कहाँ हैं?', 'hi');
  server.calls[0].resolve(); await tick();
  player.stop();
  assert.equal(player.getState().status, 'stopped');
  assert.equal(playing().length, 0);
  assert.equal(server.calls[1].signal.aborted, true, 'the prefetch is cancelled');
  await player.play('h', 'मुझे पानी चाहिए। डॉक्टर कहाँ हैं?', 'hi');
  assert.equal(server.calls.at(-1).text, segmentsForServer('मुझे पानी चाहिए। डॉक्टर कहाँ हैं?')[0]);
});

test('rapid clicks / a new translation while loading: only the newest plays, the old request is cancelled', async () => {
  const { player, server } = makePlayer();
  await player.play('old', 'पहला वाक्य यहाँ है।', 'hi');      // its request is now on its way
  assert.equal(server.calls.length, 1);
  player.play('new', 'दूसरा वाक्य यहाँ है।', 'hi');               // clicked before the first answer came back
  await tick(60);
  assert.equal(server.calls[0].signal.aborted, true);
  server.calls[0].resolve(); server.calls[1].resolve(); await tick();
  assert.equal(FakeAudio.all.length, 1);
  assert.match(FakeAudio.all[0].url, /दूसरा/);
  assert.equal(player.getState().key, 'new');
});

test('a new translation during playback stops the old audio: never two at once', async () => {
  const { player, server } = makePlayer();
  await player.play('a', 'పాత అనువాదం ఇక్కడ ఉంది.', 'te');
  server.calls[0].resolve(); await tick();
  assert.equal(playing().length, 1);
  await player.play('b', 'कोई नया अनुवाद यहाँ है।', 'hi');
  assert.equal(playing().length, 0);
  server.calls.at(-1).resolve(); await tick();
  assert.equal(playing().length, 1);
  assert.equal(player.getState().key, 'b');
  FakeAudio.all[0].onended?.();                               // a late event from the old audio changes nothing
  assert.equal(player.getState().key, 'b');
  assert.equal(player.getState().status, 'playing');
});

test('generation failure and network interruption: error with a message, then Retry works', async () => {
  const { player, server } = makePlayer();
  await player.play('t', TELUGU, 'te');
  server.calls[0].reject(new Error('The SANKETIKA server is not reachable.'));
  await tick();
  assert.equal(player.getState().status, 'error');
  assert.match(player.getState().error, /not reachable/);
  await player.play('t', TELUGU, 'te');
  server.calls.at(-1).resolve(); await tick();
  assert.equal(player.getState().status, 'playing');
});

test('a failure in the middle (second sentence) is an error, not silence', async () => {
  const { player, server } = makePlayer();
  await player.play('t', TELUGU, 'te');
  server.calls[0].resolve(); await tick();
  server.calls[1].reject(new Error('The server took too long to answer.'));
  FakeAudio.all[0].finish(); await tick();
  assert.equal(player.getState().status, 'error');
});

test('blocked autoplay and unplayable audio are errors the person can retry', async () => {
  let { player, server } = makePlayer({ audioOpts: { reject: 'NotAllowedError' } });
  await player.play('t', TELUGU, 'te');
  server.calls[0].resolve(); await tick();
  assert.equal(player.getState().status, 'error');
  assert.match(player.getState().error, /blocked automatic playback/);

  ({ player, server } = makePlayer());
  await player.play('t', TELUGU, 'te');
  server.calls[0].resolve(); await tick();
  FakeAudio.all[0].onerror();
  assert.equal(player.getState().status, 'error');
});

test('empty text is an error; reset clears everything', async () => {
  const { player, server } = makePlayer();
  await player.play('x', '   ', 'te');
  assert.equal(player.getState().status, 'error');
  assert.equal(server.calls.length, 0);
  player.reset();
  assert.equal(player.getState().status, 'idle');
  assert.equal(player.getState().key, null);
});
