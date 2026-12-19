import React, { useEffect, useMemo, useState } from 'react';
import {
  Volume2, PlayCircle, Square, Search, X, Video, AlertTriangle,
  LayoutGrid, MessageCircle, HeartPulse, Pill, ShoppingBag, UtensilsCrossed, Bus,
  TrainFront, Plane, GraduationCap, Siren, BedDouble, Landmark, Building2
} from 'lucide-react';
import { PHRASES, PLACES, SITUATIONS, ISL_VIDEOS, ISL_VIDEO_SOURCES } from '../data/scenarioPhrases';
import { speak as speakAloud, stopSpeaking } from '../services/speechPlayback';

const PLACE_ICONS = {
  LayoutGrid, MessageCircle, HeartPulse, Pill, ShoppingBag, UtensilsCrossed, Bus,
  TrainFront, Plane, GraduationCap, Siren, BedDouble, Landmark, Building2
};

// Phrases whose own situation belongs to the chosen place are listed first.
const PLACE_SITUATIONS = {
  everyday: ['everyday'], hospital: ['hospital'], pharmacy: ['pharmacy'], mall: ['shopping'],
  restaurant: ['restaurant'], bus: ['transport'], railway: ['transport', 'station'], airport: ['station', 'transport'],
  school: ['education'], police: ['emergency'], hotel: ['hotel'], bank: ['bank'], government: ['government']
};

const normalise = (text) => (text || '').toLowerCase().normalize('NFC');

const matchesSearch = (phrase, query) => {
  if (!query) return true;
  const haystack = normalise([
    phrase.en, phrase.te, phrase.hi, SITUATIONS[phrase.situation],
    ...phrase.places.map((id) => PLACES.find((pl) => pl.id === id)?.label || '')
  ].join(' '));
  return normalise(query).split(/\s+/).filter(Boolean).every((word) => haystack.includes(word));
};

