import React, { useCallback, useEffect, useState } from 'react';
import { deleteTeachWord, getTeachStatus, resetTeachModel, startTeachTraining } from '../services/api';

// Words the model recognises most reliably on held-out INCLUDE clips (see /sign-practice.html); shown first in the list.
const PRACTICE_WORDS = ['Pant', 'Bedroom', 'cool', 'Medicine', 'tall', 'Location', 'healthy', 'wet', 'Truck', 'Spring', 'Hospital', 'Student', 'Job', 'Energy', 'Clock', 'University', 'Patient', 'Son', 'sick', 'Computer', 'Telephone'];

/**
 * Teach mode for the word model. While "teaching" is on, every finished sign (hands up -> sign -> hands down) is saved on this computer as a
 * sample of the chosen word instead of being recognised. "Train" fine-tunes the word model on those samples; the newest sample of each word is
 * held out and the result before/after is shown.
 * Props: teachWord (string|null), onTeachWordChange(word|null), refreshKey (changes after each saved sample), recognitionActive (bool),
 * handsVisible (bool: a hand is in the camera view now), note ({ok, text} | null: the server's answer to the last finished sign).
 */
export default function TeachPanel({ teachWord, onTeachWordChange, refreshKey, recognitionActive, handsVisible, note }) {
  const [status, setStatus] = useState(null);
  const [word, setWord] = useState('Telephone');
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    const s = await getTeachStatus();
    if (s?.error) { setError(s.error); return; }
    setError(null);
    setStatus(s);
  }, []);

  useEffect(() => { refresh(); }, [refresh, refreshKey]);

  // Poll while a training job runs.
  useEffect(() => {
    if (status?.job?.state !== 'running') return undefined;
    const id = setInterval(refresh, 1500);
    return () => clearInterval(id);
  }, [status?.job?.state, refresh]);

  const vocab = status?.vocabulary || [];
  const ordered = [...PRACTICE_WORDS.filter(w => vocab.includes(w)), ...vocab.filter(w => !PRACTICE_WORDS.includes(w)).sort((a, b) => a.localeCompare(b))];
  const samples = status?.samples || {};
  const minN = status?.min_samples_per_word ?? 3;
  const ready = Object.entries(samples).filter(([, n]) => n >= minN);
  const running = status?.job?.state === 'running';
  const pm = status?.personal_model;

  const toggleTeach = () => onTeachWordChange(teachWord ? null : word);
  const train = async () => { onTeachWordChange(null); const s = await startTeachTraining(); if (s?.error) setError(s.error); else setStatus(s); };
  const reset = async () => { const s = await resetTeachModel(); if (s?.error) setError(s.error); else setStatus(s); };
  const remove = async (w) => { const s = await deleteTeachWord(w); if (s?.error) setError(s.error); else setStatus(s); };

  return (
    <div className="mt-4 p-4 rounded-2xl bg-indigo-50 border border-indigo-200 space-y-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold text-indigo-900 uppercase tracking-wider">Teach the app your signing</span>
        <a href="/sign-practice.html" target="_blank" rel="noreferrer" className="text-xs font-bold text-indigo-700 underline">How to sign each word ↗</a>
      </div>
      <p className="text-xs text-indigo-900/80 leading-relaxed">
        Pick a word and press <b>Start teaching</b> (the camera starts by itself). Raise your hand, <b>do the sign with its movement</b>,
        then <b>drop your hands below the bottom of the camera view</b> - only then is the sign saved. A pose held still is not saved.
        Repeat 5 times, then press <b>Train</b>. Samples stay on this computer (hand points only, no video).
      </p>

      <div className="flex flex-wrap items-center gap-2">
        <select value={teachWord || word} disabled={Boolean(teachWord)} onChange={e => setWord(e.target.value)}
                className="px-2 py-1.5 rounded-lg border border-indigo-200 bg-white text-sm" aria-label="Word to teach">
          {ordered.map(w => <option key={w} value={w}>{w}{samples[w] ? ` (${samples[w]})` : ''}</option>)}
        </select>
        <button onClick={toggleTeach} disabled={running || !vocab.length}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition ${teachWord ? 'bg-rose-600 hover:bg-rose-700 text-white' : 'bg-indigo-600 hover:bg-indigo-700 text-white'} disabled:opacity-40`}>
          {teachWord ? `Stop teaching '${teachWord}'` : `Start teaching '${word}'`}
        </button>
        <button onClick={train} disabled={running || !ready.length}
                className="px-3 py-1.5 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-40 transition">
          {running ? 'Training…' : `Train on my samples${ready.length ? ` (${ready.length} word${ready.length > 1 ? 's' : ''})` : ''}`}
        </button>
        {status?.using_personal_model && (
          <button onClick={reset} disabled={running} className="px-3 py-1.5 rounded-lg text-xs font-bold bg-white border border-slate-300 text-slate-700 hover:bg-slate-100 disabled:opacity-40">
            Use original model
          </button>
        )}
      </div>

      {teachWord && (
        <div className="text-xs font-bold text-rose-700">
          Teaching mode is ON: signs are saved as '{teachWord}', not recognised. {recognitionActive ? '' : 'Press Start Recognition first.'}
          {recognitionActive && (
            <div className={`mt-1 ${handsVisible ? 'text-amber-700' : 'text-slate-600'}`}>
              {handsVisible ? 'Hand seen - recording. Finish the sign, then drop your hands out of view to save it.' : 'No hand in view - raise your hand and sign.'}
            </div>
          )}
          {note && <div className={`mt-1 ${note.ok ? 'text-emerald-700' : 'text-rose-700'}`}>Last sign: {note.text}</div>}
        </div>
      )}

      {Object.keys(samples).length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(samples).sort().map(([w, n]) => (
            <span key={w} className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs border ${n >= minN ? 'bg-white border-emerald-300 text-emerald-800' : 'bg-white border-amber-300 text-amber-800'}`}>
              {w}: {n}{n < minN ? ` (need ${minN})` : ''}
              <button onClick={() => remove(w)} disabled={running} title={`Delete my samples of ${w}`} className="text-slate-400 hover:text-rose-600 font-bold">×</button>
            </span>
          ))}
        </div>
      )}

      {status?.job?.state && status.job.state !== 'idle' && (
        <div className={`text-xs ${status.job.state === 'error' ? 'text-rose-700' : 'text-indigo-900'}`}>
          {status.job.message}
          {running && <div className="h-1.5 bg-indigo-100 rounded mt-1 overflow-hidden"><i className="block h-full bg-indigo-600" style={{ width: `${Math.round((status.job.progress || 0) * 100)}%` }} /></div>}
        </div>
      )}

      {pm && (
        <div className="text-xs text-slate-700 bg-white rounded-xl border border-indigo-100 p-2.5 space-y-1">
          <div><b>{status.using_personal_model ? 'Using your personal model' : 'Personal model saved (not in use)'}</b> · trained {pm.trained_at} on {pm.samples_used} samples of {pm.words?.length} word(s)</div>
          <div>Your held-back samples (never trained on): <b>{pm.held_out_correct_before}/{pm.held_out}</b> right before → <b>{pm.held_out_correct_after}/{pm.held_out}</b> after</div>
          {pm.include_val_accuracy_before != null && (
            <div>Other words (INCLUDE validation): {Math.round(pm.include_val_accuracy_before * 100)}% → {Math.round(pm.include_val_accuracy_after * 100)}%</div>
          )}
        </div>
      )}
      {error && <div className="text-xs text-rose-700">{error}</div>}
    </div>
  );
}
