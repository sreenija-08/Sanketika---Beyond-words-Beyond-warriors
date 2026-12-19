import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Video, GraduationCap, MessageSquare, Sparkles, BarChart2, Hand, ArrowRight,
  Award, Target, Activity, Layers, Clock, BookOpenCheck, Loader2
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { getMyProgressSummary, getMyQuizResults } from '../services/api';

/**
 * Authenticated home. Every number shown comes from the backend for the signed-in user
 * (GET /api/v1/progress/summary and /api/v1/quizzes/results/me); nothing is hard-coded or estimated.
 */
const MODULES = [
  { to: '/hub', key: 'liveHub', icon: Video, text: 'Sign to text and speech with your webcam, and voice to text for hearing partners.' },
  { to: '/scenarios', key: 'scenarios', icon: Sparkles, text: 'Ready-made ISL phrases for hospital, shopping, travel, classroom and emergency situations.' },
  { to: '/assistant', key: 'aiAssistant', icon: MessageSquare, text: 'Ask questions about ISL and get answers grounded in the built-in curriculum.' },
  { to: '/academy', key: 'academy', icon: GraduationCap, text: 'Lessons with real ISL recordings, practice and quizzes; your progress is saved.' },
  { to: '/analytics', key: 'analytics', icon: BarChart2, text: 'Charts of your practice activity, practised signs and recognition confidence.' },
  { href: '/sign-practice.html', label: 'Word Sign Practice', icon: Hand, text: 'Animated hand guides showing how to sign words the app recognises.' }
];

const pct = (v) => (v === null || v === undefined ? '—' : `${Math.round(v)}%`);

const StatCard = ({ icon: Icon, label, value, hint }) => (
  <div className="rounded-2xl bg-white/90 border border-[#9D4EDD]/15 shadow-[0_8px_24px_rgba(60,9,108,0.07)] p-4 sm:p-5 hc-surface">
    <div className="flex items-center gap-2 text-[#7B2CBF]">
      <span className="w-8 h-8 rounded-xl bg-[#F0E4FF] flex items-center justify-center"><Icon className="w-4 h-4" aria-hidden="true" /></span>
      <span className="text-[11px] font-bold uppercase tracking-wider">{label}</span>
    </div>
    <div className="mt-3 text-2xl sm:text-3xl font-black text-[#240046] hc-accent">{value}</div>
    {hint && <div className="mt-1 text-[11px] text-slate-500">{hint}</div>}
  </div>
);

