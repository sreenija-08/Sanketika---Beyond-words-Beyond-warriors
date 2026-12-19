import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, CheckCircle2, RotateCcw, BadgeCheck, Info, PlayCircle, Shuffle, Check, X } from 'lucide-react';
import { useAcademy } from './AcademyContext';
import { HandMotionPlayer, PhotoViewer, VideoViewer } from './MediaViewers';
import { AcademyPage, StatusBadge, SourceList, Loading, ErrorBox, card, btnPrimary, btnSecondary } from './academyUi';

function shuffled(arr) {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}

// Self-check: put the signs in the order the dataset signer used. Not scored or saved.
function GlossOrderExercise({ example }) {
  const words = useMemo(() => example.gloss.split(/\s+/).filter(Boolean), [example.gloss]);
  const [pool, setPool] = useState(() => shuffled(words.map((w, i) => ({ w, i }))));
  const [picked, setPicked] = useState([]);
  const done = picked.length === words.length;
  const right = done && picked.every((p, k) => p.w === words[k]);
  const reset = () => { setPool(shuffled(words.map((w, i) => ({ w, i })))); setPicked([]); };
  return (
    <div className="rounded-xl bg-white/5 border border-white/10 p-4 space-y-3" data-exercise>
      <p className="text-sm text-slate-200">“{example.english}”</p>
      <div className="min-h-[2.5rem] flex flex-wrap gap-2 rounded-lg border border-dashed border-white/15 p-2" aria-label="Your order">
        {picked.map((p, k) => (
          <button key={`${p.i}`} type="button" onClick={() => { setPicked(picked.filter((_, j) => j !== k)); setPool([...pool, p]); }}
                  className="px-2.5 py-1 rounded-lg bg-lime-400 text-slate-950 text-xs font-bold">{p.w}</button>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        {pool.map(p => (
          <button key={`${p.i}`} type="button" onClick={() => { setPool(pool.filter(x => x !== p)); setPicked([...picked, p]); }}
                  className="px-2.5 py-1 rounded-lg border border-white/20 text-xs font-bold text-slate-100 hover:bg-white/10">{p.w}</button>
        ))}
      </div>
      <div className="flex items-center gap-3 text-xs">
        <button type="button" onClick={reset} className={btnSecondary}><Shuffle className="w-3.5 h-3.5" aria-hidden="true" /> Reset</button>
        {done && (right
          ? <span className="inline-flex items-center gap-1 font-bold text-lime-300"><Check className="w-4 h-4" aria-hidden="true" /> Matches the ISLVT signer's order: {example.gloss}</span>
          : <span className="inline-flex items-center gap-1 font-bold text-amber-300"><X className="w-4 h-4" aria-hidden="true" /> Not the order in the dataset. It was: {example.gloss}</span>)}
      </div>
    </div>
  );
}

function GrammarBody({ lesson, sources }) {
  const examples = lesson.examples || [];
  const exercises = examples.filter(e => e.exercise);
  const shown = examples.filter(e => !e.exercise);
  return (
    <div className="space-y-5">
      <ul className="space-y-3">
        {lesson.points.map((p, i) => (
          <li key={i} className={`rounded-xl p-4 border text-sm leading-relaxed ${p.kind === 'sourced' ? 'border-lime-400/25 bg-lime-400/5' : 'border-amber-400/25 bg-amber-400/5'}`} data-point-kind={p.kind}>
            <span className={`inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wide mb-1 ${p.kind === 'sourced' ? 'text-lime-300' : 'text-amber-300'}`}>
              {p.kind === 'sourced' ? <BadgeCheck className="w-3.5 h-3.5" aria-hidden="true" /> : <Info className="w-3.5 h-3.5" aria-hidden="true" />}
              {p.kind === 'sourced' ? `Sourced · ${sources[p.source]?.name || p.source}` : p.kind === 'observed' ? `Observation · ${sources[p.source]?.name || p.source} (not an official rule)` : 'Note'}
            </span>
            <p className="text-slate-200">{p.text}</p>
          </li>
        ))}
      </ul>
      {shown.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-bold text-white">Examples from the datasets</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            {shown.map((e, i) => (
              <div key={i} className="rounded-xl bg-white/5 border border-white/10 p-3 space-y-2">
                <p className="text-sm text-slate-200">“{e.english}”</p>
                {e.gloss && <p className="font-mono text-sm font-bold text-lime-300 tracking-wide">{e.gloss}</p>}
                <p className="text-[11px] text-slate-500">Gloss: {sources[e.source]?.name || e.source}</p>
                {e.video && <VideoViewer recordings={[e.video]} title={e.english} compact />}
                {e.phrase_lesson && <Link to={`/academy/phrases/${e.phrase_lesson}`} className="inline-flex items-center gap-1 text-xs font-semibold text-lime-300"><PlayCircle className="w-3.5 h-3.5" aria-hidden="true" /> Open the phrase lesson</Link>}
              </div>
            ))}
          </div>
        </div>
      )}
      {exercises.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-bold text-white">Try it (self-check, not scored or saved)</h3>
          {exercises.map((e, i) => <GlossOrderExercise key={i} example={e} />)}
        </div>
      )}
    </div>
  );
}

