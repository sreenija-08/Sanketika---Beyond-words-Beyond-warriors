import React, { useEffect, useMemo, useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
  Legend
} from 'recharts';
import { Award, Zap, TrendingUp, CheckCircle, BarChart2 } from 'lucide-react';
import { getMyProgressSummary, getMyPracticeAttempts } from '../services/api';

// Every number on this page is computed from the signed-in user's stored data (progress summary + practice attempts).
// Nothing is invented: with no data the cards show "—" and the charts show an empty-state message.

const PIE_COLORS = ['#0d9488', '#0284c7', '#e11d48', '#f59e0b', '#8b5cf6', '#64748b'];
const DAY_NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

// Timestamps from the API are naive UTC; mark them as UTC so the browser converts to the user's local day.
const toDate = (iso) => new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
const dayKey = (d) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;

function buildStats(attempts) {
  const now = new Date();
  const perDay = new Map();
  attempts.forEach((a) => {
    const k = dayKey(toDate(a.attempt_date));
    perDay.set(k, (perDay.get(k) || 0) + 1);
  });

  const weekly = [];
  for (let i = 6; i >= 0; i -= 1) {
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() - i);
    weekly.push({ day: DAY_NAMES[d.getDay()], signs: perDay.get(dayKey(d)) || 0 });
  }

  // Streak: consecutive days with at least one attempt, ending today (or yesterday, so it is not lost before the first practice of the day).
  let streak = 0;
  let cursor = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (!perDay.has(dayKey(cursor))) cursor = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() - 1);
  while (perDay.has(dayKey(cursor))) {
    streak += 1;
    cursor = new Date(cursor.getFullYear(), cursor.getMonth(), cursor.getDate() - 1);
  }

  const bySign = new Map();
  attempts.forEach((a) => {
    const e = bySign.get(a.sign_name) || { name: a.sign_name, count: 0, conf: 0 };
    e.count += 1;
    e.conf += a.confidence_score;
    bySign.set(a.sign_name, e);
  });
  const signs = [...bySign.values()].sort((x, y) => y.count - x.count);
  const mix = signs.slice(0, 6).map((s, i) => ({ name: s.name, value: s.count, color: PIE_COLORS[i % PIE_COLORS.length] }));
  const confidence = signs.slice(0, 8).map((s) => ({ name: s.name, confidence: Math.round((s.conf / s.count) * 100) }));
  const meanConfidence = attempts.length
    ? (attempts.reduce((t, a) => t + a.confidence_score, 0) / attempts.length) * 100
    : null;

  return { weekly, streak, mix, confidence, meanConfidence };
}

const Empty = ({ children }) => (
  <div className="h-full flex items-center justify-center text-center text-xs text-slate-500 px-6">{children}</div>
);

