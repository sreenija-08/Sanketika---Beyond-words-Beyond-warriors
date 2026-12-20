// Which engine writes down speech in each language, and whether the recording leaves the server. Built only from the
// server's /capabilities answer, so the page never names an engine the server does not use.
// Pure functions (no browser or Vite APIs) so they are tested in Node: tests/speechRouting.test.mjs.

const LANGS = [['en', 'English'], ['te', 'Telugu'], ['hi', 'Hindi']];
const nameOf = (code) => (LANGS.find(([c]) => c === code) || [code, code])[1];
const names = (codes) => codes.map(nameOf).join(' and ');

/** { text, google, missing } for the note under the microphone. lang may be 'auto'. null until capabilities load. */
export function speechRouting(sr, lang) {
  if (!sr) return null;
  const google = sr.sent_to_google || [];
  const local = LANGS.map(([c]) => c).filter((c) => !google.includes(c));
  if (lang === 'auto') {
    if (!google.length) return { text: `Recordings are recognised on this server (${sr.engine}); they are not sent to Google.`, google: false, missing: null };
    return {
      text: `The language is detected on this server. ${names(google)} recordings are then sent to Google Gemini to be written down${local.length ? `; ${names(local)} recordings stay on this server (${sr.engine})` : ''}.`,
      google: true,
      missing: sr.gemini_ready === false ? `${names(google)} speech needs Gemini, which is not configured on the server.` : null,
    };
  }
  if (google.includes(lang)) {
    return {
      text: `${nameOf(lang)} recordings are sent to Google Gemini to be written down.`,
      google: true,
      missing: sr.gemini_ready === false ? `${nameOf(lang)} speech needs Gemini, which is not configured on the server. Type the message instead.` : null,
    };
  }
  return { text: `${nameOf(lang)} recordings are recognised on this server (${sr.engine}); they are not sent to Google.`, google: false, missing: null };
}

/** Header badge, e.g. "English: Whisper (small) · Telugu, Hindi: Google Gemini". */
export function speechBadge(sr) {
  if (!sr?.available) return 'unavailable';
  const by = {};
  LANGS.forEach(([code, label]) => {
    const engine = sr.engines?.[code] === 'Gemini' ? 'Google Gemini' : sr.engine;
    (by[engine] = by[engine] || []).push(label);
  });
  return Object.entries(by).map(([engine, langs]) => `${langs.join(', ')}: ${engine}`).join(' · ');
}
