import React, { useMemo, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { EyeOff, Search, PlayCircle } from 'lucide-react';
import { useAcademy } from './AcademyContext';
import { AcademyPage, ProgressBar, StatusBadge, Loading, ErrorBox, card, VerificationLegend } from './academyUi';

const LESSON_MODULES = ['alphabet', 'numbers', 'vocabulary', 'phrases', 'grammar'];

function LessonTile({ lesson, status, big }) {
  return (
    <Link to={`/academy/${lesson.module}/${lesson.slug}`} data-lesson={lesson.slug}
          className={`${card} p-3 hover:border-lime-400/50 hover:bg-[#14203a] transition flex ${big ? 'flex-col items-center text-center gap-2 py-4' : 'items-center justify-between gap-3'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-lime-300`}>
      <span className={big ? 'text-3xl font-black text-white' : 'text-sm font-semibold text-slate-100 min-w-0'}>{lesson.title}</span>
      <StatusBadge status={status} />
    </Link>
  );
}

function Unavailable({ items }) {
  if (!items?.length) return null;
  return (
    <ul className="grid gap-2 sm:grid-cols-2" aria-label="Not available yet">
      {items.map(u => (
        <li key={`${u.category}-${u.label}`} className="rounded-xl border border-dashed border-white/15 p-3 text-xs text-slate-400" data-unavailable={u.label}>
          <span className="flex items-center gap-1.5 font-bold text-slate-300"><EyeOff className="w-3.5 h-3.5" aria-hidden="true" /> {u.label} — Unavailable</span>
          <span className="block mt-1">{u.reason}</span>
          {u.phrase_lesson && (
            <Link to={`/academy/phrases/${u.phrase_lesson}`} className="mt-1 inline-flex items-center gap-1 font-semibold text-lime-300 hover:text-lime-200">
              <PlayCircle className="w-3.5 h-3.5" aria-hidden="true" /> Related sentence video: “{u.phrase_text}”
            </Link>
          )}
        </li>
      ))}
    </ul>
  );
}

export default function ModulePage() {
  const { module } = useParams();
  const { catalog, error, reload, byModule, statusOf, moduleProgress } = useAcademy();
  const [q, setQ] = useState('');
  const lessons = byModule[module] || [];
  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase();
    return s ? lessons.filter(l => l.title.toLowerCase().includes(s)) : lessons;
  }, [lessons, q]);

  if (!LESSON_MODULES.includes(module)) return <Navigate to="/academy" replace />;
  if (error) return <AcademyPage title="ISL Academy"><ErrorBox message={error} onRetry={reload} /></AcademyPage>;
  if (!catalog) return <AcademyPage title="ISL Academy"><Loading /></AcademyPage>;

  const meta = catalog.modules.find(m => m.key === module);
  const p = moduleProgress(module);
  const unavailable = catalog.unavailable[module] || [];
  const categories = catalog.categories[module];
  const crumbs = [{ label: 'ISL Academy', to: '/academy' }, { label: meta.title }];

  return (
    <AcademyPage crumbs={crumbs} back={{ to: '/academy', label: 'All modules' }} title={meta.title} subtitle={meta.summary}>
      <div className={`${card} p-5 space-y-2`}>
        <div className="flex justify-between text-sm">
          <span className="text-slate-300">{p.completed} of {p.total} completed · {p.inProgress} in progress</span>
          <span className="font-bold text-lime-300">{p.percent}%</span>
        </div>
        <ProgressBar value={p.percent} label={`${meta.title} completion`} />
        <VerificationLegend />
      </div>

      {module === 'vocabulary' && (
        <label className="flex items-center gap-2 rounded-xl bg-white/5 border border-white/10 px-3 py-2 max-w-sm">
          <Search className="w-4 h-4 text-slate-400" aria-hidden="true" />
          <span className="sr-only">Search words</span>
          <input value={q} onChange={e => setQ(e.target.value)} placeholder="Search words…" className="bg-transparent outline-none text-sm text-slate-100 placeholder:text-slate-500 w-full" />
        </label>
      )}

      {categories ? (
        categories.map(c => {
          const list = filtered.filter(l => l.category === c.key);
          const un = q ? [] : unavailable.filter(u => u.category === c.key);
          if (!list.length && !un.length) return null;
          const done = list.filter(l => statusOf(l.slug) === 'completed').length;
          return (
            <section key={c.key} className="space-y-3" aria-labelledby={`cat-${c.key}`}>
              <h2 id={`cat-${c.key}`} className="text-base font-bold text-white flex items-baseline gap-2">
                {c.title} <span className="text-xs font-semibold text-slate-500">{done}/{list.length} completed</span>
              </h2>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {list.map(l => <LessonTile key={l.slug} lesson={l} status={statusOf(l.slug)} />)}
              </div>
              <Unavailable items={un} />
            </section>
          );
        })
      ) : (
        <>
          <div className={`grid gap-2 ${module === 'grammar' ? 'sm:grid-cols-2' : 'grid-cols-3 sm:grid-cols-5 lg:grid-cols-7'}`}>
            {filtered.map(l => <LessonTile key={l.slug} lesson={l} status={statusOf(l.slug)} big={module !== 'grammar'} />)}
          </div>
          <Unavailable items={unavailable} />
        </>
      )}
      {filtered.length === 0 && q && <p className="text-sm text-slate-400">No word matches “{q}”.</p>}
    </AcademyPage>
  );
}
