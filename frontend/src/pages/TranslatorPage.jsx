import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Languages, ArrowLeftRight, Mic, Square, Loader2, Copy, Check, Trash2, History, Send,
  MessagesSquare, Type, AlertTriangle, Info, RefreshCw, Plus, X
} from 'lucide-react';
import { TR_LANGUAGES, langName, translatorApi, newConversationId, copyText, voiceFor } from '../services/translatorApi';
import { getPlayer, setServerLanguages } from '../services/translatorPlayer';
import AudioControl from '../components/translator/AudioControl';
import { speechRouting, speechBadge } from '../services/speechRouting';

const cardCls = 'min-w-0 rounded-3xl border border-[#9D4EDD]/15 shadow-[0_14px_36px_rgba(60,9,108,0.08)] bg-white hc-surface';
const btnPrimary = 'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#3C096C] text-white text-sm font-bold hover:bg-[#240046] disabled:opacity-50 disabled:cursor-not-allowed hc-btn-primary';
const btnSoft = 'inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-[#F0E4FF] text-[#3C096C] text-sm font-bold hover:bg-[#E4CCFF] disabled:opacity-50 disabled:cursor-not-allowed';
const iconBtn = 'inline-flex items-center justify-center w-9 h-9 rounded-xl text-[#5A189A] hover:bg-[#F0E4FF] disabled:opacity-40 disabled:cursor-not-allowed';
const selectCls = 'w-full rounded-xl border border-[#9D4EDD]/25 bg-white px-3 py-2.5 text-sm font-semibold text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#9D4EDD] hc-surface';
const MAX_TEXT = 2000;
const MAX_RECORD_SECONDS = 60;
const fmtTime = (iso) => (iso ? new Date(iso.endsWith('Z') ? iso : `${iso}Z`).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '');

function Notice({ kind = 'error', children, onClose }) {
  const tone = kind === 'info' ? 'bg-[#F7F0FF] border-[#9D4EDD]/25 text-[#3C096C]' : kind === 'warning' ? 'bg-amber-50 border-amber-200 text-amber-900' : 'bg-rose-50 border-rose-200 text-rose-900';
  const Icon = kind === 'info' ? Info : AlertTriangle;
  return (
    <div role={kind === 'error' ? 'alert' : 'status'} className={`rounded-2xl px-4 py-3 text-sm flex items-start gap-2.5 border ${tone}`}>
      <Icon className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
      <span className="flex-1 min-w-0 [overflow-wrap:anywhere]">{children}</span>
      {onClose && <button type="button" onClick={onClose} className="opacity-60 hover:opacity-100" aria-label="Dismiss message"><X className="w-4 h-4" /></button>}
    </div>
  );
}

function LangSelect({ id, label, value, onChange, allowAuto = false, disabled }) {
  return (
    <label htmlFor={id} className="block min-w-0">
      <span className="block text-[11px] font-bold uppercase tracking-wide text-slate-500 mb-1">{label}</span>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)} disabled={disabled} className={selectCls}>
        {allowAuto && <option value="auto">Detect language</option>}
        {TR_LANGUAGES.map(l => <option key={l.code} value={l.code}>{l.label} — {l.native}</option>)}
      </select>
    </label>
  );
}

// ------------------------------------------------------------------ voices (text-to-speech)

/** The device's voices. Browsers fill the list late (Chrome fires voiceschanged, Safari and some Android builds do
 * not, Edge adds its online voices after a while), so it is read now, on every voiceschanged, and polled for a few
 * seconds. `ready` turns true once a list arrived or the wait is over, so "no voice" is never claimed too early. */
function useVoices() {
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window;
  const [state, setState] = useState({ voices: [], ready: !supported });
  useEffect(() => {
    if (!supported) return undefined;
    const synth = window.speechSynthesis;
    let timer = null;
    let alive = true;
    const startedAt = Date.now();
    let lastCount = -1;
    let stable = 0;
    const read = () => {
      const list = synth.getVoices() || [];
      if (alive) setState(s => ({ voices: list, ready: s.ready || list.length > 0 }));
      return list.length;
    };
    const poll = () => {
      const n = read();
      stable = n === lastCount ? stable + 1 : 0;
      lastCount = n;
      if ((n > 0 && stable >= 3) || Date.now() - startedAt > 5000) {
        if (alive) setState(s => ({ ...s, ready: true }));
        return;
      }
      timer = setTimeout(poll, 250);
    };
    poll();
    const onChange = () => read();
    synth.addEventListener?.('voiceschanged', onChange);
    const previous = synth.onvoiceschanged;
    if (!synth.addEventListener) synth.onvoiceschanged = onChange;
    return () => {
      alive = false;
      clearTimeout(timer);
      synth.removeEventListener?.('voiceschanged', onChange);
      if (!synth.addEventListener) synth.onvoiceschanged = previous;
    };
  }, [supported]);
  return state;
}

