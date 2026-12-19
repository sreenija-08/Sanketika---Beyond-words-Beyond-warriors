import React, { useState } from 'react';
import { Send, Bot, User, Sparkles, BookCheck, ShieldAlert } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { askAiAssistant } from '../services/api';

// Renders the small Markdown subset Mitra answers use (headings, **bold**, *italic*, `code`, bullet and numbered lists,
// fenced code blocks) as React elements. No HTML is injected, so model output can never add markup or scripts to the page.
const renderInline = (text, keyPrefix) =>
  text.split(/(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)/g).filter(Boolean).map((part, i) => {
    const key = `${keyPrefix}-${i}`;
    const link = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (link) {
      // Only http(s) links; React escapes the text and the href cannot be a javascript: URL.
      return <a key={key} href={link[2]} target="_blank" rel="noopener noreferrer" className="text-teal-700 underline">{link[1]}</a>;
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) return <strong key={key}>{part.slice(2, -2)}</strong>;
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return <code key={key} className="px-1 py-0.5 rounded bg-slate-200/70 text-[0.85em] font-mono">{part.slice(1, -1)}</code>;
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) return <em key={key}>{part.slice(1, -1)}</em>;
    return <React.Fragment key={key}>{part.replace(/\*\*/g, '')}</React.Fragment>;   // drop unmatched ** markers
  });