const AnalyticsDashboard = () => {
  const [summary, setSummary] = useState(null);
  const [attempts, setAttempts] = useState([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.all([getMyProgressSummary(), getMyPracticeAttempts(100)]).then(([s, a]) => {
      if (!alive) return;
      setSummary(s);
      setAttempts(Array.isArray(a) ? a : []);
      setLoaded(true);
    });
    return () => {
      alive = false;
    };
  }, []);

  const stats = useMemo(() => buildStats(attempts), [attempts]);
  const dash = '—';
  const pct = (v) => (v === null || v === undefined ? dash : `${Math.round(v)}%`);
  const hasAttempts = attempts.length > 0;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">

      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-3xl border border-slate-200 shadow-xs">
        <div>
          <div className="flex items-center space-x-2 text-xs font-bold text-teal-600 uppercase tracking-wider mb-1">
            <BarChart2 className="w-4 h-4" />
            <span>Learning & Recognition Telemetry</span>
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">
            User Progress & Practice Dashboard
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            {loaded
              ? summary
                ? 'Computed from your own saved quiz results, practised signs and lesson progress.'
                : 'Could not load your progress right now. Check that the backend is running and try again.'
              : 'Loading your saved progress…'}
          </p>
        </div>

        {/* Streak badge */}
        <div className="flex items-center space-x-3 bg-teal-50 border border-teal-200 px-4 py-3 rounded-2xl">
          <div className="w-10 h-10 rounded-xl bg-teal-600 text-white flex items-center justify-center font-black text-lg">
            🔥 {stats.streak}
          </div>
          <div>
            <span className="text-[11px] font-bold text-teal-800 uppercase block">Practice Streak</span>
            <span className="text-xs font-extrabold text-teal-950">
              {stats.streak === 1 ? '1 day' : `${stats.streak} days`}
            </span>
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">

        <div className="bg-white p-5 rounded-3xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">Signs Practised</span>
            <Zap className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-3xl font-black text-slate-900">{summary ? summary.practice_attempts : dash}</div>
          <span className="text-[11px] font-bold text-slate-500">
            {summary ? `${summary.distinct_signs_practised} different sign${summary.distinct_signs_practised === 1 ? '' : 's'}` : 'Sign in to track'}
          </span>
        </div>

        <div className="bg-white p-5 rounded-3xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">Mean Confidence</span>
            <TrendingUp className="w-4 h-4 text-teal-500" />
          </div>
          <div className="text-3xl font-black text-slate-900">{pct(stats.meanConfidence)}</div>
          <span className="text-[11px] font-bold text-slate-500">
            {hasAttempts ? `Model confidence over your last ${attempts.length} saved attempt${attempts.length === 1 ? '' : 's'}` : 'No saved attempts yet'}
          </span>
        </div>

        <div className="bg-white p-5 rounded-3xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">Lessons Completed</span>
            <CheckCircle className="w-4 h-4 text-sky-500" />
          </div>
          <div className="text-3xl font-black text-slate-900">{summary ? summary.lessons_completed : dash}</div>
          <span className="text-[11px] font-bold text-slate-500">
            {summary ? `${summary.lessons_started} started` : 'Sign in to track'}
          </span>
        </div>

        <div className="bg-white p-5 rounded-3xl border border-slate-200 shadow-xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">Best Quiz Score</span>
            <Award className="w-4 h-4 text-indigo-500" />
          </div>
          <div className="text-3xl font-black text-slate-900">{summary ? pct(summary.best_quiz_percent) : dash}</div>
          <span className="text-[11px] font-bold text-slate-500">
            {summary ? `${summary.quizzes_taken} quiz${summary.quizzes_taken === 1 ? '' : 'zes'} saved` : 'Sign in to track'}
          </span>
        </div>

      </div>

      {/* RECHARTS GRAPHS GRID */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">

        {/* Weekly Trend Bar Chart (7 Cols) */}
        <div className="lg:col-span-7 bg-white p-6 rounded-3xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-extrabold text-sm text-slate-900">Weekly Practice Activity</h3>
              <p className="text-xs text-slate-500">Recognised signs you practised in the last 7 days</p>
            </div>
            <span className="text-xs font-bold text-teal-700 bg-teal-50 px-2.5 py-1 rounded-lg">
              Signs / Day
            </span>
          </div>

          <div className="h-64">
            {hasAttempts ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.weekly}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis dataKey="day" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderRadius: '12px', color: '#fff', fontSize: '12px' }}
                  />
                  <Bar dataKey="signs" fill="#0d9488" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <Empty>No practice saved yet. Sign in, open Live Hub and recognise a sign; it will show up here.</Empty>
            )}
          </div>
        </div>

        {/* Practised signs pie (5 Cols) */}
        <div className="lg:col-span-5 bg-white p-6 rounded-3xl border border-slate-200 shadow-xs space-y-4">
          <div>
            <h3 className="font-extrabold text-sm text-slate-900">Practised Signs Mix</h3>
            <p className="text-xs text-slate-500">Your most practised signs (top 6)</p>
          </div>

          <div className="h-64 flex items-center justify-center">
            {hasAttempts ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stats.mix}
                    cx="50%"
                    cy="50%"
                    innerRadius={50}
                    outerRadius={80}
                    paddingAngle={4}
                    dataKey="value"
                  >
                    {stats.mix.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderRadius: '12px', color: '#fff', fontSize: '12px' }}
                  />
                  <Legend
                    verticalAlign="bottom"
                    height={36}
                    iconType="circle"
                    formatter={(val) => <span className="text-xs text-slate-600 font-medium">{val}</span>}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <Empty>Nothing to show yet.</Empty>
            )}
          </div>
        </div>

        {/* Confidence per sign (12 Cols) */}
        <div className="lg:col-span-12 bg-white p-6 rounded-3xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-extrabold text-sm text-slate-900">Model Confidence per Practised Sign</h3>
              <p className="text-xs text-slate-500">
                Average confidence the recogniser reported for each sign. This is model confidence, not a measured accuracy.
              </p>
            </div>
          </div>

          <div className="h-60">
            {hasAttempts ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={stats.confidence}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f1f5f9" />
                  <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} tickLine={false} />
                  <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={11} tickLine={false} unit="%" />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderRadius: '12px', color: '#fff', fontSize: '12px' }}
                  />
                  <Line
                    type="monotone"
                    dataKey="confidence"
                    stroke="#0284c7"
                    strokeWidth={3}
                    dot={{ r: 5, fill: '#0284c7' }}
                    activeDot={{ r: 7 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <Empty>Nothing to show yet.</Empty>
            )}
          </div>
        </div>

      </div>

    </div>
  );
};

export default AnalyticsDashboard;