/** One recording-or-typing run at a time. Starting a new one cancels the old one's requests, and a run that is no
 * longer the latest never shows its result or starts audio. */
function useRun() {
  const ref = useRef({ id: 0, ctl: null });
  const begin = useCallback(() => {
    ref.current.ctl?.abort();
    const ctl = new AbortController();
    const id = ref.current.id + 1;
    ref.current = { id, ctl };
    return { id, signal: ctl.signal, live: () => ref.current.id === id };
  }, []);
  const cancel = useCallback(() => { ref.current.ctl?.abort(); ref.current = { id: ref.current.id + 1, ctl: null }; }, []);
  useEffect(() => () => ref.current.ctl?.abort(), []);
  return { begin, cancel };
}

const secs = (ms) => `${(ms / 1000).toFixed(1)} s`;

function SpeechNote({ caps, lang, compact = false }) {
  const r = speechRouting(caps?.speech_recognition, lang);
  if (!r) return null;
  return (
    <p className={`${compact ? 'text-[10px]' : 'text-[11px]'} ${r.missing ? 'text-amber-800' : 'text-slate-500'} [overflow-wrap:anywhere]`} data-testid="speech-note">
      {r.missing || r.text}
    </p>
  );
}

// ------------------------------------------------------------------ microphone

function pickMime() {
  if (typeof window.MediaRecorder?.isTypeSupported !== 'function') return '';
  return ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'].find(t => window.MediaRecorder.isTypeSupported(t)) || '';
}

function useRecorder() {
  const [owner, setOwner] = useState(null);       // which button is recording
  const [seconds, setSeconds] = useState(0);
  const rec = useRef(null);
  const resolver = useRef(null);
  const timer = useRef(null);

  const micProblem = !window.isSecureContext
    ? 'The browser allows the microphone only on https:// or localhost addresses. Type the message here, or open SANKETIKA on localhost (or over https) to speak.'
    : (!navigator.mediaDevices?.getUserMedia || typeof window.MediaRecorder === 'undefined')
      ? 'This browser cannot record audio. Type the message instead.' : null;

  const stop = useCallback(() => { if (rec.current && rec.current.state !== 'inactive') rec.current.stop(); }, []);

  /** Starts recording; the returned promise resolves with the audio Blob after stop() (or the time limit). */
  const start = useCallback(async (who) => {
    if (rec.current || micProblem) throw new Error(micProblem || 'Already recording.');
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      throw new Error(e?.name === 'NotAllowedError'
        ? 'Microphone permission was denied. Allow the microphone for this site in the browser settings, then try again.'
        : 'No microphone could be opened. Check that one is connected and not used by another app.');
    }
    const mime = pickMime();
    const r = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
    const chunks = [];
    r.ondataavailable = (ev) => { if (ev.data && ev.data.size) chunks.push(ev.data); };
    const done = new Promise((resolve) => { resolver.current = resolve; });
    r.onstop = () => {
      stream.getTracks().forEach(t => t.stop());
      clearInterval(timer.current);
      rec.current = null;
      setOwner(null);
      resolver.current?.(new Blob(chunks, { type: r.mimeType || mime || 'audio/webm' }));
    };
    rec.current = r;
    setOwner(who);
    setSeconds(0);
    const startedAt = Date.now();
    timer.current = setInterval(() => {
      const s = Math.floor((Date.now() - startedAt) / 1000);
      setSeconds(s);
      if (s >= MAX_RECORD_SECONDS) stop();
    }, 250);
    r.start(250);
    return done;
  }, [micProblem, stop]);

  useEffect(() => () => { clearInterval(timer.current); if (rec.current && rec.current.state !== 'inactive') rec.current.stop(); }, []);
  return { start, stop, owner, seconds, micProblem };
}

function MicButton({ recorder, who, busy, onRecorded, onError, onStart, label = 'Speak' }) {
  const active = recorder.owner === who;
  const otherActive = recorder.owner && !active;
  const click = async () => {
    if (active) { recorder.stop(); return; }
    getPlayer().stop();                       // never record the translation that is being read aloud
    onStart?.();                              // a new recording makes any result still on its way out of date
    try {
      const blob = await recorder.start(who);
      if (!blob || blob.size < 1200) { onError('The recording was too short. Hold the button a little longer while you speak.'); return; }
      onRecorded(blob);
    } catch (e) { onError(e.message); }
  };
  return (
    <button type="button" onClick={click} disabled={busy || otherActive || Boolean(recorder.micProblem)}
      title={recorder.micProblem || undefined} aria-pressed={active}
      className={active ? 'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-rose-600 text-white text-sm font-bold hover:bg-rose-700' : btnSoft}
      data-testid={`mic-${who}`}>
      {active ? <Square className="w-4 h-4" aria-hidden="true" /> : <Mic className="w-4 h-4" aria-hidden="true" />}
      {active ? `Stop (${recorder.seconds}s)` : label}
    </button>
  );
}

