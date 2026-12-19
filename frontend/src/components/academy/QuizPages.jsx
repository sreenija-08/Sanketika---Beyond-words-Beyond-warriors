import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { Award, RefreshCw, History, ArrowRight, Check, X, Minus, AlertTriangle } from 'lucide-react';
import { academyApi, newAttemptId } from '../../services/academyApi';
import { useAcademy } from './AcademyContext';
import QuestionCard from './QuestionCard';
import { AcademyPage, Loading, ErrorBox, ProgressBar, card, btnPrimary, btnSecondary, formatDateTime } from './academyUi';

export function QuizzesHome() {
  const { catalog, error, reload } = useAcademy();
  const [attempts, setAttempts] = useState(null);
  const [attemptsError, setAttemptsError] = useState(null);
  useEffect(() => { academyApi.attempts().then(setAttempts).catch(e => setAttemptsError(e.message)); }, []);
  const crumbs = [{ label: 'Quizzes' }];
  if (error) return <AcademyPage crumbs={crumbs} title="Quizzes"><ErrorBox message={error} onRetry={reload} /></AcademyPage>;
  if (!catalog) return <AcademyPage crumbs={crumbs} title="Quizzes"><Loading /></AcademyPage>;
  return (
    <AcademyPage crumbs={crumbs} title="Quizzes"
                 subtitle="Scored multiple-choice quizzes built only from sourced lesson content. Answers are shown after you submit. Every attempt is saved to My Progress.">
      {attemptsError && <ErrorBox message={`Your past attempts could not be loaded: ${attemptsError}`} />}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {catalog.quizzes.map(q => {
          const mine = (attempts || []).filter(a => a.quiz_key === q.key);
          const best = mine.length ? Math.max(...mine.map(a => a.percent)) : null;
          return (
            <div key={q.key} className={`${card} p-5 flex flex-col gap-3`} data-quiz-card={q.key}>
              <div className="flex items-start justify-between gap-2">
                <h2 className="text-lg font-bold text-white">{q.title}</h2>
                <span className="text-[11px] font-bold text-slate-500 whitespace-nowrap">{q.question_count} questions</span>
              </div>
              <p className="text-sm text-slate-400">{q.summary}</p>
              <div className="text-xs text-slate-400 mt-auto">
                {attempts === null ? '…' : mine.length ? <>Attempts: <b className="text-slate-200">{mine.length}</b> · Best: <b className="text-lime-300">{best}%</b> · Latest: <b className="text-slate-200">{mine[0].percent}%</b></> : 'Not attempted yet'}
              </div>
              <Link to={`/quizzes/${q.key}`} className={btnPrimary}>{mine.length ? 'Take again' : 'Start quiz'} <ArrowRight className="w-4 h-4" aria-hidden="true" /></Link>
            </div>
          );
        })}
      </div>
      <p className="text-xs text-slate-500">Want answers straight away instead? Use <Link to="/academy/practice" className="text-lime-300 underline">Practice</Link> (not scored or saved).</p>
    </AcademyPage>
  );
}

function Review({ result }) {
  return (
    <ol className="space-y-3" aria-label="Answer review">
      {result.answers.map((a, k) => (
        <li key={k} className={`${card} p-4 space-y-3`} data-review={a.is_correct ? 'correct' : 'incorrect'}>
          {a.options ? (
            <QuestionCard question={{ ...a, options: a.options }} number={k + 1} total={result.total} selected={a.selected_index}
                          reveal correctIndex={a.correct_index} disabled />
          ) : (
            <p className="text-sm text-white font-semibold">{k + 1}. {a.prompt}</p>
          )}
          <p className="text-sm flex items-center gap-1.5">
            {a.is_correct ? <><Check className="w-4 h-4 text-lime-300" aria-hidden="true" /><span className="text-lime-300 font-bold">Correct:</span> <span className="text-slate-200">{a.correct_option}</span></>
              : a.selected_option == null ? <><Minus className="w-4 h-4 text-amber-300" aria-hidden="true" /><span className="text-amber-300 font-bold">Not answered.</span> <span className="text-slate-200">Correct answer: {a.correct_option}</span></>
              : <><X className="w-4 h-4 text-rose-300" aria-hidden="true" /><span className="text-rose-300 font-bold">Incorrect:</span> <span className="text-slate-200">you chose {a.selected_option}; correct answer: {a.correct_option}</span></>}
          </p>
        </li>
      ))}
    </ol>
  );
}

function ResultSummary({ result, quizTitle, onRetry }) {
  return (
    <div className={`${card} p-6 space-y-4`} data-testid="quiz-result">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <span className="w-14 h-14 rounded-2xl bg-lime-400/15 border border-lime-400/30 flex items-center justify-center"><Award className="w-7 h-7 text-lime-300" aria-hidden="true" /></span>
          <div>
            <p className="text-sm text-slate-400">{quizTitle}</p>
            <p className="text-3xl font-black text-white" data-testid="quiz-score">{result.correct} / {result.total} <span className="text-lime-300">({result.percent}%)</span></p>
            <p className="text-xs text-slate-400">{result.correct} correct · {result.incorrect} incorrect · saved {formatDateTime(result.submitted_at)}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={btnPrimary} onClick={onRetry}><RefreshCw className="w-4 h-4" aria-hidden="true" /> Retry quiz</button>
          <Link to="/progress" className={btnSecondary}><History className="w-4 h-4" aria-hidden="true" /> My Progress</Link>
        </div>
      </div>
      <ProgressBar value={result.percent} label="Score" />
      {result.duplicate && <p className="text-xs text-slate-400">This attempt had already been saved, so it was not saved a second time.</p>}
    </div>
  );
}

