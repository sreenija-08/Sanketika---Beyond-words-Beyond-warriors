import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, LineChart, Line, Cell } from 'recharts';
import { BookOpenCheck, Target, Trophy, TrendingDown, Activity, Camera, GraduationCap, HelpCircle, Star, AlertCircle } from 'lucide-react';
import { academyApi } from '../../services/academyApi';
import { AcademyPage, ProgressBar, Loading, ErrorBox, EmptyState, card, btnPrimary, btnSecondary, formatDateTime } from './academyUi';

const AXIS = { fill: '#94a3b8', fontSize: 11 };
const TIP = { contentStyle: { background: '#0b1220', border: '1px solid rgba(255,255,255,0.15)', borderRadius: 12, color: '#e2e8f0', fontSize: 12 }, cursor: { fill: 'rgba(255,255,255,0.04)' } };
const SHORT = { 'ISL Alphabet': 'Alphabet', 'Everyday Vocabulary': 'Vocabulary', 'Common Phrases': 'Phrases', 'Grammar & Sentence Formation': 'Grammar' };
const pct = (v) => (v === null || v === undefined ? '—' : `${v}%`);

function Stat({ icon: Icon, label, value, sub, testid }) {
  return (
    <div className={`${card} p-4 space-y-1`} data-testid={testid}>
      <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-400"><Icon className="w-3.5 h-3.5 text-lime-300" aria-hidden="true" /> {label}</span>
      <p className="text-2xl font-black text-white">{value}</p>
      {sub && <p className="text-[11px] text-slate-500">{sub}</p>}
    </div>
  );
}

function Section({ title, icon: Icon, children, id }) {
  return (
    <section className={`${card} p-5 space-y-4`} aria-labelledby={id}>
      <h2 id={id} className="text-base font-bold text-white flex items-center gap-2"><Icon className="w-4 h-4 text-lime-300" aria-hidden="true" /> {title}</h2>
      {children}
    </section>
  );
}