function CopyButton({ text, label = 'Copy translation' }) {
  const [done, setDone] = useState(false);
  return (
    <button type="button" className={iconBtn} aria-label={label} title={label}
      onClick={async () => { if (await copyText(text)) { setDone(true); setTimeout(() => setDone(false), 1500); } }}>
      {done ? <Check className="w-4 h-4 text-emerald-600" aria-hidden="true" /> : <Copy className="w-4 h-4" aria-hidden="true" />}
    </button>
  );
}

function EngineTag({ entry }) {
  if (!entry) return null;
  const parts = [];
  if (entry.input_type === 'speech') parts.push(`Heard as ${langName(entry.source_lang)}${entry.speech_confidence != null ? ` (${entry.speech_confidence}% confidence)` : ''}${entry.speech_engine ? ` by ${entry.speech_engine}` : ''}`);
  else if (entry.detected) parts.push(`Detected ${langName(entry.source_lang)}`);
  parts.push(entry.engine === 'none' ? 'Same language' : entry.engine_detail || entry.engine);
  if (entry.clientTimings) {
    const t = entry.clientTimings;
    parts.push(t.recognise_ms != null ? `heard in ${secs(t.recognise_ms)}, translated in ${secs(t.translate_ms)}` : `translated in ${secs(t.translate_ms)}`);
  }
  return <p className="text-[11px] text-slate-500" data-testid="engine-tag">{parts.join(' · ')}</p>;
}

// ------------------------------------------------------------------ text & voice translator