export function QuizRunner() {
  const { quizKey } = useParams();
  const { catalog } = useAcademy();
  const meta = catalog?.quizzes.find(q => q.key === quizKey);
  const [quiz, setQuiz] = useState(null);
  const [error, setError] = useState(null);
  const [i, setI] = useState(0);
  const [answers, setAnswers] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [confirm, setConfirm] = useState(false);
  const [result, setResult] = useState(null);
  const attempt = useRef(null);
  const sending = useRef(false);            // set synchronously, so a fast double-click cannot send twice

  const start = useCallback(async () => {
    setQuiz(null); setError(null); setResult(null); setI(0); setSubmitError(null); setConfirm(false);
    try {
      const q = await academyApi.startQuiz(quizKey);
      attempt.current = { id: newAttemptId(), startedAt: new Date().toISOString() };
      setAnswers(Array(q.questions.length).fill(null));
      setQuiz(q);
    } catch (e) { setError(e.message); }
  }, [quizKey]);
  useEffect(() => { start(); }, [start]);

  const submit = async () => {
    if (sending.current) return;               // a second click while saving does nothing; the server also de-duplicates
    sending.current = true;
    setSubmitting(true); setSubmitError(null);
    try {
      const res = await academyApi.submitQuiz(quizKey, { seed: quiz.seed, version: quiz.version, attempt_uuid: attempt.current.id, answers, started_at: attempt.current.startedAt });
      setResult(res);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (e) {
      setSubmitError(e.status === 409 ? `${e.message}` : `Your answers were not saved: ${e.message}. Your answers are kept; press Submit again.`);
    } finally { sending.current = false; setSubmitting(false); setConfirm(false); }
  };

  if (catalog && !meta) return <Navigate to="/quizzes" replace />;
  const title = meta?.title || 'Quiz';
  const crumbs = [{ label: 'Quizzes', to: '/quizzes' }, { label: title }];
  const page = (children) => <AcademyPage crumbs={crumbs} back={{ to: '/quizzes', label: 'All quizzes' }} title={title} subtitle={meta?.summary}>{children}</AcademyPage>;

  if (error) return page(<ErrorBox message={error} onRetry={start} />);
  if (!quiz) return page(<Loading text="Preparing your quiz…" />);
  if (result) return page(<><ResultSummary result={result} quizTitle={title} onRetry={start} /><h2 className="text-lg font-bold text-white">Review</h2><Review result={result} /></>);

  const qs = quiz.questions;
  const answered = answers.filter(a => a !== null).length;
  const unanswered = qs.length - answered;
  return page(
    <div className="space-y-4">
      <div className="space-y-2">
        <div className="flex justify-between text-sm text-slate-400"><span>Question {i + 1} of {qs.length}</span><span>{answered} answered</span></div>
        <ProgressBar value={(100 * answered) / qs.length} label="Questions answered" />
        <div className="flex flex-wrap gap-1.5" aria-label="Jump to question">
          {qs.map((_, k) => (
            <button key={k} type="button" onClick={() => setI(k)} aria-label={`Question ${k + 1}${answers[k] !== null ? ', answered' : ''}`}
                    className={`w-8 h-8 rounded-lg text-xs font-bold border ${k === i ? 'border-lime-300 text-white bg-white/10' : answers[k] !== null ? 'border-lime-400/40 bg-lime-400/15 text-lime-200' : 'border-white/15 text-slate-400'}`}>{k + 1}</button>
          ))}
        </div>
      </div>
      <div className={`${card} p-5`}>
        <QuestionCard question={qs[i]} number={i + 1} total={qs.length} selected={answers[i]} onSelect={(o) => setAnswers(a => a.map((v, k) => (k === i ? o : v)))} />
      </div>
      {submitError && <ErrorBox message={submitError} onRetry={submitError.includes('content changed') ? start : undefined} />}
      {confirm && unanswered > 0 && (
        <div className="rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm text-amber-200 flex flex-col sm:flex-row sm:items-center gap-3 justify-between" role="alertdialog" aria-label="Unanswered questions">
          <span className="flex items-center gap-2"><AlertTriangle className="w-4 h-4" aria-hidden="true" /> {unanswered} question{unanswered === 1 ? ' is' : 's are'} unanswered and will count as incorrect.</span>
          <span className="flex gap-2">
            <button type="button" className={btnSecondary} onClick={() => setConfirm(false)}>Keep answering</button>
            <button type="button" className={btnPrimary} onClick={submit} disabled={submitting}>{submitting ? 'Saving…' : 'Submit anyway'}</button>
          </span>
        </div>
      )}
      <div className="flex justify-between gap-2">
        <button type="button" className={btnSecondary} disabled={i === 0} onClick={() => setI(i - 1)}>Previous</button>
        <div className="flex gap-2">
          {i < qs.length - 1 && <button type="button" className={btnSecondary} onClick={() => setI(i + 1)}>Next</button>}
          <button type="button" className={btnPrimary} disabled={submitting} data-testid="submit-quiz"
                  onClick={() => (unanswered > 0 && !confirm ? setConfirm(true) : submit())}>
            {submitting ? 'Saving…' : 'Submit Quiz'}
          </button>
        </div>
      </div>
    </div>
  );
}