export default function ProgressPage() {
  const [d, setD] = useState(null);
  const [error, setError] = useState(null);
  const load = useCallback(async () => {
    setError(null);
    try { setD(await academyApi.dashboard()); } catch (e) { setError(e.message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const crumbs = [{ label: 'ISL Academy', to: '/academy' }, { label: 'My Progress' }];
  const page = (children) => (
    <AcademyPage crumbs={crumbs} title="My Progress"
                 subtitle="Lesson completion and quiz accuracy are separate: completing a lesson never changes your accuracy, and accuracy = correct answers ÷ answered questions in saved quizzes."
                 actions={<><Link to="/academy" className={btnSecondary}><GraduationCap className="w-4 h-4" aria-hidden="true" /> Academy</Link><Link to="/quizzes" className={btnPrimary}><HelpCircle className="w-4 h-4" aria-hidden="true" /> Quizzes</Link></>}>
      {children}
    </AcademyPage>
  );
  if (error) return page(<ErrorBox message={error} onRetry={load} />);
  if (!d) return page(<Loading text="Loading your progress…" />);

  const L = d.lessons, Q = d.quizzes;
  const nothingYet = L.completed === 0 && L.in_progress === 0 && Q.attempts === 0 && d.camera_practice.attempts === 0;
  const quizzesTaken = Q.per_quiz.filter(q => q.attempts > 0);
  const trend = [...Q.history].reverse().map((a, k) => ({ n: k + 1, percent: a.percent, label: `${a.quiz_title} · ${formatDateTime(a.submitted_at)}` }));
  const modAcc = d.module_accuracy.filter(m => m.answered > 0);

  return page(
    <>
      {nothingYet && (
        <EmptyState icon={GraduationCap} title="No progress yet"
                    action={<div className="flex justify-center gap-2"><Link to="/academy" className={btnPrimary}>Start a lesson</Link><Link to="/quizzes" className={btnSecondary}>Take a quiz</Link></div>}>
          Open a lesson and press <b>Mark as Learned</b>, or submit a quiz. Your lessons, quiz attempts and answers are saved to your account and appear here.
        </EmptyState>
      )}

      <div className="grid gap-3 grid-cols-2 lg:grid-cols-4">
        <Stat icon={BookOpenCheck} label="Lessons completed" value={`${L.completed} / ${L.total}`} sub={`${L.percent}% complete · ${L.remaining} remaining · ${L.in_progress} in progress`} testid="stat-lessons" />
        <Stat icon={Target} label="Quiz accuracy" value={pct(Q.accuracy)} sub={Q.answered ? `${Q.correct} correct of ${Q.answered} answered` : 'No quiz submitted yet'} testid="stat-accuracy" />
        <Stat icon={HelpCircle} label="Quiz attempts" value={Q.attempts} sub={`${quizzesTaken.length} of 6 quizzes tried`} testid="stat-attempts" />
        <Stat icon={Camera} label="Camera practice" value={d.camera_practice.attempts} sub={`${d.camera_practice.distinct_signs} different signs recognised by the model`} />
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Lesson completion by module" icon={BookOpenCheck} id="lesson-modules">
          <ul className="space-y-3">
            {L.modules.map(m => (
              <li key={m.key} data-module-progress={m.key}>
                <div className="flex justify-between text-sm mb-1">
                  <Link to={`/academy/${m.key}`} className="text-slate-200 hover:text-lime-300">{m.title}</Link>
                  <span className="text-slate-400">{m.completed}/{m.total} · <b className="text-lime-300">{m.percent}%</b></span>
                </div>
                <ProgressBar value={m.percent} small label={`${m.title} lessons`} />
              </li>
            ))}
          </ul>
          <div className="pt-2 border-t border-white/5">
            <div className="flex justify-between text-sm mb-1"><span className="font-bold text-white">Overall</span><span className="font-bold text-lime-300">{L.percent}%</span></div>
            <ProgressBar value={L.percent} label="Overall lesson completion" />
          </div>
        </Section>

        <Section title="Quiz accuracy by module" icon={Target} id="module-accuracy">
          {modAcc.length === 0 ? (
            <p className="text-sm text-slate-400" data-empty-state>No answered quiz questions yet. Accuracy appears after your first submitted quiz.</p>
          ) : (
            <>
              <div className="h-56" role="img" aria-label={`Accuracy by module: ${modAcc.map(m => `${m.title} ${m.accuracy}%`).join(', ')}`}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={modAcc} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                    <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                    <XAxis dataKey="title" tick={AXIS} tickFormatter={t => SHORT[t] || t} interval={0} />
                    <YAxis domain={[0, 100]} tick={AXIS} unit="%" />
                    <Tooltip {...TIP} formatter={(v, _n, p) => [`${v}% (${p.payload.correct}/${p.payload.answered})`, 'Accuracy']} />
                    <Bar dataKey="accuracy" radius={[6, 6, 0, 0]}>
                      {modAcc.map(m => <Cell key={m.key} fill={m.accuracy >= 80 ? '#a3e635' : m.accuracy >= 60 ? '#facc15' : '#fb7185'} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="grid gap-2 sm:grid-cols-2 text-sm">
                <div className="rounded-xl bg-lime-400/10 border border-lime-400/25 p-3" data-testid="best-module">
                  <span className="flex items-center gap-1 text-xs font-bold text-lime-300"><Trophy className="w-3.5 h-3.5" aria-hidden="true" /> Best module</span>
                  {d.best_module ? <p className="text-white font-semibold">{d.best_module.title} · {d.best_module.accuracy}%</p> : <p className="text-slate-400 text-xs">Answer at least 3 questions in a module.</p>}
                </div>
                <div className="rounded-xl bg-rose-500/10 border border-rose-400/25 p-3" data-testid="weakest-module">
                  <span className="flex items-center gap-1 text-xs font-bold text-rose-300"><TrendingDown className="w-3.5 h-3.5" aria-hidden="true" /> Weakest module</span>
                  {d.weakest_module ? <p className="text-white font-semibold">{d.weakest_module.title} · {d.weakest_module.accuracy}%</p> : <p className="text-slate-400 text-xs">Needs answers in at least 2 modules (3+ each).</p>}
                </div>
              </div>
            </>
          )}
        </Section>
      </div>

      <Section title="Quiz results" icon={HelpCircle} id="quiz-results">
        {quizzesTaken.length === 0 ? (
          <p className="text-sm text-slate-400" data-empty-state>No quiz attempts yet. <Link to="/quizzes" className="text-lime-300 underline">Take a quiz</Link> — every attempt is kept, retries never overwrite earlier ones.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm min-w-[720px]">
              <thead>
                <tr className="text-left text-xs text-slate-400 border-b border-white/10">
                  <th className="py-2 pr-3 font-semibold">Quiz</th><th className="py-2 px-2 font-semibold">Attempts</th><th className="py-2 px-2 font-semibold">Latest</th>
                  <th className="py-2 px-2 font-semibold">Best</th><th className="py-2 px-2 font-semibold">Average</th><th className="py-2 px-2 font-semibold">Accuracy</th>
                  <th className="py-2 px-2 font-semibold">Correct</th><th className="py-2 px-2 font-semibold">Incorrect</th><th className="py-2 pl-2 font-semibold">Last attempt</th>
                </tr>
              </thead>
              <tbody>
                {Q.per_quiz.map(q => (
                  <tr key={q.key} className="border-b border-white/5" data-quiz-row={q.key}>
                    <td className="py-2 pr-3 text-slate-100 font-semibold">{q.key === 'legacy' ? q.title : <Link to={`/quizzes/${q.key}`} className="hover:text-lime-300">{q.title}</Link>}</td>
                    <td className="py-2 px-2 text-slate-300">{q.attempts}</td>
                    <td className="py-2 px-2 text-slate-300">{pct(q.latest_percent)}</td>
                    <td className="py-2 px-2 font-bold text-lime-300">{pct(q.best_percent)}</td>
                    <td className="py-2 px-2 text-slate-300">{pct(q.average_percent)}</td>
                    <td className="py-2 px-2 text-slate-300">{pct(q.accuracy)}</td>
                    <td className="py-2 px-2 text-slate-300">{q.attempts ? q.correct : '—'}</td>
                    <td className="py-2 px-2 text-slate-300">{q.attempts ? q.incorrect : '—'}</td>
                    <td className="py-2 pl-2 text-slate-400 text-xs">{q.latest_at ? formatDateTime(q.latest_at) : 'Not attempted'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {trend.length > 1 && (
          <div className="h-52" role="img" aria-label="Score of each quiz attempt over time">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trend} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
                <CartesianGrid stroke="rgba(255,255,255,0.06)" vertical={false} />
                <XAxis dataKey="n" tick={AXIS} />
                <YAxis domain={[0, 100]} tick={AXIS} unit="%" />
                <Tooltip {...TIP} labelFormatter={(_l, p) => p?.[0]?.payload?.label || ''} formatter={v => [`${v}%`, 'Score']} />
                <Line type="monotone" dataKey="percent" stroke="#a3e635" strokeWidth={2.5} dot={{ r: 3, fill: '#a3e635' }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </Section>

      <div className="grid gap-5 lg:grid-cols-2">
        <Section title="Strengths and areas to improve" icon={Star} id="strengths">
          {modAcc.length === 0 ? <p className="text-sm text-slate-400" data-empty-state>Shown after you answer quiz questions.</p> : (
            <div className="space-y-3 text-sm">
              <p><span className="font-bold text-lime-300">Strong (80%+): </span><span className="text-slate-200">{d.strengths.length ? d.strengths.join(', ') : 'none yet'}</span></p>
              <p><span className="font-bold text-rose-300">Needs practice (below 60%): </span><span className="text-slate-200">{d.needs_improvement.length ? d.needs_improvement.join(', ') : 'none'}</span></p>
              {d.not_started_modules.length > 0 && <p><span className="font-bold text-slate-300">Lessons not started: </span><span className="text-slate-400">{d.not_started_modules.join(', ')}</span></p>}
              {d.most_missed.length > 0 && (
                <div>
                  <p className="font-bold text-amber-300 flex items-center gap-1"><AlertCircle className="w-3.5 h-3.5" aria-hidden="true" /> Most missed answers</p>
                  <ul className="mt-1 space-y-0.5">
                    {d.most_missed.map(m => <li key={m.item_ref} className="text-slate-300">{m.answer} <span className="text-slate-500">· missed {m.times_missed}×</span></li>)}
                  </ul>
                </div>
              )}
              <p className="text-[11px] text-slate-500">Modules are ranked only after at least 3 answered questions.</p>
            </div>
          )}
        </Section>

        <Section title="Recent activity" icon={Activity} id="recent-activity">
          {d.recent_activity.length === 0 ? <p className="text-sm text-slate-400" data-empty-state>No activity yet.</p> : (
            <ul className="space-y-2 text-sm">
              {d.recent_activity.map((a, k) => (
                <li key={k} className="flex justify-between gap-3 border-b border-white/5 pb-1.5" data-activity={a.type}>
                  <span className="text-slate-200">{a.text}</span>
                  <span className="text-xs text-slate-500 whitespace-nowrap">{formatDateTime(a.at)}</span>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>

      {Q.history.length > 0 && (
        <Section title="Attempt history" icon={HelpCircle} id="attempt-history">
          <ul className="divide-y divide-white/5 text-sm">
            {Q.history.map(a => (
              <li key={a.id} className="py-2 flex flex-wrap justify-between gap-2" data-attempt={a.id}>
                <span className="text-slate-200">{a.quiz_title}</span>
                <span className="text-slate-400">{a.correct}/{a.total} · <b className="text-lime-300">{a.percent}%</b> · {formatDateTime(a.submitted_at)}</span>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}
