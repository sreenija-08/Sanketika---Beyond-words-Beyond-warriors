import React, { useEffect, useRef, useState } from 'react';
import { Pause, Play, Turtle, FlipHorizontal, Loader2 } from 'lucide-react';

const LINKS = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[17,18],[18,19],[19,20],[0,17]];
const cache = new Map();

function loadMotion(url) {
  if (!cache.has(url)) {
    cache.set(url, fetch(url).then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }).catch(e => { cache.delete(url); throw e; }));
  }
  return cache.get(url);
}

const pill = (on) => `inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${on ? 'bg-lime-400 text-slate-950 border-lime-400' : 'bg-white/5 text-slate-200 border-white/15 hover:bg-white/10'}`;

/**
 * Real hand movement of a dataset signer: MediaPipe hand landmarks drawn as a skeleton, mirrored like a mirror.
 * Same drawing as /sign-practice.html. No video frames or faces are stored.
 */
export function HandMotionPlayer({ url, example = 0, compact = false, label = 'Animated hand movement of a dataset signer' }) {
  const canvasRef = useRef(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [ex, setEx] = useState(example);
  const [playing, setPlaying] = useState(true);
  const [slow, setSlow] = useState(false);
  const [mirror, setMirror] = useState(true);
  const state = useRef({ t0: performance.now(), frozen: 0 });

  useEffect(() => {
    let alive = true;
    setData(null); setError(null); setEx(example);
    loadMotion(url).then(d => alive && setData(d)).catch(e => alive && setError(e.message));
    return () => { alive = false; };
  }, [url, example]);

  useEffect(() => { state.current.t0 = performance.now(); }, [ex, slow]);

  useEffect(() => {
    const e = data?.examples?.[ex];
    const cv = canvasRef.current;
    if (!e || !cv) return undefined;
    const ctx = cv.getContext('2d');
    cv.width = 640;
    cv.height = Math.round(640 * e.h / e.w);
    const W = cv.width, H = cv.height, n = e.frames.length;
    const pt = (arr, j) => [(mirror ? 1 - arr[2 * j] : arr[2 * j]) * W, arr[2 * j + 1] * H];
    const meanX = s => { let a = 0, c = 0; e.frames.forEach(fr => { if (fr[s]) { a += mirror ? 1 - fr[s][0] : fr[s][0]; c++; } }); return c ? a / c : (s ? 0.75 : 0.25); };
    const leftSlot = meanX(0) <= meanX(1) ? 0 : 1;
    const col = s => (s === leftSlot ? '#a3e635' : '#38bdf8');
    let raf;
    const draw = (now) => {
      const dur = e.seconds * 1000 * (slow ? 2 : 1), pause = 700, cyc = dur + pause;
      if (!playing) state.current.t0 = now - state.current.frozen;
      const el = (((now - state.current.t0) % cyc) + cyc) % cyc;
      state.current.frozen = el;
      const f = Math.max(0, Math.min(n - 1, Math.floor(el / dur * n)));
      ctx.fillStyle = '#060b16'; ctx.fillRect(0, 0, W, H);
      ctx.strokeStyle = '#1e293b'; ctx.setLineDash([6, 6]); ctx.strokeRect(4, 4, W - 8, H - 8); ctx.setLineDash([]);
      for (const s of [0, 1]) {
        ctx.strokeStyle = col(s) + '55'; ctx.lineWidth = 2; ctx.beginPath(); let started = false;
        e.frames.forEach(fr => { if (fr[s]) { const [x, y] = pt(fr[s], 0); started ? ctx.lineTo(x, y) : ctx.moveTo(x, y); started = true; } else started = false; });
        ctx.stroke();
      }
      const fr = e.frames[f] || [null, null];
      for (const s of [0, 1]) {
        if (!fr[s]) continue;
        ctx.strokeStyle = col(s); ctx.lineWidth = 3; ctx.lineCap = 'round';
        LINKS.forEach(([a, b]) => { const p = pt(fr[s], a), q = pt(fr[s], b); ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.stroke(); });
        ctx.fillStyle = '#f8fafc';
        for (let j = 0; j < 21; j++) { const [x, y] = pt(fr[s], j); ctx.beginPath(); ctx.arc(x, y, j === 0 ? 5 : 3, 0, 7); ctx.fill(); }
      }
      if (el > dur) { ctx.fillStyle = '#94a3b8'; ctx.font = '14px system-ui'; ctx.fillText('…hands down, sign again', 14, H - 14); }
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [data, ex, playing, slow, mirror]);

  if (error) return <div className="rounded-xl bg-rose-500/10 border border-rose-400/30 p-4 text-sm text-rose-200" role="alert">Could not load the hand-movement recording ({error}).</div>;
  if (!data) return <div className="aspect-video rounded-xl bg-[#060b16] flex items-center justify-center text-slate-400 text-sm"><Loader2 className="w-4 h-4 animate-spin mr-2" aria-hidden="true" /> Loading recording…</div>;
  const count = data.examples.length;
  return (
    <div className="space-y-3" data-handmotion>
      <canvas ref={canvasRef} className="w-full rounded-xl bg-[#060b16]" role="img" aria-label={label} />
      <div className="flex flex-wrap gap-2">
        <button type="button" className={pill(playing)} onClick={() => setPlaying(p => !p)}>
          {playing ? <Pause className="w-3.5 h-3.5" aria-hidden="true" /> : <Play className="w-3.5 h-3.5" aria-hidden="true" />} {playing ? 'Pause' : 'Play'}
        </button>
        <button type="button" className={pill(slow)} onClick={() => setSlow(s => !s)} aria-pressed={slow}><Turtle className="w-3.5 h-3.5" aria-hidden="true" /> Slow (½×)</button>
        {!compact && <button type="button" className={pill(mirror)} onClick={() => setMirror(m => !m)} aria-pressed={mirror}><FlipHorizontal className="w-3.5 h-3.5" aria-hidden="true" /> Mirror view</button>}
        {!compact && count > 1 && Array.from({ length: count }, (_, i) => (
          <button key={i} type="button" className={pill(i === ex)} onClick={() => setEx(i)} aria-pressed={i === ex}>Signer clip {i + 1}</button>
        ))}
      </div>
      {!compact && (
        <p className="text-[11px] text-slate-500">Green and blue lines are the two hands; faint lines show each wrist's path. A hand that vanishes for a moment was not detected in that video frame.</p>
      )}
    </div>
  );
}

export function PhotoViewer({ photos = [], alt }) {
  const [i, setI] = useState(0);
  useEffect(() => setI(0), [photos]);
  if (!photos.length) return null;
  const p = photos[Math.min(i, photos.length - 1)];
  return (
    <div className="space-y-3" data-photos>
      <div className="rounded-xl bg-black/40 overflow-hidden flex items-center justify-center">
        <img src={p.url} alt={`${alt} (${p.signer})`} className="max-h-[420px] w-auto object-contain" width={p.width} height={p.height} />
      </div>
      {photos.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {photos.map((ph, k) => (
            <button key={ph.url} type="button" className={pill(k === i)} onClick={() => setI(k)} aria-pressed={k === i}>{ph.signer}</button>
          ))}
        </div>
      )}
    </div>
  );
}

export function VideoViewer({ recordings = [], title, compact = false }) {
  const [i, setI] = useState(0);
  useEffect(() => setI(0), [recordings]);
  if (!recordings.length) return null;
  const r = recordings[Math.min(i, recordings.length - 1)];
  return (
    <div className="space-y-3" data-video>
      <video key={r.video_url} src={r.video_url} poster={r.poster_url} controls muted playsInline preload="metadata"
             className="w-full max-h-[420px] rounded-xl bg-black" aria-label={title} />
      {!compact && recordings.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {recordings.map((rec, k) => (
            <button key={rec.video_url} type="button" className={pill(k === i)} onClick={() => setI(k)} aria-pressed={k === i}>Recording {k + 1}</button>
          ))}
        </div>
      )}
    </div>
  );
}

// Media of a quiz / practice question (photo, hand movement or video). Never shows the answer.
export function QuestionMedia({ media }) {
  if (!media) return null;
  if (media.type === 'photo') return <div className="rounded-xl bg-black/40 overflow-hidden flex justify-center"><img src={media.url} alt="Sign to identify" className="max-h-[340px] w-auto object-contain" /></div>;
  if (media.type === 'handmotion') return <HandMotionPlayer url={media.url} example={media.example || 0} compact label="Hand movement to identify" />;
  if (media.type === 'video') return <VideoViewer recordings={[{ video_url: media.url, poster_url: media.poster_url }]} title="Signed sentence to identify" compact />;
  return null;
}