function TranslatePanel({ caps, recorder, autoSpeak, onSaved, setNotice }) {
  const [src, setSrc] = useState('auto');
  const [tgt, setTgt] = useState('te');
  const [text, setText] = useState('');
  const [result, setResult] = useState(null);
  const [stage, setStage] = useState(null);           // null | 'recognising' | 'translating'
  const [heard, setHeard] = useState(null);           // transcript info while the translation is still coming
  const busy = stage !== null;
  const noEngine = caps && !caps.translation_engines?.length;
  const run = useRun();
  const player = getPlayer();

  /** Anything that makes the shown translation (or one being made) out of date: cancel it and stop its audio. */
  const invalidate = () => { run.cancel(); setStage(null); setHeard(null); setResult(null); player.reset(); };

  const finish = (entry, r) => {
    if (!r.live()) return;
    setResult(entry);
    onSaved(entry);
    // Shown first, then read aloud: the translation never waits for the audio.
    if (autoSpeak && entry.translated_text) player.play(`out-${entry.id || r.id}`, entry.translated_text, entry.target_lang);
  };

  const translate = async () => {
    const t = text.trim();
    if (!t) { setNotice({ kind: 'error', text: 'Type something to translate, or press Speak.' }); return; }
    const r = run.begin();
    player.reset();
    setStage('translating'); setHeard(null); setResult(null); setNotice(null);
    const t0 = performance.now();
    try {
      const entry = await translatorApi.translate({ text: t, source_lang: src, target_lang: tgt, mode: 'text' }, r.signal);
      finish({ ...entry, clientTimings: { translate_ms: performance.now() - t0 } }, r);
    } catch (e) {
      if (e.name !== 'AbortError' && r.live()) setNotice({ kind: 'error', text: e.message });
    } finally { if (r.live()) setStage(null); }
  };

  /** Recording -> transcript (shown at once) -> translation (shown when ready) -> read aloud if voice-to-voice is on. */
  const recorded = async (blob) => {
    const r = run.begin();
    player.reset();
    setStage('recognising'); setHeard(null); setResult(null); setNotice(null);
    const t0 = performance.now();
    try {
      const h = await translatorApi.transcribe(blob, src, r.signal);
      if (!r.live()) return;
      const recognise_ms = performance.now() - t0;
      setText(h.transcript);
      setHeard(h);
      setStage('translating');
      const t1 = performance.now();
      let entry;
      try {
        entry = await translatorApi.translate({ text: h.transcript, source_lang: h.language, target_lang: tgt, mode: 'speech',
          input_type: 'speech', speech_confidence: h.confidence ?? null }, r.signal);
      } catch (e) {
        if (e.name !== 'AbortError' && r.live()) setNotice({ kind: 'error', text: `Heard “${h.transcript}”, but it could not be translated: ${e.message}` });
        return;
      }
      finish({ ...entry, detected: h.detected, speech_engine: h.engine,
        clientTimings: { recognise_ms, translate_ms: performance.now() - t1 } }, r);
    } catch (e) {
      if (e.name !== 'AbortError' && r.live()) setNotice({ kind: 'error', text: e.message });
    } finally { if (r.live()) { setStage(null); setHeard(null); } }
  };

  const swap = () => {
    const from = src === 'auto' ? (result?.source_lang || (tgt === 'en' ? 'te' : 'en')) : src;
    setSrc(tgt);
    setTgt(from);
    if (result?.translated_text) setText(result.translated_text);
    invalidate();
  };

  return (
    <section className={`${cardCls} p-5 sm:p-6 space-y-5`} aria-labelledby="translate-heading">
      <h2 id="translate-heading" className="sr-only">Translate text or speech</h2>
      <div className="grid grid-cols-[1fr_auto_1fr] items-end gap-2 sm:gap-3">
        <LangSelect id="src-lang" label="From" value={src} onChange={(v) => { setSrc(v); invalidate(); }} allowAuto />
        <button type="button" onClick={swap} disabled={busy} className={`${iconBtn} mb-0.5`} aria-label="Swap languages" title="Swap languages" data-testid="swap">
          <ArrowLeftRight className="w-5 h-5" aria-hidden="true" />
        </button>
        <LangSelect id="tgt-lang" label="To" value={tgt} onChange={(v) => { setTgt(v); invalidate(); }} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="min-w-0 space-y-2">
          <label htmlFor="tr-input" className="block text-[11px] font-bold uppercase tracking-wide text-slate-500">Text or speech</label>
          <textarea id="tr-input" value={text} maxLength={MAX_TEXT} rows={6} disabled={stage === 'recognising'}
            onChange={(e) => { setText(e.target.value); if (result || busy) invalidate(); }}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) translate(); }}
            placeholder="Type in English, తెలుగు or हिन्दी — or press Speak"
            className="w-full rounded-2xl border border-[#9D4EDD]/25 bg-white px-4 py-3 text-base text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#9D4EDD] hc-surface resize-y"
            data-testid="tr-input" />
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={translate} disabled={busy || noEngine || !text.trim()} className={btnPrimary} data-testid="translate">
              {busy ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <Languages className="w-4 h-4" aria-hidden="true" />} Translate
            </button>
            <MicButton recorder={recorder} who="single" busy={stage === 'recognising' || noEngine} onRecorded={recorded} onStart={invalidate} onError={(m) => setNotice({ kind: 'error', text: m })} />
            {text && <button type="button" onClick={() => { setText(''); invalidate(); }} className="text-xs font-bold text-[#5A189A] hover:underline">Clear</button>}
            <span className="ml-auto text-[11px] text-slate-400">{text.length}/{MAX_TEXT}</span>
          </div>
          <SpeechNote caps={caps} lang={src} />
        </div>

        <div className="min-w-0 space-y-2" aria-live="polite">
          <span className="block text-[11px] font-bold uppercase tracking-wide text-slate-500">Translation ({langName(tgt)})</span>
          <div className="min-h-[9.5rem] rounded-2xl border border-[#9D4EDD]/15 bg-[#FBF7FF] px-4 py-3 hc-surface" data-testid="tr-output">
            {busy && (
              <p className="flex items-center gap-2 text-sm text-[#5A189A]" data-testid="tr-stage">
                <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                {stage === 'recognising' ? 'Recognising speech…' : `Translating${heard ? ` what was heard (${langName(heard.language)})` : ''}…`}
              </p>
            )}
            {!busy && result && <p className="text-lg leading-relaxed text-slate-900 whitespace-pre-wrap [overflow-wrap:anywhere]" lang={result.target_lang}>{result.translated_text}</p>}
            {!busy && !result && <p className="text-sm text-slate-400 italic">The translation appears here.</p>}
          </div>
          {result && (
            <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
              <AudioControl id={`out-${result.id || 'x'}`} text={result.translated_text} lang={result.target_lang} />
              <CopyButton text={result.translated_text} />
              <EngineTag entry={result} />
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ two-person conversation

function PersonPanel({ caps, who, lang, setLang, otherLang, busy, recorder, onSend, onRecorded, setNotice, disabled }) {
  const [draft, setDraft] = useState('');
  const send = () => { const t = draft.trim(); if (t) { onSend(who, t); setDraft(''); } };
  return (
    <div className={`${cardCls} p-4 space-y-3`} data-testid={`person-${who}`}>
      <div className="flex items-center gap-2">
        <span className={`w-8 h-8 shrink-0 rounded-xl flex items-center justify-center font-black ${who === 'A' ? 'bg-[#3C096C] text-white' : 'bg-[#E0AAFF] text-[#240046]'}`}>{who}</span>
        <div className="flex-1 min-w-0"><LangSelect id={`lang-${who}`} label={`Person ${who} speaks`} value={lang} onChange={setLang} disabled={busy} /></div>
      </div>
      <textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={2} maxLength={MAX_TEXT} disabled={busy || disabled}
        onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
        placeholder={`Type in ${langName(lang)}…`} aria-label={`Person ${who} message`}
        className="w-full rounded-xl border border-[#9D4EDD]/25 bg-white px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#9D4EDD] hc-surface resize-none" />
      <div className="flex flex-wrap items-center gap-2">
        <MicButton recorder={recorder} who={who} busy={busy || disabled} label={`Speak ${langName(lang)}`} onRecorded={(b) => onRecorded(who, b)} onError={(m) => setNotice({ kind: 'error', text: m })} />
        <button type="button" onClick={send} disabled={busy || disabled || !draft.trim()} className={btnPrimary} aria-label={`Send Person ${who} message`}>
          <Send className="w-4 h-4" aria-hidden="true" /> Send
        </button>
        <span className="text-[11px] text-slate-500">→ {langName(otherLang)}</span>
      </div>
      <SpeechNote caps={caps} lang={lang} compact />
    </div>
  );
}

function ConversationPanel({ caps, recorder, autoSpeak, onSaved, setNotice }) {
  const [langA, setLangA] = useState('en');
  const [langB, setLangB] = useState('te');
  const [convId, setConvId] = useState(() => newConversationId());
  const [turns, setTurns] = useState([]);
  const [pending, setPending] = useState(null);     // { who, stage, heard } while a turn is being recognised / translated
  const busy = pending !== null;
  const endRef = useRef(null);
  const run = useRun();
  const player = getPlayer();
  const noEngine = caps && !caps.translation_engines?.length;
  const same = langA === langB;

  useEffect(() => { endRef.current?.scrollIntoView({ block: 'nearest' }); }, [turns.length, pending]);

  const after = (entry, r) => {
    if (!r.live()) return;
    setTurns(t => [...t, entry]);
    onSaved(entry);
    if (autoSpeak && entry.translated_text) player.play(`turn-${entry.id}`, entry.translated_text, entry.target_lang);
  };
  const langs = (who) => (who === 'A' ? [langA, langB] : [langB, langA]);

  const onSend = async (who, text) => {
    const [from, to] = langs(who);
    const r = run.begin();
    player.stop();
    setPending({ who, stage: 'translating', heard: null }); setNotice(null);
    const t0 = performance.now();
    try {
      const entry = await translatorApi.translate({ text, source_lang: from, target_lang: to, mode: 'conversation', speaker: who, conversation_id: convId }, r.signal);
      after({ ...entry, clientTimings: { translate_ms: performance.now() - t0 } }, r);
    } catch (e) { if (e.name !== 'AbortError' && r.live()) setNotice({ kind: 'error', text: `Person ${who}: ${e.message}` }); }
    finally { if (r.live()) setPending(null); }
  };
  const onRecorded = async (who, blob) => {
    const [from, to] = langs(who);
    const r = run.begin();
    setPending({ who, stage: 'recognising', heard: null }); setNotice(null);
    const t0 = performance.now();
    try {
      const h = await translatorApi.transcribe(blob, from, r.signal);
      if (!r.live()) return;
      const recognise_ms = performance.now() - t0;
      setPending({ who, stage: 'translating', heard: h });
      const t1 = performance.now();
      let entry;
      try {
        entry = await translatorApi.translate({ text: h.transcript, source_lang: h.language, target_lang: to, mode: 'conversation', speaker: who,
          conversation_id: convId, input_type: 'speech', speech_confidence: h.confidence ?? null }, r.signal);
      } catch (e) {
        if (e.name !== 'AbortError' && r.live()) setNotice({ kind: 'error', text: `Person ${who}: heard “${h.transcript}”, but it could not be translated: ${e.message}` });
        return;
      }
      after({ ...entry, speech_engine: h.engine, clientTimings: { recognise_ms, translate_ms: performance.now() - t1 } }, r);
    } catch (e) { if (e.name !== 'AbortError' && r.live()) setNotice({ kind: 'error', text: `Person ${who}: ${e.message}` }); }
    finally { if (r.live()) setPending(null); }
  };
  const restart = () => { run.cancel(); setPending(null); player.reset(); setTurns([]); setConvId(newConversationId()); setNotice(null); };

  return (
    <section className="space-y-4" aria-labelledby="conv-heading">
      <h2 id="conv-heading" className="sr-only">Two-person conversation</h2>
      {same && <Notice kind="warning">Choose two different languages, one for each person.</Notice>}
      <div className="grid gap-4 md:grid-cols-2">
        <PersonPanel caps={caps} who="A" lang={langA} setLang={setLangA} otherLang={langB} busy={busy} recorder={recorder} onSend={onSend} onRecorded={onRecorded} setNotice={setNotice} disabled={noEngine || same} />
        <PersonPanel caps={caps} who="B" lang={langB} setLang={setLangB} otherLang={langA} busy={busy} recorder={recorder} onSend={onSend} onRecorded={onRecorded} setNotice={setNotice} disabled={noEngine || same} />
      </div>
      <div className={`${cardCls} p-4 sm:p-5`}>
        <div className="flex items-center justify-between gap-2 mb-3">
          <h3 className="text-sm font-extrabold text-[#240046]">This conversation</h3>
          <button type="button" onClick={restart} disabled={busy} className={btnSoft} data-testid="new-conversation"><Plus className="w-4 h-4" aria-hidden="true" /> New conversation</button>
        </div>
        <ol className="space-y-3 max-h-[28rem] overflow-y-auto pr-1" aria-live="polite" data-testid="conversation-turns">
          {turns.length === 0 && <li className="text-sm text-slate-400 italic">Each person types or speaks in their own language; the other person sees and hears the translation.</li>}
          {turns.map(t => (
            <li key={t.id} className={`flex ${t.speaker === 'A' ? 'justify-start' : 'justify-end'}`}>
              <div className={`max-w-[88%] sm:max-w-[75%] rounded-2xl px-4 py-3 border ${t.speaker === 'A' ? 'bg-[#F7F0FF] border-[#9D4EDD]/20 rounded-tl-md' : 'bg-white border-[#E0AAFF] rounded-tr-md'} hc-surface`}>
                <p className="text-[11px] font-bold text-[#7B2CBF]">Person {t.speaker} · {langName(t.source_lang)} → {langName(t.target_lang)}</p>
                <p className="text-sm text-slate-600 mt-1 [overflow-wrap:anywhere]" lang={t.source_lang}>{t.source_text}</p>
                <p className="text-base font-semibold text-slate-900 mt-1 [overflow-wrap:anywhere]" lang={t.target_lang}>{t.translated_text}</p>
                <div className="flex flex-wrap items-center gap-1 mt-1">
                  <AudioControl id={`turn-${t.id}`} text={t.translated_text} lang={t.target_lang} compact />
                  <CopyButton text={t.translated_text} />
                  <EngineTag entry={t} />
                </div>
              </div>
            </li>
          ))}
          {pending && (
            <li className={`flex ${pending.who === 'A' ? 'justify-start' : 'justify-end'}`} data-testid="pending-turn">
              <div className="max-w-[88%] sm:max-w-[75%] rounded-2xl px-4 py-3 border border-dashed border-[#9D4EDD]/40 bg-white hc-surface">
                <p className="text-[11px] font-bold text-[#7B2CBF]">Person {pending.who}</p>
                {pending.heard && <p className="text-sm text-slate-600 mt-1 [overflow-wrap:anywhere]" lang={pending.heard.language}>{pending.heard.transcript}</p>}
                <p className="flex items-center gap-2 text-sm text-[#5A189A] mt-1"><Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> {pending.stage === 'recognising' ? 'Recognising speech…' : 'Translating…'}</p>
              </div>
            </li>
          )}
          <li ref={endRef} aria-hidden="true" />
        </ol>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ history

function HistoryPanel({ entries, loading, error, onReload, onDelete, onClear }) {
  const [confirming, setConfirming] = useState(false);
  const newest = useMemo(() => [...entries].reverse(), [entries]);
  return (
    <section className={`${cardCls} p-5 sm:p-6 space-y-4`} aria-labelledby="history-heading">
      <div className="flex flex-wrap items-center gap-2">
        <History className="w-5 h-5 text-[#9D4EDD]" aria-hidden="true" />
        <h2 id="history-heading" className="text-lg font-extrabold text-[#240046] flex-1">Conversation history</h2>
        <button type="button" onClick={onReload} className={iconBtn} aria-label="Reload history" title="Reload"><RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" /></button>
        {entries.length > 0 && !confirming && <button type="button" onClick={() => setConfirming(true)} className={btnSoft} data-testid="clear-history"><Trash2 className="w-4 h-4" aria-hidden="true" /> Clear history</button>}
      </div>
      {confirming && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900 flex flex-wrap items-center gap-3">
          <span className="flex-1 min-w-[12rem]">Delete all {entries.length} saved translations permanently? This cannot be undone.</span>
          <button type="button" onClick={async () => { setConfirming(false); await onClear(); }} className="px-3 py-2 rounded-xl bg-rose-600 text-white text-sm font-bold hover:bg-rose-700" data-testid="confirm-clear">Delete all</button>
          <button type="button" onClick={() => setConfirming(false)} className="text-sm font-bold text-rose-900 hover:underline">Cancel</button>
        </div>
      )}
      {error && <Notice kind="error">{error}</Notice>}
      {!error && !loading && entries.length === 0 && <p className="text-sm text-slate-400 italic">Your translations are saved here, only for your account.</p>}
      <ul className="divide-y divide-[#9D4EDD]/10 max-h-[32rem] overflow-y-auto pr-1" data-testid="history-list">
        {newest.map(e => (
          <li key={e.id} className="py-3 flex gap-3">
            <div className="flex-1 min-w-0 space-y-0.5">
              <p className="text-[11px] font-bold text-[#7B2CBF]">
                {langName(e.source_lang)} → {langName(e.target_lang)}
                {e.mode === 'conversation' && e.speaker ? ` · Person ${e.speaker}` : ''}{e.input_type === 'speech' ? ' · spoken' : ''}
                <span className="font-normal text-slate-400"> · {fmtTime(e.created_at)}</span>
              </p>
              <p className="text-sm text-slate-600 [overflow-wrap:anywhere]" lang={e.source_lang}>{e.source_text}</p>
              <p className="text-sm font-semibold text-slate-900 [overflow-wrap:anywhere]" lang={e.target_lang}>{e.translated_text}</p>
            </div>
            <div className="flex flex-col sm:flex-row items-end sm:items-start gap-0.5 shrink-0 max-w-[50%]">
              <AudioControl id={`hist-${e.id}`} text={e.translated_text} lang={e.target_lang} compact />
              <CopyButton text={e.translated_text} />
              <button type="button" onClick={() => onDelete(e.id)} className={iconBtn} aria-label="Delete this entry" title="Delete"><Trash2 className="w-4 h-4" aria-hidden="true" /></button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

// ------------------------------------------------------------------ page

const TranslatorPage = () => {
  const [caps, setCaps] = useState(null);
  const [capsError, setCapsError] = useState(null);
  const [tab, setTab] = useState('translate');
  const [notice, setNotice] = useState(null);
  const [autoSpeak, setAutoSpeak] = useState(() => localStorage.getItem('sanketika_tr_autospeak') === '1');
  const [entries, setEntries] = useState([]);
  const [histLoading, setHistLoading] = useState(true);
  const [histError, setHistError] = useState(null);
  const voiceState = useVoices();
  const recorder = useRecorder();
  const player = getPlayer();
  useEffect(() => { setServerLanguages(caps?.server_tts_languages); }, [caps]);
  useEffect(() => () => player.reset(), [player]);     // leaving the page stops reading aloud

  const loadHistory = useCallback(async () => {
    setHistLoading(true); setHistError(null);
    try { setEntries(await translatorApi.history()); } catch (e) { setHistError(e.message); } finally { setHistLoading(false); }
  }, []);

  useEffect(() => {
    translatorApi.capabilities().then(setCaps).catch(e => setCapsError(e.message));
    loadHistory();
  }, [loadHistory]);
  useEffect(() => { localStorage.setItem('sanketika_tr_autospeak', autoSpeak ? '1' : '0'); }, [autoSpeak]);
  useEffect(() => { player.reset(); setNotice(null); }, [tab]); // eslint-disable-line react-hooks/exhaustive-deps

  const onSaved = useCallback((entry) => { if (entry?.id) setEntries(prev => [...prev, entry]); }, []);
  const onDelete = async (id) => {
    try { await translatorApi.deleteEntry(id); setEntries(prev => prev.filter(e => e.id !== id)); }
    catch (e) { setNotice({ kind: 'error', text: e.message }); }
  };
  const onClear = async () => {
    try { await translatorApi.clearHistory(); setEntries([]); setNotice({ kind: 'info', text: 'Your translator history was cleared.' }); }
    catch (e) { setNotice({ kind: 'error', text: e.message }); }
  };

  const voiceStatus = TR_LANGUAGES.map(l => ({
    ...l, browser: Boolean(voiceFor(voiceState.voices, l.code)), server: (caps?.server_tts_languages || []).includes(l.code),
  }));
  // Only once both the device's voice list and the server's capabilities are known.
  const missingVoices = voiceState.ready && caps ? voiceStatus.filter(v => !v.browser && !v.server) : [];
  const noEngine = caps && !caps.translation_engines?.length;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8 space-y-6">
      <section className="relative overflow-hidden rounded-3xl sanketika-glass-bg text-white p-6 sm:p-8 shadow-[0_22px_54px_rgba(36,0,70,0.35)] border border-[#E0AAFF]/20">
        <div className="flex flex-col lg:flex-row lg:items-end gap-5 lg:justify-between">
          <div className="min-w-0">
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#E0AAFF]">Core Workspace</p>
            <h1 className="mt-1 text-2xl sm:text-3xl font-black">Universal Communication Translator</h1>
            <p className="mt-2 text-sm text-[#E0AAFF] max-w-2xl">Translate between English, తెలుగు and हिन्दी by typing or speaking, hear the translation, or let two people talk in their own languages.</p>
          </div>
          <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
            <span className="px-3 py-1.5 rounded-full bg-white/10 border border-white/20" data-testid="engine-badge">
              Translation: {caps ? (caps.translation_engine_label || 'not configured') : capsError ? 'unknown' : '…'}
            </span>
            <span className="px-3 py-1.5 rounded-full bg-white/10 border border-white/20" data-testid="speech-badge"
              title={caps?.speech_recognition?.sent_to_google?.length ? `${caps.speech_recognition.sent_to_google.map(langName).join(' and ')} recordings are sent to Google Gemini to be written down.` : undefined}>
              Speech: {caps ? speechBadge(caps.speech_recognition) : '…'}
            </span>
          </div>
        </div>
      </section>

      {capsError && <Notice kind="error">{capsError}</Notice>}
      {noEngine && <Notice kind="error">No translation engine is configured on the server, so nothing can be translated. Add GOOGLE_TRANSLATE_API_KEY (Google Cloud Translation) or GEMINI_API_KEY to backend/.env and restart the backend.</Notice>}
      {caps && !caps.speech_recognition.available && <Notice kind="warning">Speech recognition is not available on the server right now. You can still type.</Notice>}
      {recorder.micProblem && <Notice kind="info">{recorder.micProblem}</Notice>}
      {missingVoices.length > 0 && (
        <Notice kind="info">
          Reading aloud: no {missingVoices.map(v => v.label).join(' or ')} voice is available on this device or on the server, so those translations are shown as text only.
          {' '}Microsoft Edge on Windows and Chrome on Android usually include Telugu and Hindi voices.
        </Notice>
      )}
      {notice && <Notice kind={notice.kind} onClose={() => setNotice(null)}>{notice.text}</Notice>}

      <div className="flex flex-wrap items-center gap-3">
        <div role="tablist" aria-label="Translator mode" className="inline-flex rounded-2xl bg-[#F0E4FF] p-1 hc-surface">
          {[['translate', 'Text & voice', Type], ['conversation', 'Two-person conversation', MessagesSquare]].map(([key, label, Icon]) => (
            <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)} data-testid={`tab-${key}`}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold ${tab === key ? 'bg-[#3C096C] text-white shadow' : 'text-[#3C096C] hover:bg-white/60'}`}>
              <Icon className="w-4 h-4" aria-hidden="true" /> {label}
            </button>
          ))}
        </div>
        <label className="inline-flex items-center gap-2 text-sm font-semibold text-[#3C096C] cursor-pointer select-none">
          <input type="checkbox" checked={autoSpeak} onChange={(e) => setAutoSpeak(e.target.checked)} className="w-4 h-4 accent-[#7B2CBF]" data-testid="auto-speak" />
          Speak translations aloud (voice-to-voice)
        </label>
        <span className="text-[11px] text-slate-500">{autoSpeak ? 'New translations are read aloud as soon as they appear.' : 'Off: press Listen on any translation to hear it.'}</span>
      </div>

      {tab === 'translate'
        ? <TranslatePanel caps={caps} recorder={recorder} autoSpeak={autoSpeak} onSaved={onSaved} setNotice={setNotice} />
        : <ConversationPanel caps={caps} recorder={recorder} autoSpeak={autoSpeak} onSaved={onSaved} setNotice={setNotice} />}

      <HistoryPanel entries={entries} loading={histLoading} error={histError} onReload={loadHistory} onDelete={onDelete} onClear={onClear} />
    </div>
  );
};

export default TranslatorPage;