const Scenarios = ({ onSelectVideo }) => {
  const [place, setPlace] = useState('all');
  const [query, setQuery] = useState('');
  const [videoOnly, setVideoOnly] = useState(false);
  const [speakingId, setSpeakingId] = useState(null);
  const [speakError, setSpeakError] = useState('');

  // Stop any speech when leaving the page.
  useEffect(() => () => stopSpeaking(), []);

  const visible = useMemo(
    () => {
      const list = PHRASES.filter((ph) =>
        (place === 'all' || ph.places.includes(place)) &&
        (!videoOnly || ph.video) &&
        matchesSearch(ph, query.trim())
      );
      const own = PLACE_SITUATIONS[place];
      if (!own) return list;
      const rank = (ph) => (own.includes(ph.situation) ? own.indexOf(ph.situation) : own.length);
      return list.map((ph, i) => [ph, i]).sort((a, b) => rank(a[0]) - rank(b[0]) || a[1] - b[1]).map(([ph]) => ph);
    },
    [place, query, videoOnly]
  );

  const placeCounts = useMemo(() => {
    const counts = { all: PHRASES.length };
    PLACES.forEach((pl) => {
      if (pl.id !== 'all') counts[pl.id] = PHRASES.filter((ph) => ph.places.includes(pl.id)).length;
    });
    return counts;
  }, []);

  const totalWithVideo = PHRASES.filter((ph) => ph.video).length;
  const visibleWithVideo = visible.filter((ph) => ph.video).length;
  const placeLabel = PLACES.find((pl) => pl.id === place)?.label || 'All places';

  // Speak Aloud uses the shared player (English voice, as set for the whole app).
  const handleSpeak = (phrase) => {
    if (speakingId === phrase.id) {
      stopSpeaking();
      return;
    }
    setSpeakError('');
    setSpeakingId(phrase.id);
    speakAloud(phrase.en.replace(/\s*\((for staff|pharmacist)\)\s*$/i, ''), {
      lang: 'en',
      onEnd: () => setSpeakingId((id) => (id === phrase.id ? null : id)),
      onStopped: () => setSpeakingId((id) => (id === phrase.id ? null : id)),
      onError: (message) => {
        setSpeakingId(null);
        setSpeakError(message);
      }
    });
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-5">

      {/* Intro + search */}
      <section className="bg-white rounded-3xl p-5 border border-slate-200 shadow-xs space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-end lg:justify-between gap-3">
          <div>
            <h2 className="text-lg font-extrabold text-slate-900">Phrases for the place you are visiting</h2>
            <p className="text-xs text-slate-500 mt-1">
              {PHRASES.length} everyday phrases in English, Telugu and Hindi. {totalWithVideo} have a real ISL video
              recorded by signers; the rest show the written phrase and can be spoken aloud.
            </p>
          </div>
          <div className="relative w-full lg:w-80">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
            <label htmlFor="scenario-search" className="sr-only">Search phrases</label>
            <input
              id="scenario-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search e.g. water, ticket, doctor, నీళ్లు, पानी"
              className="w-full rounded-xl bg-slate-50 border border-slate-200 pl-9 pr-9 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-300"
            />
            {query && (
              <button
                type="button"
                onClick={() => setQuery('')}
                aria-label="Clear search"
                className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded-lg text-slate-400 hover:text-slate-700"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        {/* Place selector */}
        <div role="group" aria-label="Choose a place" className="flex flex-wrap gap-2">
          {PLACES.map((pl) => {
            const Icon = PLACE_ICONS[pl.icon] || LayoutGrid;
            const active = place === pl.id;
            return (
              <button
                key={pl.id}
                type="button"
                onClick={() => setPlace(pl.id)}
                aria-pressed={active}
                className={`px-3.5 py-2 rounded-2xl text-xs font-bold transition flex items-center gap-1.5 border ${
                  active
                    ? 'bg-sky-600 text-white border-sky-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-200 hover:bg-sky-50 hover:border-sky-200'
                }`}
              >
                <Icon className="w-4 h-4" aria-hidden="true" />
                <span>{pl.label}</span>
                <span className={`text-[10px] font-semibold ${active ? 'text-sky-100' : 'text-slate-400'}`}>{placeCounts[pl.id]}</span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <p className="text-slate-600" aria-live="polite">
            Showing <strong>{visible.length}</strong> {visible.length === 1 ? 'phrase' : 'phrases'} for <strong>{placeLabel}</strong>
            {query.trim() && <> matching “{query.trim()}”</>} · {visibleWithVideo} with ISL video
          </p>
          <label className="inline-flex items-center gap-2 font-semibold text-slate-600 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={videoOnly}
              onChange={(e) => setVideoOnly(e.target.checked)}
              className="w-4 h-4 rounded border-slate-300 text-sky-600 focus:ring-sky-300"
            />
            <span>Only phrases with an ISL video</span>
          </label>
        </div>
      </section>

      {speakError && (
        <p role="alert" className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-xl px-3 py-2 flex items-start gap-1.5">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{speakError}</span>
        </p>
      )}

      {/* Cards */}
      {visible.length === 0 ? (
        <div className="bg-white rounded-3xl p-10 border border-slate-200 text-center space-y-3">
          <Search className="w-8 h-8 text-slate-300 mx-auto" aria-hidden="true" />
          <p className="text-sm font-bold text-slate-800">
            No phrases found{query.trim() ? <> for “{query.trim()}”</> : null} in {placeLabel}
            {videoOnly ? ' with an ISL video' : ''}.
          </p>
          <div className="flex flex-wrap justify-center gap-2">
            {query && (
              <button type="button" onClick={() => setQuery('')} className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-white text-slate-700 border border-slate-200 hover:bg-slate-50">
                Clear search
              </button>
            )}
            {place !== 'all' && (
              <button type="button" onClick={() => setPlace('all')} className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-sky-600 text-white hover:bg-sky-700">
                Search all places
              </button>
            )}
            {videoOnly && (
              <button type="button" onClick={() => setVideoOnly(false)} className="px-3.5 py-1.5 rounded-xl text-xs font-bold bg-white text-slate-700 border border-slate-200 hover:bg-slate-50">
                Include phrases without video
              </button>
            )}
          </div>
        </div>
      ) : (
        <ul className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {visible.map((ph) => {
            const speaking = speakingId === ph.id;
            const videoSource = ph.video ? ISL_VIDEO_SOURCES[ISL_VIDEOS[ph.video]?.source] : null;
            return (
              <li
                key={ph.id}
                className="bg-white rounded-3xl p-5 border border-slate-200 shadow-xs flex flex-col justify-between hover:border-sky-300 transition"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-1.5 mb-3">
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-sky-50 text-sky-800 border border-sky-100">
                      {SITUATIONS[ph.situation]}
                    </span>
                    {ph.urgent && (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-100 text-rose-800">Urgent</span>
                    )}
                    {ph.video ? (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 flex items-center gap-1">
                        <Video className="w-3 h-3" aria-hidden="true" /> ISL video
                      </span>
                    ) : (
                      <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-50 text-slate-500 border border-slate-200">
                        No video yet
                      </span>
                    )}
                  </div>

                  <p className="text-sm font-bold text-slate-900 leading-relaxed">{ph.en}</p>
                  <dl className="mt-2 space-y-1 text-[13px] text-slate-700">
                    <div className="flex gap-2">
                      <dt className="shrink-0 w-12 text-[10px] font-bold uppercase tracking-wide text-slate-400 pt-0.5">తెలుగు</dt>
                      <dd lang="te">{ph.te}</dd>
                    </div>
                    <div className="flex gap-2">
                      <dt className="shrink-0 w-12 text-[10px] font-bold uppercase tracking-wide text-slate-400 pt-0.5">हिन्दी</dt>
                      <dd lang="hi">{ph.hi}</dd>
                    </div>
                  </dl>
                </div>

                <div className="pt-4 mt-4 border-t border-slate-100 flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleSpeak(ph)}
                    aria-label={speaking ? `Stop speaking: ${ph.en}` : `Speak aloud in English: ${ph.en}`}
                    className={`flex-1 py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition ${
                      speaking ? 'bg-rose-500 text-white hover:bg-rose-600' : 'bg-slate-100 text-slate-700 hover:bg-sky-50 hover:text-sky-800'
                    }`}
                  >
                    {speaking ? <Square className="w-3.5 h-3.5" aria-hidden="true" /> : <Volume2 className="w-3.5 h-3.5" aria-hidden="true" />}
                    <span>{speaking ? 'Stop' : 'Speak Aloud'}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onSelectVideo && onSelectVideo(ph)}
                    aria-label={`Open sign guide: ${ph.en}${ph.video ? ` (ISL video from ${videoSource?.short})` : ' (no verified video yet)'}`}
                    className="flex-1 py-2 px-3 rounded-xl bg-sky-50 hover:bg-sky-100 text-sky-800 text-xs font-bold flex items-center justify-center gap-1.5 transition border border-sky-200"
                  >
                    <PlayCircle className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
                    <span>Sign Guide</span>
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <footer className="text-[11px] text-slate-500 leading-relaxed space-y-1 px-1">
        <p>
          ISL videos: {Object.values(ISL_VIDEO_SOURCES).map((src, i) => (
            <span key={src.url}>
              {i > 0 && '; '}
              <a href={src.url} target="_blank" rel="noopener noreferrer" className="underline hover:text-slate-700">{src.short}</a>
              {' '}({src.authors}, {src.license})
            </span>
          ))}. Re-encoded for the web; signing unedited.
        </p>
        <p>Telugu and Hindi translations were written for this phrase library and are awaiting review by native speakers.</p>
      </footer>
    </div>
  );
};

export default Scenarios;
