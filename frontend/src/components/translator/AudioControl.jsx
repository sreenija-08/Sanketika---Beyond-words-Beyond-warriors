import React from 'react';
import { Volume2, Loader2, Pause, Play, RotateCcw, Square, AlertTriangle } from 'lucide-react';
import { getPlayer, usePlayerState } from '../../services/translatorPlayer';
import { RATES } from '../../services/ttsPlayer';
import { langName } from '../../services/translatorApi';

/** What the main button says and does in each state. Every state has its own icon and words: never one ambiguous
 * speaker/mute icon. */
const LOOK = {
  idle: { label: 'Listen', Icon: Volume2, hint: (l) => `Listen to the ${l} translation` },
  loading: { label: 'Preparing audio', Icon: Loader2, spin: true, hint: (l) => `Preparing the ${l} audio…` },
  playing: { label: 'Playing', wave: true, hint: () => 'Playing. Click to pause.' },
  paused: { label: 'Resume', Icon: Play, hint: () => 'Paused. Click to continue.' },
  ended: { label: 'Listen again', Icon: RotateCcw, hint: () => 'Play again from the beginning' },
  stopped: { label: 'Listen again', Icon: RotateCcw, hint: () => 'Play again from the beginning' },
  error: { label: 'Retry', Icon: AlertTriangle, hint: () => 'Try reading aloud again' },
};

function Wave() {
  return <span className="tts-wave" aria-hidden="true"><span /><span /><span /><span /></span>;
}

/**
 * Read-aloud control for one translation.
 * id: unique per translation (several controls share the one player; only the active one shows its state).
 * compact: smaller layout for history rows and conversation bubbles.
 */
export default function AudioControl({ id, text, lang, compact = false }) {
  const player = getPlayer();
  const st = usePlayerState();
  const mine = st.key === id;
  const status = mine ? st.status : 'idle';
  const look = LOOK[status] || LOOK.idle;
  const name = langName(lang);
  const active = status === 'loading' || status === 'playing' || status === 'paused';

  const onMain = () => {
    if (status === 'loading') return;                      // already preparing: a second click must not cancel or repeat it
    if (status === 'playing') { player.pause(); return; }
    if (status === 'paused') { player.resume(); return; }
    player.play(id, text, lang);                           // idle / ended / stopped / error: from the beginning
  };

  const base = compact
    ? 'inline-flex items-center gap-1.5 h-8 px-2.5 rounded-lg text-xs font-bold'
    : 'inline-flex items-center gap-2 h-9 px-3 rounded-xl text-sm font-bold';
  const tone = status === 'error'
    ? 'bg-rose-50 text-rose-800 border border-rose-200 hover:bg-rose-100'
    : status === 'playing'
      ? 'bg-[#3C096C] text-white hover:bg-[#240046] hc-btn-primary'
      : 'bg-[#F0E4FF] text-[#3C096C] hover:bg-[#E4CCFF]';
  const small = compact ? 'w-8 h-8 rounded-lg' : 'w-9 h-9 rounded-xl';

  return (
    <div className="inline-flex flex-wrap items-center gap-1 min-w-0" data-testid={`audio-${id}`}>
      <button type="button" onClick={onMain} aria-busy={status === 'loading'} disabled={!text}
        aria-label={`${look.label}: ${name} translation`} title={look.hint(name)}
        className={`${base} ${tone} disabled:opacity-50 disabled:cursor-not-allowed`} data-state={status} data-testid={`audio-main-${id}`}>
        {look.wave ? <Wave /> : <look.Icon className={`w-4 h-4 ${look.spin ? 'animate-spin' : ''}`} aria-hidden="true" />}
        <span>{look.label}</span>
      </button>
      {active && (
        <button type="button" onClick={() => player.stop()} className={`inline-flex items-center justify-center ${small} text-[#5A189A] hover:bg-[#F0E4FF]`}
          aria-label="Stop reading aloud" title="Stop" data-testid={`audio-stop-${id}`}>
          <Square className="w-3.5 h-3.5" aria-hidden="true" />
        </button>
      )}
      {status === 'playing' && (
        <button type="button" onClick={() => player.pause()} className="sr-only focus:not-sr-only" aria-label="Pause">
          <Pause className="w-4 h-4" aria-hidden="true" />
        </button>
      )}
      {(active || (!compact && mine)) && (
        <label className="inline-flex items-center" title="Reading speed">
          <span className="sr-only">Reading speed</span>
          <select value={st.rate ?? 1} onChange={(e) => player.setRate(Number(e.target.value))}
            className="h-8 rounded-lg border border-[#9D4EDD]/25 bg-white px-1.5 text-xs font-bold text-[#3C096C] focus:outline-none focus:ring-2 focus:ring-[#9D4EDD] hc-surface"
            data-testid={`audio-rate-${id}`}>
            {RATES.map(r => <option key={r} value={r}>{r}×</option>)}
          </select>
        </label>
      )}
      <span className="sr-only" aria-live="polite">{mine ? (status === 'error' ? st.error : look.label) : ''}</span>
      {mine && status === 'error' && st.error && (
        <span role="alert" className="basis-full text-[11px] text-rose-700 [overflow-wrap:anywhere]" data-testid={`audio-error-${id}`}>{st.error}</span>
      )}
      {mine && status !== 'error' && st.notice && (
        <span className="basis-full text-[11px] text-slate-500 [overflow-wrap:anywhere]">{st.notice}</span>
      )}
    </div>
  );
}
