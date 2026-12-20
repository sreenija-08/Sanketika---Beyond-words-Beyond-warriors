// The one read-aloud player of the translator page, bound to the browser (speechSynthesis, <audio>, the server's /tts).
import { useSyncExternalStore } from 'react';
import { createTtsPlayer } from './ttsPlayer';
import { pickVoice } from './voiceMatch';
import { serverAudio, langName } from './translatorApi';

let serverLangs = [];
let player = null;

export function setServerLanguages(list) {
  serverLangs = Array.isArray(list) ? list : [];
}

export function getPlayer() {
  if (!player) {
    const synth = typeof window !== 'undefined' && 'speechSynthesis' in window ? window.speechSynthesis : null;
    player = createTtsPlayer({
      synth,
      makeUtterance: (text) => new window.SpeechSynthesisUtterance(text),
      pickVoice,
      fetchAudio: (text, lang, signal) => serverAudio(text, lang, signal),
      makeAudio: (url) => new Audio(url),
      serverLanguages: () => serverLangs,
      langName,
    });
  }
  return player;
}

/** Current player state ({ key, status, error, notice, rate, ... }); re-renders on every change. */
export function usePlayerState() {
  const p = getPlayer();
  return useSyncExternalStore(p.subscribe, p.getState, p.getState);
}
