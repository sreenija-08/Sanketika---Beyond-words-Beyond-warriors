import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Languages, ArrowLeftRight, Mic, Square, Loader2, Copy, Check, Volume2, VolumeX, Trash2, History, Send,
  MessagesSquare, Type, AlertTriangle, Info, RefreshCw, Plus, X
} from 'lucide-react';
import { TR_LANGUAGES, langName, translatorApi, newConversationId, copyText, voiceFor, serverSpeak } from '../services/translatorApi';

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

function useVoices() {
  const [voices, setVoices] = useState([]);
  useEffect(() => {
    if (!('speechSynthesis' in window)) return undefined;
    const load = () => setVoices(window.speechSynthesis.getVoices() || []);
    load();
    window.speechSynthesis.addEventListener?.('voiceschanged', load);
    const t = setTimeout(load, 800);
    return () => { clearTimeout(t); window.speechSynthesis.removeEventListener?.('voiceschanged', load); };
  }, []);
  return voices;
}

function useSpeaker(voices, serverLangs) {
  const [speakingKey, setSpeakingKey] = useState(null);
  const audioRef = useRef(null);

  const stop = useCallback(() => {
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    if (audioRef.current) { audioRef.current.pause(); audioRef.current = null; }
    setSpeakingKey(null);
  }, []);

  /** Speaks text in a language. Returns null on success, or a reason why it could not be spoken. */
  const speak = useCallback(async (text, lang, key = 'x') => {
    stop();
    if (!text) return null;
    const voice = voiceFor(voices, lang);
    if (voice && 'speechSynthesis' in window) {
      const u = new SpeechSynthesisUtterance(text);
      u.voice = voice;
      u.lang = voice.lang;
      u.rate = 0.95;
      u.onend = () => setSpeakingKey(k => (k === key ? null : k));
      u.onerror = () => setSpeakingKey(k => (k === key ? null : k));
      setSpeakingKey(key);
      window.speechSynthesis.speak(u);
      return null;
    }
    if (lang === 'en' && (serverLangs || []).includes('en')) {
      try {
        setSpeakingKey(key);
        const audio = await serverSpeak(text);
        audioRef.current = audio;
        audio.onended = () => setSpeakingKey(k => (k === key ? null : k));
        await audio.play();
        return null;
      } catch (e) {
        setSpeakingKey(null);
        return e.message;
      }
    }
    return `This device has no ${langName(lang)} voice, so the translation is shown as text only. Microsoft Edge on Windows and Chrome on Android usually include Telugu and Hindi voices.`;
  }, [voices, serverLangs, stop]);

  useEffect(() => () => stop(), [stop]);
  return { speak, stop, speakingKey };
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

function MicButton({ recorder, who, busy, onRecorded, onError, label = 'Speak' }) {
  const active = recorder.owner === who;
  const otherActive = recorder.owner && !active;
  const click = async () => {
    if (active) { recorder.stop(); return; }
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

function SpeakButton({ speaker, text, lang, id, onProblem }) {
  const on = speaker.speakingKey === id;
  return (
    <button type="button" className={iconBtn} aria-label={on ? 'Stop speaking' : `Speak in ${langName(lang)}`} title={on ? 'Stop' : `Speak in ${langName(lang)}`}
      onClick={async () => { if (on) { speaker.stop(); return; } const why = await speaker.speak(text, lang, id); if (why) onProblem(why); }}>
      {on ? <VolumeX className="w-4 h-4" aria-hidden="true" /> : <Volume2 className="w-4 h-4" aria-hidden="true" />}
    </button>
  );
}

function EngineTag({ entry }) {
  if (!entry) return null;
  const parts = [];
  if (entry.input_type === 'speech') parts.push(`Heard as ${langName(entry.source_lang)}${entry.speech_confidence != null ? ` (${entry.speech_confidence}% confidence)` : ''}`);
  else if (entry.detected) parts.push(`Detected ${langName(entry.source_lang)}`);
  parts.push(entry.engine === 'none' ? 'Same language' : entry.engine_detail || entry.engine);
  return <p className="text-[11px] text-slate-500">{parts.join(' · ')}</p>;
}

// ------------------------------------------------------------------ text & voice translator

function TranslatePanel({ caps, recorder, speaker, autoSpeak, onSaved, setNotice }) {
  const [src, setSrc] = useState('auto');
  const [tgt, setTgt] = useState('te');
  const [text, setText] = useState('');
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const noEngine = caps && !caps.translation_engines?.length;

  const finish = async (entry) => {
    setResult(entry);
    onSaved(entry);
    if (autoSpeak && entry.translated_text) {
      const why = await speaker.speak(entry.translated_text, entry.target_lang, `out-${entry.id || 'x'}`);
      if (why) setNotice({ kind: 'warning', text: why });
    }
  };

  const translate = async () => {
    const t = text.trim();
    if (!t) { setNotice({ kind: 'error', text: 'Type something to translate, or press Speak.' }); return; }
    setBusy(true); setNotice(null);
    try { await finish(await translatorApi.translate({ text: t, source_lang: src, target_lang: tgt, mode: 'text' })); }
    catch (e) { setResult(null); setNotice({ kind: 'error', text: e.message }); }
    finally { setBusy(false); }
  };

  const recorded = async (blob) => {
    setBusy(true); setNotice(null);
    try {
      const entry = await translatorApi.speech(blob, { target_lang: tgt, source_lang: src, mode: 'speech' });
      setText(entry.source_text);
      await finish(entry);
    } catch (e) {
      if (e.transcript) setText(e.transcript);
      setResult(null);
      setNotice({ kind: 'error', text: e.message });
    } finally { setBusy(false); }
  };

  const swap = () => {
    const from = src === 'auto' ? (result?.source_lang || (tgt === 'en' ? 'te' : 'en')) : src;
    setSrc(tgt);
    setTgt(from);
    if (result?.translated_text) setText(result.translated_text);
    setResult(null);
  };

  return (
    <section className={`${cardCls} p-5 sm:p-6 space-y-5`} aria-labelledby="translate-heading">
      <h2 id="translate-heading" className="sr-only">Translate text or speech</h2>
      <div className="grid grid-cols-[1fr_auto_1fr] items-end gap-2 sm:gap-3">
        <LangSelect id="src-lang" label="From" value={src} onChange={(v) => { setSrc(v); setResult(null); }} allowAuto disabled={busy} />
        <button type="button" onClick={swap} disabled={busy} className={`${iconBtn} mb-0.5`} aria-label="Swap languages" title="Swap languages" data-testid="swap">
          <ArrowLeftRight className="w-5 h-5" aria-hidden="true" />
        </button>
        <LangSelect id="tgt-lang" label="To" value={tgt} onChange={(v) => { setTgt(v); setResult(null); }} disabled={busy} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="min-w-0 space-y-2">
          <label htmlFor="tr-input" className="block text-[11px] font-bold uppercase tracking-wide text-slate-500">Text or speech</label>
          <textarea id="tr-input" value={text} maxLength={MAX_TEXT} rows={6} disabled={busy}
            onChange={(e) => { setText(e.target.value); setResult(null); }}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) translate(); }}
            placeholder="Type in English, తెలుగు or हिन्दी — or press Speak"
            className="w-full rounded-2xl border border-[#9D4EDD]/25 bg-white px-4 py-3 text-base text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#9D4EDD] hc-surface resize-y"
            data-testid="tr-input" />
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={translate} disabled={busy || noEngine || !text.trim()} className={btnPrimary} data-testid="translate">
              {busy ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <Languages className="w-4 h-4" aria-hidden="true" />} Translate
            </button>
            <MicButton recorder={recorder} who="single" busy={busy || noEngine} onRecorded={recorded} onError={(m) => setNotice({ kind: 'error', text: m })} />
            {text && <button type="button" onClick={() => { setText(''); setResult(null); }} disabled={busy} className="text-xs font-bold text-[#5A189A] hover:underline">Clear</button>}
            <span className="ml-auto text-[11px] text-slate-400">{text.length}/{MAX_TEXT}</span>
          </div>
        </div>

        <div className="min-w-0 space-y-2" aria-live="polite">
          <span className="block text-[11px] font-bold uppercase tracking-wide text-slate-500">Translation ({langName(tgt)})</span>
          <div className="min-h-[9.5rem] rounded-2xl border border-[#9D4EDD]/15 bg-[#FBF7FF] px-4 py-3 hc-surface" data-testid="tr-output">
            {busy && <p className="flex items-center gap-2 text-sm text-[#5A189A]"><Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> {recorder.owner ? 'Listening…' : 'Working…'}</p>}
            {!busy && result && <p className="text-lg leading-relaxed text-slate-900 whitespace-pre-wrap [overflow-wrap:anywhere]" lang={result.target_lang}>{result.translated_text}</p>}
            {!busy && !result && <p className="text-sm text-slate-400 italic">The translation appears here.</p>}
          </div>
          {result && (
            <div className="flex items-center gap-1">
              <SpeakButton speaker={speaker} text={result.translated_text} lang={result.target_lang} id={`out-${result.id || 'x'}`} onProblem={(m) => setNotice({ kind: 'warning', text: m })} />
              <CopyButton text={result.translated_text} />
              <div className="ml-2"><EngineTag entry={result} /></div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ two-person conversation

function PersonPanel({ who, lang, setLang, otherLang, busy, recorder, onSend, onRecorded, setNotice, disabled }) {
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
    </div>
  );
}

function ConversationPanel({ caps, recorder, speaker, autoSpeak, onSaved, setNotice }) {
  const [langA, setLangA] = useState('en');
  const [langB, setLangB] = useState('te');
  const [convId, setConvId] = useState(() => newConversationId());
  const [turns, setTurns] = useState([]);
  const [busy, setBusy] = useState(false);
  const endRef = useRef(null);
  const noEngine = caps && !caps.translation_engines?.length;
  const same = langA === langB;

  useEffect(() => { endRef.current?.scrollIntoView({ block: 'nearest' }); }, [turns.length]);

  const after = async (entry) => {
    setTurns(t => [...t, entry]);
    onSaved(entry);
    if (autoSpeak) {
      const why = await speaker.speak(entry.translated_text, entry.target_lang, `turn-${entry.id}`);
      if (why) setNotice({ kind: 'warning', text: why });
    }
  };
  const langs = (who) => (who === 'A' ? [langA, langB] : [langB, langA]);

  const onSend = async (who, text) => {
    const [from, to] = langs(who);
    setBusy(true); setNotice(null);
    try { await after(await translatorApi.translate({ text, source_lang: from, target_lang: to, mode: 'conversation', speaker: who, conversation_id: convId })); }
    catch (e) { setNotice({ kind: 'error', text: `Person ${who}: ${e.message}` }); }
    finally { setBusy(false); }
  };
  const onRecorded = async (who, blob) => {
    const [from, to] = langs(who);
    setBusy(true); setNotice(null);
    try { await after(await translatorApi.speech(blob, { source_lang: from, target_lang: to, mode: 'conversation', speaker: who, conversation_id: convId })); }
    catch (e) { setNotice({ kind: 'error', text: `Person ${who}: ${e.message}${e.transcript ? ` (heard: “${e.transcript}”)` : ''}` }); }
    finally { setBusy(false); }
  };
  const restart = () => { speaker.stop(); setTurns([]); setConvId(newConversationId()); setNotice(null); };

  return (
    <section className="space-y-4" aria-labelledby="conv-heading">
      <h2 id="conv-heading" className="sr-only">Two-person conversation</h2>
      {same && <Notice kind="warning">Choose two different languages, one for each person.</Notice>}
      <div className="grid gap-4 md:grid-cols-2">
        <PersonPanel who="A" lang={langA} setLang={setLangA} otherLang={langB} busy={busy} recorder={recorder} onSend={onSend} onRecorded={onRecorded} setNotice={setNotice} disabled={noEngine || same} />
        <PersonPanel who="B" lang={langB} setLang={setLangB} otherLang={langA} busy={busy} recorder={recorder} onSend={onSend} onRecorded={onRecorded} setNotice={setNotice} disabled={noEngine || same} />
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
                <div className="flex items-center gap-1 mt-1">
                  <SpeakButton speaker={speaker} text={t.translated_text} lang={t.target_lang} id={`turn-${t.id}`} onProblem={(m) => setNotice({ kind: 'warning', text: m })} />
                  <CopyButton text={t.translated_text} />
                  <EngineTag entry={t} />
                </div>
              </div>
            </li>
          ))}
          {busy && <li className="flex items-center gap-2 text-sm text-[#5A189A]"><Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> Translating…</li>}
          <li ref={endRef} aria-hidden="true" />
        </ol>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ history

function HistoryPanel({ entries, loading, error, onReload, onDelete, onClear, speaker, setNotice }) {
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
            <div className="flex flex-col sm:flex-row items-center gap-0.5 shrink-0">
              <SpeakButton speaker={speaker} text={e.translated_text} lang={e.target_lang} id={`hist-${e.id}`} onProblem={(m) => setNotice({ kind: 'warning', text: m })} />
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
  const voices = useVoices();
  const speaker = useSpeaker(voices, caps?.server_tts_languages);
  const recorder = useRecorder();

  const loadHistory = useCallback(async () => {
    setHistLoading(true); setHistError(null);
    try { setEntries(await translatorApi.history()); } catch (e) { setHistError(e.message); } finally { setHistLoading(false); }
  }, []);

  useEffect(() => {
    translatorApi.capabilities().then(setCaps).catch(e => setCapsError(e.message));
    loadHistory();
  }, [loadHistory]);
  useEffect(() => { localStorage.setItem('sanketika_tr_autospeak', autoSpeak ? '1' : '0'); }, [autoSpeak]);
  useEffect(() => { speaker.stop(); setNotice(null); }, [tab]); // eslint-disable-line react-hooks/exhaustive-deps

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
    ...l, browser: Boolean(voiceFor(voices, l.code)), server: (caps?.server_tts_languages || []).includes(l.code),
  }));
  const missingVoices = voiceStatus.filter(v => !v.browser && !v.server);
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
            <span className="px-3 py-1.5 rounded-full bg-white/10 border border-white/20">
              Speech: {caps ? (caps.speech_recognition.available ? caps.speech_recognition.engine : 'unavailable') : '…'}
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
          Reading aloud: this device has no {missingVoices.map(v => v.label).join(' or ')} voice, so those translations are shown as text only.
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
      </div>

      {tab === 'translate'
        ? <TranslatePanel caps={caps} recorder={recorder} speaker={speaker} autoSpeak={autoSpeak} onSaved={onSaved} setNotice={setNotice} />
        : <ConversationPanel caps={caps} recorder={recorder} speaker={speaker} autoSpeak={autoSpeak} onSaved={onSaved} setNotice={setNotice} />}

      <HistoryPanel entries={entries} loading={histLoading} error={histError} onReload={loadHistory} onDelete={onDelete} onClear={onClear} speaker={speaker} setNotice={setNotice} />
    </div>
  );
};

export default TranslatorPage;