const FormattedAnswer = ({ text }) => {
  const blocks = [];
  let list = null;
  let code = null;
  text.split('\n').forEach((raw, i) => {
    const line = raw.trimEnd();
    if (/^\s*```/.test(line)) {
      if (code) { code = null; } else { code = { type: 'code', lines: [], key: i }; blocks.push(code); list = null; }
      return;
    }
    if (code) { code.lines.push(raw); return; }
    const bullet = line.match(/^\s*([*\-\u2022]|\d+\.)\s+(.*)$/);
    if (bullet) {
      const ordered = /\d/.test(bullet[1]);
      if (!list || list.ordered !== ordered) { list = { type: 'list', ordered, items: [], key: i }; blocks.push(list); }
      list.items.push({ text: bullet[2], key: i });
      return;
    }
    list = null;
    const heading = line.match(/^#{1,6}\s+(.*)$/);
    if (heading) blocks.push({ type: 'heading', text: heading[1], key: i });
    else if (line.trim()) blocks.push({ type: 'para', text: line, key: i });
  });
  return (
    <div className="space-y-2">
      {blocks.map((b) => {
        if (b.type === 'code') {
          return (
            <pre key={b.key} className="bg-slate-900 text-slate-100 text-xs rounded-xl p-3 overflow-x-auto whitespace-pre">
              <code>{b.lines.join('\n')}</code>
            </pre>
          );
        }
        if (b.type === 'heading') return <p key={b.key} className="font-extrabold text-slate-900">{renderInline(b.text, b.key)}</p>;
        if (b.type === 'list') {
          const ListTag = b.ordered ? 'ol' : 'ul';
          return (
            <ListTag key={b.key} className={`${b.ordered ? 'list-decimal' : 'list-disc'} pl-5 space-y-1`}>
              {b.items.map((it) => <li key={it.key}>{renderInline(it.text, it.key)}</li>)}
            </ListTag>
          );
        }
        return <p key={b.key}>{renderInline(b.text, b.key)}</p>;
      })}
    </div>
  );
};

const AiAssistant = () => {
  const { currentLang, t } = useLanguage();
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState([
    {
      id: 1,
      sender: 'bot',
      text: "Namaste! I am Mitra, SANKETIKA's AI assistant. Ask me about Indian Sign Language, accessibility, how SANKETIKA works, or any general question, in English, తెలుగు or हिन्दी. Follow-up questions are fine.",
      welcome: true
    }
  ]);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!query.trim() || loading) return;

    const userText = query.trim();
    // Earlier turns of this chat (not the welcome text or failed requests), so Mitra understands follow-up questions.
    const history = messages
      .filter(m => !m.welcome && m.answeredBy !== 'error' && typeof m.text === 'string' && m.text.trim())
      .slice(-10)
      .map(m => ({ role: m.sender === 'user' ? 'user' : 'assistant', content: m.text.slice(0, 4000) }));
    setQuery('');
    setMessages(prev => [
      ...prev,
      {
        id: Date.now(),
        sender: 'user',
        text: userText
      }
    ]);

    setLoading(true);
    try {
      const res = await askAiAssistant(userText, history);
      setMessages(prev => [
        ...prev,
        {
          id: Date.now() + 1,
          sender: 'bot',
          text: res.answer || 'Mitra returned an empty answer. Please try again.',
          grounded: res.grounded,
          sources: res.retrieved_sources || [],
          unverified: res.unverified_content === true,
          basis: res.answer_basis || null,
          answeredBy: res.error
            ? 'error'
            : res.gemini_active
              ? `Gemini (${res.model_used})`
              : (res.model_used || '').startsWith('isl_curriculum_guardrail')
                ? 'guardrail'
                : 'curriculum'
        }
      ]);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleQuickAsk = (q) => {
    setQuery(q);
  };

  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-6 space-y-4">
      
      {/* Header Banner */}
      <div className="bg-gradient-to-r from-indigo-900 to-teal-900 text-white rounded-3xl p-5 shadow-sm flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-2xl bg-teal-500/20 border border-teal-400/30 flex items-center justify-center text-teal-300">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-extrabold tracking-tight">Sanketika Mitra Tutor</h2>
            <p className="text-xs text-slate-300">Grounded in the built-in ISL knowledge base</p>
          </div>
        </div>
        <span className="text-[10px] font-bold px-2.5 py-1 rounded-full bg-teal-500/20 border border-teal-400/30 text-teal-200">
          Knowledge-base grounded
        </span>
      </div>

      {/* Suggested Inquiries */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-bold text-slate-400">Try asking:</span>
        {[
          "How to sign DOCTOR in ISL?",
          "Explain Non-Manual Markers for Wh-Questions",
          "What is the difference between ISL and ASL?",
          "How to sign HELP in emergencies?"
        ].map(sample => (
          <button
            key={sample}
            onClick={() => handleQuickAsk(sample)}
            className="text-xs px-3 py-1 rounded-xl bg-white border border-slate-200 text-slate-600 hover:border-teal-500 hover:text-teal-700 transition"
          >
            {sample}
          </button>
        ))}
      </div>

      {/* Chat Messages Log */}
      <div className="bg-white rounded-3xl border border-slate-200 shadow-xs p-5 h-[480px] overflow-y-auto space-y-4">
        {messages.map(msg => (
          <div
            key={msg.id}
            className={`flex items-start space-x-3 ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            {msg.sender === 'bot' && (
              <div className="w-8 h-8 rounded-xl bg-teal-100 text-teal-800 flex items-center justify-center font-bold text-xs shrink-0">
                <Bot className="w-4 h-4" />
              </div>
            )}

            <div className={`p-4 rounded-2xl max-w-xl text-xs sm:text-sm leading-relaxed ${
              msg.sender === 'user'
                ? 'bg-teal-600 text-white rounded-tr-xs'
                : 'bg-slate-50 text-slate-800 border border-slate-200/80 rounded-tl-xs space-y-2'
            }`}>
              <div className={msg.sender === 'bot' ? 'mitra-answer' : 'whitespace-pre-line'}>
                {msg.sender === 'bot' ? <FormattedAnswer text={msg.text} /> : msg.text}
              </div>

              {/* Grounded sources badge */}
              {msg.sources && msg.sources.length > 0 && (
                <div className="pt-2 border-t border-slate-200/60 flex flex-wrap items-center gap-1.5 text-[10px] text-teal-800 font-semibold">
                  <BookCheck className="w-3.5 h-3.5 text-teal-600" />
                  <span>Knowledge base entries used: {msg.sources.join(', ')}</span>
                </div>
              )}

              {msg.unverified && (
                <p className="text-[10px] font-semibold text-amber-700" data-unverified="true">
                  Contains sign descriptions not yet checked against the ISLRTC dictionary
                </p>
              )}

              {msg.answeredBy && (
                <p className="text-[10px] font-semibold text-slate-500" data-answered-by={msg.answeredBy}>
                  {msg.answeredBy === 'error' && 'Not answered: connection or server error'}
                  {msg.answeredBy === 'guardrail' && 'Not answered: Gemini is unavailable and the knowledge base has no entry on this'}
                  {msg.answeredBy === 'curriculum' && 'Built-in knowledge base entry, not an AI answer (Gemini unavailable)'}
                  {msg.answeredBy.startsWith('Gemini') && (msg.basis === 'general_knowledge'
                    ? `Written by ${msg.answeredBy} from general knowledge (no SANKETIKA knowledge base entry used)`
                    : `Written by ${msg.answeredBy} using the knowledge base entries above`)}
                </p>
              )}
            </div>

            {msg.sender === 'user' && (
              <div className="w-8 h-8 rounded-xl bg-slate-200 text-slate-700 flex items-center justify-center font-bold text-xs shrink-0">
                <User className="w-4 h-4" />
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="flex items-center space-x-2 text-xs text-slate-400 py-2">
            <Sparkles className="w-4 h-4 text-teal-600 animate-spin" />
            <span>Mitra is thinking...</span>
          </div>
        )}
      </div>

      {/* Input query form */}
      <form onSubmit={handleSubmit} className="flex items-center space-x-2">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask Mitra anything: ISL, accessibility, SANKETIKA or general questions (English, తెలుగు, हिन्दी)..."
          maxLength={4000}
          className="flex-1 bg-white border border-slate-200 rounded-2xl px-4 py-3 text-xs sm:text-sm focus:outline-teal-500 shadow-xs"
        />
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="p-3 rounded-2xl bg-teal-600 hover:bg-teal-700 text-white transition disabled:opacity-50 shadow-xs"
        >
          <Send className="w-4 h-4" />
        </button>
      </form>

    </div>
  );
};

export default AiAssistant;
