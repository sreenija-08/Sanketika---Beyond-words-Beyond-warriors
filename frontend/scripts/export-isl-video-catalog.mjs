// Writes backend/app/data/isl_video_catalog.json from src/data/scenarioPhrases.js,
// so the backend /api/videos catalog lists exactly the ISL clips the app ships.
// Run after changing ISL_VIDEOS or the phrases:  npm run export:isl-catalog
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import {
  ISL_VIDEOS, ISL_VIDEO_SOURCES, PHRASES, SITUATIONS, VIDEO_CHANGES_NOTE, videoFileUrl, videoPosterUrl
} from '../src/data/scenarioPhrases.js';

const videos = Object.entries(ISL_VIDEOS).map(([id, v]) => ({
  id,
  signed_sentence: v.signedSentence,
  gloss: v.gloss || null,
  source: v.source,
  recordings: v.recordings.map((rid) => ({ id: rid, video_url: videoFileUrl(rid), poster_url: videoPosterUrl(rid) })),
  phrases: PHRASES.filter((p) => p.video === id).map((p) => ({
    id: p.id, en: p.en, te: p.te, hi: p.hi, situation: p.situation, places: p.places
  }))
}));

const catalog = {
  generated_from: 'frontend/src/data/scenarioPhrases.js',
  changes_note: VIDEO_CHANGES_NOTE,
  translations_note: 'Telugu and Hindi were written for the phrase library and await native-speaker review.',
  situations: SITUATIONS,
  sources: ISL_VIDEO_SOURCES,
  videos
};

const out = fileURLToPath(new URL('../../backend/app/data/isl_video_catalog.json', import.meta.url));
writeFileSync(out, JSON.stringify(catalog, null, 2) + '\n', 'utf8');
console.log(`wrote ${videos.length} videos (${videos.reduce((n, v) => n + v.recordings.length, 0)} recordings) to ${out}`);
