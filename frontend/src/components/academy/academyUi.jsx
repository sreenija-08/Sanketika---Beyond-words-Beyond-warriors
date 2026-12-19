import React from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, ArrowLeft, Loader2, AlertTriangle, ExternalLink, CheckCircle2, Circle, CircleDot, BadgeCheck, EyeOff, Info } from 'lucide-react';

// Shared look for the ISL Academy, Quizzes and My Progress pages: dark surface, lime-green accents.
export const btnPrimary = 'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-lime-400 hover:bg-lime-300 text-slate-950 text-sm font-bold transition disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-lime-200';
export const btnSecondary = 'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-white/15 bg-white/5 hover:bg-white/10 text-slate-100 text-sm font-semibold transition disabled:opacity-40 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-lime-300';
export const card = 'rounded-2xl bg-[#111a2e] border border-white/10';

export function AcademyPage({ crumbs = [], back, title, subtitle, actions, children }) {
  return (
    <div className="min-h-[calc(100vh-4rem)] bg-[#0b1220] text-slate-100" data-academy-page>
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6 sm:py-8 space-y-6">
        {(crumbs.length > 0 || back) && (
          <div className="flex flex-wrap items-center gap-3 text-xs">
            {back && (
              <Link to={back.to} className="inline-flex items-center gap-1.5 font-semibold text-lime-300 hover:text-lime-200">
                <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" /> {back.label}
              </Link>
            )}
            {crumbs.length > 0 && (
              <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1 text-slate-400">
                {crumbs.map((c, i) => (
                  <React.Fragment key={i}>
                    {i > 0 && <ChevronRight className="w-3 h-3" aria-hidden="true" />}
                    {c.to ? <Link to={c.to} className="hover:text-lime-300">{c.label}</Link> : <span className="text-slate-200" aria-current="page">{c.label}</span>}
                  </React.Fragment>
                ))}
              </nav>
            )}
          </div>
        )}
        {(title || actions) && (
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div className="min-w-0">
              {title && <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">{title}</h1>}
              {subtitle && <p className="mt-1 text-sm text-slate-400 max-w-3xl">{subtitle}</p>}
            </div>
            {actions && <div className="flex flex-wrap gap-2 shrink-0">{actions}</div>}
          </div>
        )}
        {children}
      </div>
    </div>
  );
}

export function ProgressBar({ value = 0, label, small = false }) {
  const v = Math.max(0, Math.min(100, value || 0));
  return (
    <div>
      <div className={`w-full ${small ? 'h-1.5' : 'h-2.5'} rounded-full bg-white/10 overflow-hidden`} role="progressbar" aria-valuenow={Math.round(v)} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
        <div className="h-full rounded-full bg-lime-400 transition-all" style={{ width: `${v}%` }} />
      </div>
    </div>
  );
}

const STATUS = {
  completed: { label: 'Completed', cls: 'bg-lime-400/15 text-lime-300 border-lime-400/30', Icon: CheckCircle2 },
  in_progress: { label: 'In Progress', cls: 'bg-amber-400/10 text-amber-300 border-amber-400/30', Icon: CircleDot },
  not_started: { label: 'Not Started', cls: 'bg-white/5 text-slate-400 border-white/10', Icon: Circle }
};

export function StatusBadge({ status = 'not_started' }) {
  const s = STATUS[status] || STATUS.not_started;
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[11px] font-bold ${s.cls}`} data-status={status}>
      <s.Icon className="w-3 h-3" aria-hidden="true" /> {s.label}
    </span>
  );
}

export function Loading({ text = 'Loading…' }) {
  return (
    <div className="py-16 flex items-center justify-center gap-2 text-sm text-slate-400">
      <Loader2 className="w-4 h-4 animate-spin text-lime-300" aria-hidden="true" /> {text}
    </div>
  );
}

export function ErrorBox({ message, onRetry }) {
  return (
    <div className="rounded-2xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-200 flex flex-col sm:flex-row sm:items-center gap-3 justify-between" role="alert">
      <span className="flex items-start gap-2"><AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" /> {message}</span>
      {onRetry && <button type="button" onClick={onRetry} className={btnSecondary}>Try again</button>}
    </div>
  );
}

export function EmptyState({ icon: Icon = Info, title, children, action }) {
  return (
    <div className={`${card} p-8 text-center space-y-3`} data-empty-state>
      <Icon className="w-8 h-8 mx-auto text-lime-300" aria-hidden="true" />
      <h3 className="text-base font-bold text-white">{title}</h3>
      {children && <div className="text-sm text-slate-400 max-w-xl mx-auto">{children}</div>}
      {action}
    </div>
  );
}

export function SourceList({ keys = [], sources = {}, compact = false }) {
  if (!keys.length) return null;
  return (
    <div className={`${card} p-4 space-y-2`} data-sources>
      <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
        <BadgeCheck className="w-3.5 h-3.5 text-lime-300" aria-hidden="true" /> Source{keys.length > 1 ? 's' : ''}
      </h3>
      <ul className="space-y-2">
        {keys.map(k => {
          const s = sources[k];
          if (!s) return null;
          return (
            <li key={k} className="text-xs text-slate-300 leading-relaxed">
              <a href={s.url} target="_blank" rel="noopener noreferrer" className="font-bold text-lime-300 hover:text-lime-200 inline-flex items-center gap-1">
                {s.name} <ExternalLink className="w-3 h-3" aria-hidden="true" />
              </a>
              {s.license && <span className="text-slate-500"> · {s.license}</span>}
              {!compact && <span className="block text-slate-400">{s.title}. {s.publisher}. {s.note}</span>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function VerificationLegend() {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-slate-400" aria-label="What the labels mean">
      <span className="inline-flex items-center gap-1"><BadgeCheck className="w-3.5 h-3.5 text-lime-300" aria-hidden="true" /> Sourced: real ISL recording or cited statement</span>
      <span className="inline-flex items-center gap-1"><Info className="w-3.5 h-3.5 text-amber-300" aria-hidden="true" /> Observation: what dataset glosses show, not an official rule</span>
      <span className="inline-flex items-center gap-1"><EyeOff className="w-3.5 h-3.5 text-slate-500" aria-hidden="true" /> Unavailable: no verified demonstration yet</span>
    </div>
  );
}

export function formatDateTime(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  return d.toLocaleString(undefined, { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}
