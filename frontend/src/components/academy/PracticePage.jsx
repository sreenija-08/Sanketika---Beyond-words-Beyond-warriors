import React, { useCallback, useEffect, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Camera, CaseSensitive, Hash, BookOpen, MessagesSquare, Shuffle, Network, ArrowRight, RefreshCw } from 'lucide-react';
import { academyApi } from '../../services/academyApi';
import { getMyPracticeAttempts } from '../../services/api';
import QuestionCard from './QuestionCard';
import { AcademyPage, Loading, ErrorBox, card, btnPrimary, btnSecondary, formatDateTime } from './academyUi';

const KINDS = [
  { key: 'alphabet', title: 'Alphabet practice', text: 'Name the letter in photos of ISLAN signers.', Icon: CaseSensitive },
  { key: 'numbers', title: 'Number practice', text: 'Name the number in photos of ISLAN signers.', Icon: Hash },
  { key: 'vocabulary', title: 'Vocabulary practice', text: 'Name the word from real INCLUDE / ISL60 hand movement.', Icon: BookOpen },
  { key: 'phrases', title: 'Phrase practice', text: 'Name the sentence in ISL-CSLTR / ISLVT videos.', Icon: MessagesSquare },
  { key: 'grammar', title: 'Grammar practice', text: 'Questions on the sourced grammar lessons.', Icon: Network },
  { key: 'mixed', title: 'Mixed practice', text: 'A mix of every module.', Icon: Shuffle }
];

export function PracticeHome() {
  const [attempts, setAttempts] = useState(null);
  useEffect(() => { getMyPracticeAttempts(10).then(setAttempts); }, []);
  return (
    <AcademyPage crumbs={[{ label: 'ISL Academy', to: '/academy' }, { label: 'Practice' }]} back={{ to: '/academy', label: 'All modules' }}
                 title="Practice" subtitle="Self-check exercises show the answer straight away and are not saved. Scored, saved tests are in Quizzes.">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {KINDS.map(k => (
          <Link key={k.key} to={`/academy/practice/${k.key}`} className={`${card} p-5 hover:border-lime-400/50 transition space-y-2`} data-practice={k.key}>
            <k.Icon className="w-5 h-5 text-lime-300" aria-hidden="true" />
            <h2 className="font-bold text-white">{k.title}</h2>
            <p className="text-sm text-slate-400">{k.text}</p>
            <span className="text-[11px] font-bold uppercase tracking-wide text-amber-300">Self-check exercise · no camera, no model</span>
          </Link>
        ))}
      </div>

      <section className={`${card} p-5 space-y-3`} aria-labelledby="camera-practice">
        <h2 id="camera-practice" className="font-bold text-white flex items-center gap-2"><Camera className="w-5 h-5 text-lime-300" aria-hidden="true" /> Camera practice (real model predictions)</h2>
        <p className="text-sm text-slate-400">
          In the Live Communication Hub the recognition models watch your camera: the alphabet model (letters and numbers 1–10, trained on ISLAN photos)
          and the word model (313 words, trained on INCLUDE and ISL60). What it shows is an actual model prediction with its confidence, not a simulation.
          Each recognised sign is saved to your progress when you are signed in.
        </p>
        <div className="flex flex-wrap gap-2">
          <Link to="/hub" className={btnPrimary}>Open the Live Hub <ArrowRight className="w-4 h-4" aria-hidden="true" /></Link>
          <a href="/sign-practice.html" target="_blank" rel="noreferrer" className={btnSecondary}>Word practice guide</a>
        </div>
        <div>
          <h3 className="text-xs font-bold uppercase tracking-wide text-slate-400 mb-2">Your recent model predictions</h3>
          {attempts === null ? <Loading text="Loading…" /> : attempts.length === 0 ? (
            <p className="text-sm text-slate-500" data-empty-state>No camera practice yet. Recognised signs from the Live Hub will appear here.</p>
          ) : (
            <ul className="divide-y divide-white/5 text-sm">
              {attempts.map(a => (
                <li key={a.id} className="py-1.5 flex justify-between gap-3">
                  <span className="text-slate-200">{a.sign_name}</span>
                  <span className="text-slate-400">{Math.round(a.confidence_score * 100)}% confidence · {formatDateTime(a.attempt_date + (a.attempt_date?.endsWith('Z') ? '' : 'Z'))}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
    </AcademyPage>
  );
}

export function PracticeRunner() {
  const { kind } = useParams();
  const meta = KINDS.find(k => k.key === kind);
  const [set, setSet] = useState(null);
  const [error, setError] = useState(null);
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState({});

  const load = useCallback(async () => {
    setSet(null); setError(null); setI(0); setAnswers({});
    try { setSet(await academyApi.practice(kind)); } catch (e) { setError(e.message); }
  }, [kind]);
  useEffect(() => { if (meta) load(); }, [load, meta]);

  if (!meta) return <Navigate to="/academy/practice" replace />;
  const crumbs = [{ label: 'ISL Academy', to: '/academy' }, { label: 'Practice', to: '/academy/practice' }, { label: meta.title }];
  const page = (children) => (
    <AcademyPage crumbs={crumbs} back={{ to: '/academy/practice', label: 'All practice' }} title={meta.title}
                 subtitle="Self-check exercise: the answer is shown as soon as you choose. Not scored by a model and not saved.">{children}</AcademyPage>
  );
  if (error) return page(<ErrorBox message={error} onRetry={load} />);
  if (!set) return page(<Loading text="Preparing exercises…" />);

  const qs = set.questions;
  const q = qs[i];
  const right = Object.entries(answers).filter(([k, v]) => qs[k].answer_index === v).length;
  const answered = Object.keys(answers).length;
  return page(
    <div className="space-y-4">
      <div className="flex justify-between text-sm text-slate-400">
        <span>{answered} of {qs.length} answered</span>
        <span className="font-bold text-lime-300">{right} right</span>
      </div>
      <div className={`${card} p-5`}>
        <QuestionCard question={q} number={i + 1} total={qs.length} selected={answers[i]} reveal={answers[i] !== undefined}
                      correctIndex={q.answer_index} disabled={answers[i] !== undefined} onSelect={(o) => setAnswers(a => ({ ...a, [i]: o }))} />
      </div>
      <div className="flex justify-between gap-2">
        <button type="button" className={btnSecondary} disabled={i === 0} onClick={() => setI(i - 1)}>Previous</button>
        {i < qs.length - 1
          ? <button type="button" className={btnPrimary} onClick={() => setI(i + 1)}>Next</button>
          : <button type="button" className={btnPrimary} onClick={load}><RefreshCw className="w-4 h-4" aria-hidden="true" /> New set</button>}
      </div>
    </div>
  );
}
