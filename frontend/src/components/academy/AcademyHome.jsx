import React from 'react';
import { Link } from 'react-router-dom';
import { CaseSensitive, Hash, BookOpen, MessagesSquare, Network, Target, HelpCircle, TrendingUp, ArrowRight } from 'lucide-react';
import { useAcademy } from './AcademyContext';
import { AcademyPage, ProgressBar, Loading, ErrorBox, card, btnSecondary, VerificationLegend } from './academyUi';

export const MODULE_ICONS = { alphabet: CaseSensitive, numbers: Hash, vocabulary: BookOpen, phrases: MessagesSquare, grammar: Network, practice: Target, quizzes: HelpCircle };
export const moduleLink = (key) => (key === 'quizzes' ? '/quizzes' : `/academy/${key}`);

export default function AcademyHome() {
  const { catalog, error, progressError, reload, moduleProgress } = useAcademy();
  if (error) return <AcademyPage title="ISL Academy"><ErrorBox message={error} onRetry={reload} /></AcademyPage>;
  if (!catalog) return <AcademyPage title="ISL Academy"><Loading text="Loading the Academy…" /></AcademyPage>;

  const lessonModules = catalog.modules.filter(m => m.kind === 'lessons');
  const totals = lessonModules.reduce((acc, m) => { const p = moduleProgress(m.key); acc.t += p.total; acc.c += p.completed; return acc; }, { t: 0, c: 0 });
  const overall = totals.t ? Math.round((100 * totals.c) / totals.t) : 0;

  return (
    <AcademyPage
      title="Indian Sign Language Academy"
      subtitle="Every lesson shows a real ISL recording from a named dataset, or says plainly that none is available. SANKETIKA never writes its own handshape descriptions."
      actions={<Link to="/progress" className={btnSecondary}><TrendingUp className="w-4 h-4" aria-hidden="true" /> My Progress</Link>}
    >
      {progressError && <ErrorBox message={`Your lesson progress could not be loaded: ${progressError}`} onRetry={reload} />}

      <div className={`${card} p-5 sm:p-6 flex flex-col md:flex-row md:items-center gap-5`}>
        <div className="flex-1 space-y-2">
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-sm font-semibold text-slate-300">Overall lesson completion</span>
            <span className="text-2xl font-black text-lime-300" data-testid="overall-percent">{overall}%</span>
          </div>
          <ProgressBar value={overall} label="Overall lesson completion" />
          <p className="text-xs text-slate-400">{totals.c} of {totals.t} lessons completed. Quiz accuracy is tracked separately in My Progress.</p>
        </div>
        <VerificationLegend />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {catalog.modules.map((m, idx) => {
          const Icon = MODULE_ICONS[m.key] || BookOpen;
          const p = m.kind === 'lessons' ? moduleProgress(m.key) : null;
          return (
            <Link key={m.key} to={moduleLink(m.key)} data-module-card={m.key}
                  className={`${card} p-5 group hover:border-lime-400/50 hover:bg-[#14203a] transition flex flex-col gap-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-lime-300`}>
              <div className="flex items-start justify-between gap-3">
                <span className="w-11 h-11 rounded-xl bg-lime-400/10 border border-lime-400/25 flex items-center justify-center">
                  <Icon className="w-5 h-5 text-lime-300" aria-hidden="true" />
                </span>
                <span className="text-[11px] font-bold text-slate-500">Module {idx + 1}</span>
              </div>
              <div className="space-y-1">
                <h2 className="text-lg font-bold text-white group-hover:text-lime-200">{m.title}</h2>
                <p className="text-sm text-slate-400">{m.summary}</p>
              </div>
              <div className="mt-auto space-y-2">
                {p ? (
                  <>
                    <div className="flex justify-between text-xs text-slate-400">
                      <span>{p.completed} / {p.total} lessons{m.unavailable_count ? ` · ${m.unavailable_count} unavailable` : ''}</span>
                      <span className="font-bold text-lime-300">{p.percent}%</span>
                    </div>
                    <ProgressBar value={p.percent} small label={`${m.title} completion`} />
                  </>
                ) : (
                  <span className="inline-flex items-center gap-1 text-xs font-bold text-lime-300">Open <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" /></span>
                )}
              </div>
            </Link>
          );
        })}
      </div>

      <p className="text-xs text-slate-500">
        Official ISLRTC illustrations are not bundled: the ISLRTC dictionary site could not be reached while building this Academy.
        Compare any sign with the <a href={catalog.islrtc_dictionary_url} target="_blank" rel="noopener noreferrer" className="text-lime-300 underline">ISLRTC dictionary</a>; regional versions differ.
      </p>
    </AcademyPage>
  );
}
