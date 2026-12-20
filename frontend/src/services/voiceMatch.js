// Matching browser speech-synthesis voices to a language, without guessing.
// A voice counts for a language only when its own BCP-47 tag says so: "te-IN", "te_IN", "te", "TE-in" and the
// three-letter forms some Android engines report ("tel", "tel-IND") all mean Telugu. A voice of another language is
// never returned, even when nothing matches (the caller then uses the server voice or says none is available).

const THREE_LETTER = { tel: 'te', hin: 'hi', eng: 'en' };
const REGION_3 = { ind: 'in', usa: 'us', gbr: 'gb' };

/** { lang, region } in lower case from a tag such as "te-IN", "te_IN", "tel-IND" or "en-US-x-sfg". */
export function parseLangTag(tag) {
  const parts = String(tag || '').trim().replace(/_/g, '-').toLowerCase().split('-').filter(Boolean);
  if (!parts.length) return { lang: '', region: '' };
  const lang = THREE_LETTER[parts[0]] || parts[0];
  let region = '';
  for (const p of parts.slice(1)) {
    if (/^[a-z]{2}$/.test(p) || /^\d{3}$/.test(p)) { region = p; break; }
    if (REGION_3[p]) { region = REGION_3[p]; break; }
    if (p === 'x') break;                       // private-use suffix (Android voice variants)
  }
  return { lang, region };
}

/** All voices whose tag is the given language (two-letter code), best first: Indian region, then natural/online. */
export function voicesForLanguage(voices, code, preferredRegion = 'in') {
  const want = String(code || '').toLowerCase();
  if (!want) return [];
  const score = (v) => {
    const { region } = parseLangTag(v.lang);
    return (region === preferredRegion ? 4 : 0) + (/natural|neural|online|google|enhanced|premium/i.test(v.name || '') ? 2 : 0);
  };
  return (voices || [])
    .filter(v => v && parseLangTag(v.lang).lang === want)
    .map((v, i) => ({ v, i, s: score(v) }))
    .sort((a, b) => b.s - a.s || a.i - b.i)
    .map(x => x.v);
}

/** The best device voice for a language, or null when the device has none. */
export function pickVoice(voices, code, preferredRegion = 'in') {
  return voicesForLanguage(voices, code, preferredRegion)[0] || null;
}

/** Splits text into sentence-sized pieces (some browsers stop long utterances part-way). */
export function splitForSpeech(text, max = 220) {
  const out = [];
  const sentences = String(text || '').match(/[^.!?।॥\n]+[.!?।॥]*|[.!?।॥]+/g) || [];
  for (const raw of sentences) {
    const s = raw.trim();
    if (!s) continue;
    if (s.length <= max) { out.push(s); continue; }
    let cur = '';
    for (const w of s.split(/\s+/)) {
      if (cur && cur.length + 1 + w.length > max) { out.push(cur); cur = w; } else { cur = cur ? `${cur} ${w}` : w; }
    }
    if (cur) out.push(cur);
  }
  return out;
}
