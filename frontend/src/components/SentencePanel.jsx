import React, { useEffect, useMemo, useState } from 'react';
import { MessageSquareText, Search, ExternalLink } from 'lucide-react';
import { getSentenceList } from '../services/api';

// Sentences mode helper: what the sentence model knows, how to sign, and how reliable it measured (4-fold, browser frame rate).
export default function SentencePanel() {
  const [data, setData] = useState(null);
  const [q, setQ] = useState('');
  useEffect(() => { getSentenceList().then(setData); }, []);
  const list = useMemo(() => (data?.sentences || []).filter(s => s.toLowerCase().includes(q.toLowerCase())), [data, q]);
  const browser = data?.evaluation_4fold?.browser || null;
  return (
    <div className="mt-4 rounded-2xl border border-indigo-200 bg-indigo-50/60 p-4">
      <div className="flex items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-2">
          <MessageSquareText className="w-4 h-4 text-indigo-600" />
          <span className="font-bold text-sm text-slate-900">Sentences mode{data?.count ? ` (${data.count})` : ''}</span>
        </div>
        <a href="/sentence-practice.html" target="_blank" rel="noreferrer" className="text-xs font-bold text-indigo-700 hover:underline flex items-center gap-1">
          How to sign them <ExternalLink className="w-3 h-3" />
        </a>
      </div>
      {data && !data.loaded && <p className="text-xs text-rose-700">The sentence model is not loaded on the server.</p>}
      <p className="text-xs text-slate-600 mb-2">
        Raise your hands, sign the <b>whole sentence</b> without stopping, then lower your hands out of view for about a second.
        The app picks the closest sentence below. It only knows these sentences; for anything else use <b>Words</b> mode, which builds sentences word by word.
      </p>
      {browser && (
        <p className="text-[11px] text-slate-500 mb-2">
          Measured on held-out ISL-CSLTR videos at webcam speed: right {Math.round(100 * browser.top1)}%, in top 3 {Math.round(100 * browser.top3)}%.
          Same signers as training, so expect lower on a new signer until tested.
        </p>
      )}
      <div className="relative mb-2">
        <Search className="w-3.5 h-3.5 absolute left-2.5 top-2 text-slate-400" />
        <input value={q} onChange={e => setQ(e.target.value)} placeholder="Search sentences"
          className="w-full pl-8 pr-2 py-1.5 text-xs rounded-lg border border-slate-200 bg-white" />
      </div>
      <ul className="max-h-48 overflow-y-auto text-xs text-slate-700 space-y-0.5 pr-1">
        {list.map(s => <li key={s} className="px-2 py-1 rounded bg-white/70">{s}</li>)}
        {data && list.length === 0 && <li className="text-slate-400 px-2">No match.</li>}
      </ul>
    </div>
  );
}