export default function LessonPage() {
  const { module, slug } = useParams();
  const { catalog, error, reload, byModule, statusOf, setLessonStatus, unmarkLesson, progressError } = useAcademy();
  const [busy, setBusy] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const opened = useRef(null);
  const lesson = catalog?.lessons.find(l => l.slug === slug);
  const status = statusOf(slug);

  useEffect(() => {
    // Opening a lesson marks it In Progress (once per visit; never downgrades Completed).
    if (!lesson || progressError || opened.current === slug || status !== 'not_started') return;
    opened.current = slug;
    setLessonStatus(slug, 'in_progress').catch(e => setSaveError(e.message));
  }, [lesson, slug, status, setLessonStatus, progressError]);

  useEffect(() => { setSaveError(null); }, [slug]);

  if (error) return <AcademyPage title="Lesson"><ErrorBox message={error} onRetry={reload} /></AcademyPage>;
  if (!catalog) return <AcademyPage title="Lesson"><Loading /></AcademyPage>;
  if (!lesson || lesson.module !== module) return <Navigate to={`/academy/${module}`} replace />;

  const meta = catalog.modules.find(m => m.key === module);
  const list = byModule[module];
  const idx = list.findIndex(l => l.slug === slug);
  const prev = idx > 0 ? list[idx - 1] : null;
  const next = idx < list.length - 1 ? list[idx + 1] : null;
  const crumbs = [{ label: 'ISL Academy', to: '/academy' }, { label: meta.title, to: `/academy/${module}` },
    ...(lesson.category_title ? [{ label: lesson.category_title }] : []), { label: lesson.title }];

  const act = async (fn) => {
    setBusy(true); setSaveError(null);
    try { await fn(); } catch (e) { setSaveError(e.message); } finally { setBusy(false); }
  };

  return (
    <AcademyPage crumbs={crumbs} back={{ to: `/academy/${module}`, label: `Back to ${meta.title}` }}
                 title={module === 'alphabet' ? `Letter ${lesson.title}` : module === 'numbers' ? `Number ${lesson.title}` : lesson.title}
                 subtitle={`Lesson ${idx + 1} of ${list.length}${lesson.category_title ? ` · ${lesson.category_title}` : ''}`}
                 actions={<StatusBadge status={status} />}>
      <div className="grid gap-5 lg:grid-cols-3">
        <div className={`${card} p-4 sm:p-5 lg:col-span-2 space-y-4`}>
          {lesson.media.type === 'photos' && <PhotoViewer photos={lesson.media.photos} alt={`ISL ${module === 'numbers' ? 'number' : 'letter'} ${lesson.title}`} />}
          {lesson.media.type === 'handmotion' && <HandMotionPlayer url={lesson.media.url} label={`Hand movement for ${lesson.title}`} />}
          {lesson.media.type === 'video' && <VideoViewer recordings={lesson.media.recordings} title={lesson.title} />}
          {lesson.gloss && (
            <div className="rounded-xl bg-white/5 border border-white/10 p-3">
              <span className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Dataset gloss (sign order as written by the dataset authors)</span>
              <p className="font-mono text-base font-bold text-lime-300 tracking-wide mt-1">{lesson.gloss}</p>
            </div>
          )}
          {module === 'grammar' && <GrammarBody lesson={lesson} sources={catalog.sources} />}
          {lesson.note && <p className="text-xs text-slate-400 leading-relaxed">{lesson.note}</p>}
        </div>

        <div className="space-y-4">
          <div className={`${card} p-4 space-y-3`}>
            <h2 className="text-sm font-bold text-white">Your progress</h2>
            {status === 'completed' ? (
              <>
                <p className="text-sm text-lime-300 flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4" aria-hidden="true" /> You marked this lesson as learned.</p>
                <button type="button" className={`${btnSecondary} w-full`} disabled={busy} onClick={() => act(() => unmarkLesson(slug))}>
                  <RotateCcw className="w-4 h-4" aria-hidden="true" /> Mark as not learned
                </button>
              </>
            ) : (
              <button type="button" className={`${btnPrimary} w-full`} disabled={busy || !!progressError} onClick={() => act(() => setLessonStatus(slug, 'completed'))} data-testid="mark-learned">
                <CheckCircle2 className="w-4 h-4" aria-hidden="true" /> {busy ? 'Saving…' : 'Mark as Learned'}
              </button>
            )}
            {saveError && <p className="text-xs text-rose-300" role="alert">Not saved: {saveError}</p>}
            {progressError && <p className="text-xs text-rose-300" role="alert">Progress is unavailable: {progressError}</p>}
          </div>
          <SourceList keys={lesson.sources} sources={catalog.sources} />
          {module !== 'grammar' && (
            <p className="text-[11px] text-slate-500 leading-relaxed">
              This shows how these dataset signers signed it; it is not an official ISLRTC standard and regional versions differ.
              Compare with the <a href={catalog.islrtc_dictionary_url} target="_blank" rel="noopener noreferrer" className="text-lime-300 underline">ISLRTC dictionary</a>.
            </p>
          )}
        </div>
      </div>

      <div className="flex items-center justify-between gap-3">
        {prev ? <Link to={`/academy/${module}/${prev.slug}`} className={btnSecondary} data-testid="prev-lesson"><ArrowLeft className="w-4 h-4" aria-hidden="true" /> {prev.title}</Link> : <span />}
        {next ? <Link to={`/academy/${module}/${next.slug}`} className={btnPrimary} data-testid="next-lesson">{next.title} <ArrowRight className="w-4 h-4" aria-hidden="true" /></Link>
              : <Link to={`/academy/${module}`} className={btnPrimary}>Back to {meta.title}</Link>}
      </div>
    </AcademyPage>
  );
}