const DashboardPage = () => {
  const { user } = useAuth();
  const { t } = useLanguage();
  const [summary, setSummary] = useState(undefined);      // undefined = loading, null = unavailable
  const [quizzes, setQuizzes] = useState([]);

  useEffect(() => {
    let alive = true;
    getMyProgressSummary().then(s => { if (alive) setSummary(s); });
    getMyQuizResults(5).then(r => { if (alive) setQuizzes(Array.isArray(r) ? r : []); });
    return () => { alive = false; };
  }, []);

  const firstName = user?.name?.split(' ')[0] || '';
  const loading = summary === undefined;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-6 sm:space-y-8">

      {/* Welcome / overview card (landing-page gradient and glass) */}
      <section className="relative overflow-hidden rounded-3xl sanketika-glass-bg text-white p-6 sm:p-8 shadow-[0_22px_54px_rgba(36,0,70,0.35)] border border-[#E0AAFF]/20">
        <div className="pointer-events-none absolute -top-16 -right-10 w-72 h-72 rounded-full bg-[#C77DFF]/20 blur-3xl" aria-hidden="true" />
        <div className="pointer-events-none absolute -bottom-20 left-1/3 w-72 h-72 rounded-full bg-[#9D4EDD]/20 blur-3xl" aria-hidden="true" />
        <div className="relative grid lg:grid-cols-[1fr_auto] gap-6 items-center">
          <div>
            <span className="inline-flex text-[11px] font-bold px-2.5 py-1 rounded-full bg-[#E0AAFF]/15 text-[#E0AAFF] border border-[#E0AAFF]/25">
              {t('brandSubtitle')}
            </span>
            <h2 className="mt-3 text-2xl sm:text-4xl font-black tracking-tight">
              Welcome back{firstName ? `, ${firstName}` : ''}
            </h2>
            <p className="mt-2 text-sm sm:text-base text-[#D8B4E2] max-w-2xl leading-relaxed">
              SANKETIKA is a two-way Indian Sign Language platform: it turns your signs into text and speech in English, Telugu and Hindi,
              turns speech into text for Deaf users, and helps you learn ISL.
            </p>
            <div className="mt-5 flex flex-wrap gap-2.5">
              <Link to="/hub" className="glass-btn-primary inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-bold">
                <Video className="w-4 h-4" aria-hidden="true" /> {t('liveHub')}
              </Link>
              <Link to="/academy" className="glass-btn-secondary inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-bold">
                <GraduationCap className="w-4 h-4" aria-hidden="true" /> {t('academy')}
              </Link>
              <Link to="/assistant" className="glass-btn-secondary inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-bold">
                <MessageSquare className="w-4 h-4" aria-hidden="true" /> {t('aiAssistant')}
              </Link>
            </div>
          </div>
          <div className="glass-panel-soft rounded-2xl p-5 min-w-[15rem]">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#E0AAFF]">Your learning at a glance</span>
            {loading ? (
              <div className="mt-3 flex items-center gap-2 text-sm text-[#D8B4E2]"><Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> Loading…</div>
            ) : summary ? (
              <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-3 text-sm">
                <div><dt className="text-[#D8B4E2] text-xs">Quizzes</dt><dd className="font-black text-xl">{summary.quizzes_taken}</dd></div>
                <div><dt className="text-[#D8B4E2] text-xs">Best score</dt><dd className="font-black text-xl">{pct(summary.best_quiz_percent)}</dd></div>
                <div><dt className="text-[#D8B4E2] text-xs">Signs practised</dt><dd className="font-black text-xl">{summary.distinct_signs_practised}</dd></div>
                <div><dt className="text-[#D8B4E2] text-xs">Lessons done</dt><dd className="font-black text-xl">{summary.lessons_completed}</dd></div>
              </dl>
            ) : (
              <p className="mt-3 text-sm text-[#D8B4E2]">Progress could not be loaded. Check that the backend is running.</p>
            )}
          </div>
        </div>
      </section>

      {/* Learning progress */}
      <section id="progress" className="scroll-mt-24 space-y-4" aria-labelledby="progress-title">
        <div className="flex items-end justify-between gap-3">
          <div>
            <h2 id="progress-title" className="text-lg sm:text-xl font-extrabold text-[#240046] hc-accent">Learning progress</h2>
            <p className="text-xs text-slate-500">From your saved quizzes and recognised signs.</p>
          </div>
          <Link to="/analytics" className="text-xs font-bold text-[#7B2CBF] hover:text-[#3C096C] inline-flex items-center gap-1">
            {t('analytics')} <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        </div>
        {summary === null ? (
          <div className="rounded-2xl bg-white border border-[#9D4EDD]/15 p-5 text-sm text-slate-600 hc-surface">
            Progress could not be loaded. Check that the backend is running, then reload this page.
          </div>
        ) : (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            <StatCard icon={Award} label="Quizzes taken" value={loading ? '…' : summary.quizzes_taken} hint={loading ? null : `Last score ${pct(summary.last_quiz_percent)}`} />
            <StatCard icon={Target} label="Best quiz score" value={loading ? '…' : pct(summary.best_quiz_percent)} hint="Across all saved quizzes" />
            <StatCard icon={Hand} label="Signs practised" value={loading ? '…' : summary.distinct_signs_practised} hint={loading ? null : `${summary.practice_attempts} recognised attempt${summary.practice_attempts === 1 ? '' : 's'}`} />
            <StatCard icon={BookOpenCheck} label="Lessons" value={loading ? '…' : `${summary.lessons_completed}`} hint={loading ? null : `${summary.lessons_started} started`} />
          </div>
        )}
      </section>

      {/* Recent activity */}
      <section className="grid lg:grid-cols-2 gap-4 sm:gap-6" aria-label="Recent activity">
        <div className="rounded-3xl bg-white/90 border border-[#9D4EDD]/15 shadow-[0_8px_24px_rgba(60,9,108,0.07)] p-5 sm:p-6 hc-surface">
          <h3 className="flex items-center gap-2 font-extrabold text-[#240046] hc-accent"><Clock className="w-4 h-4 text-[#9D4EDD]" aria-hidden="true" /> Recent quiz scores</h3>
          {quizzes.length ? (
            <ul className="mt-4 divide-y divide-[#9D4EDD]/10">
              {quizzes.map(q => (
                <li key={q.id} className="py-2.5 flex items-center justify-between gap-3 text-sm">
                  <span className="text-slate-600">{q.submitted_at ? new Date(q.submitted_at).toLocaleString() : 'Quiz'}</span>
                  <span className="font-bold text-[#5A189A] bg-[#F0E4FF] px-2.5 py-1 rounded-lg">{q.quiz_score}/{q.total_questions}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm text-slate-500">No saved quizzes yet. <Link to="/quizzes" className="font-bold text-[#7B2CBF] hover:underline">Take a quiz</Link></p>
          )}
        </div>
        <div className="rounded-3xl bg-white/90 border border-[#9D4EDD]/15 shadow-[0_8px_24px_rgba(60,9,108,0.07)] p-5 sm:p-6 hc-surface">
          <h3 className="flex items-center gap-2 font-extrabold text-[#240046] hc-accent"><Activity className="w-4 h-4 text-[#9D4EDD]" aria-hidden="true" /> Recently practised signs</h3>
          {summary?.recent_signs?.length ? (
            <div className="mt-4 flex flex-wrap gap-2">
              {summary.recent_signs.map(s => (
                <span key={s} className="text-xs font-bold text-[#3C096C] bg-gradient-to-br from-[#F8F2FF] to-[#F0E4FF] border border-[#E4CCFF] px-3 py-1.5 rounded-full">{s}</span>
              ))}
            </div>
          ) : (
            <p className="mt-4 text-sm text-slate-500">{loading ? 'Loading…' : <>No recognised signs saved yet. <Link to="/hub" className="font-bold text-[#7B2CBF] hover:underline">Open the Live Hub</Link></>}</p>
          )}
        </div>
      </section>

      {/* Platform modules */}
      <section className="space-y-4" aria-labelledby="modules-title">
        <h2 id="modules-title" className="text-lg sm:text-xl font-extrabold text-[#240046] hc-accent flex items-center gap-2"><Layers className="w-5 h-5 text-[#9D4EDD]" aria-hidden="true" /> Platform modules</h2>
        <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {MODULES.map(m => {
            const Icon = m.icon;
            const title = m.key ? t(m.key) : m.label;
            const body = (
              <>
                <span className="w-11 h-11 rounded-2xl bg-gradient-to-br from-[#3C096C] to-[#9D4EDD] text-white flex items-center justify-center shadow-[0_8px_18px_rgba(60,9,108,0.25)]">
                  <Icon className="w-5 h-5" aria-hidden="true" />
                </span>
                <span className="mt-4 block font-extrabold text-[#240046] hc-accent">{title}</span>
                <span className="mt-1 block text-sm text-slate-600 leading-relaxed">{m.text}</span>
                <span className="mt-4 inline-flex items-center gap-1 text-xs font-bold text-[#7B2CBF] group-hover:gap-2 transition-all">
                  Open <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </>
            );
            const cls = 'group block rounded-3xl bg-white/90 border border-[#9D4EDD]/15 p-5 sm:p-6 shadow-[0_8px_24px_rgba(60,9,108,0.07)] hover:shadow-[0_14px_32px_rgba(60,9,108,0.14)] hover:-translate-y-0.5 hover:border-[#9D4EDD]/35 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#9D4EDD] hc-surface';
            return m.href ? (
              <a key={m.href} href={m.href} target="_blank" rel="noreferrer" className={cls}>{body}</a>
            ) : (
              <Link key={m.to} to={m.to} className={cls}>{body}</Link>
            );
          })}
        </div>
      </section>
    </div>
  );
};

export default DashboardPage;
