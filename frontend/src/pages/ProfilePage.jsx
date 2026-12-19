import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  LogOut, LayoutDashboard, Video, Home, Pencil, X, Loader2, CheckCircle2, AlertTriangle, User, Mail, Phone, Languages,
  CalendarDays, ShieldCheck, KeyRound, Image as ImageIcon, Trash2, Hash, Clock, Eye, EyeOff, Info
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';
import { profileApi, verificationApi, LANGUAGE_OPTIONS, phoneError, nameError, pictureToDataUrl } from '../services/profileApi';

const NOT_PROVIDED = <span className="text-slate-400 italic">Not provided</span>;
const fmtDate = (iso) => (iso ? new Date(iso.endsWith('Z') ? iso : `${iso}Z`).toLocaleString(undefined, { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : null);
const initialsOf = (name) => (name || '?').split(' ').filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase();
const langLabel = (code) => LANGUAGE_OPTIONS.find(l => l.code === code)?.label;

const inputCls = 'w-full rounded-xl border border-[#9D4EDD]/25 bg-white px-3 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#9D4EDD] focus:border-[#9D4EDD] hc-surface';
const btnPrimary = 'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#3C096C] text-white text-sm font-bold hover:bg-[#240046] disabled:opacity-50 disabled:cursor-not-allowed hc-btn-primary';
const btnSoft = 'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#F0E4FF] text-[#3C096C] text-sm font-bold hover:bg-[#E4CCFF] disabled:opacity-50';
const cardCls = 'min-w-0 rounded-3xl border border-[#9D4EDD]/15 shadow-[0_14px_36px_rgba(60,9,108,0.08)] bg-white hc-surface';

function Avatar({ src, name, size = 'w-20 h-20 text-2xl' }) {
  return src
    ? <img src={src} alt={`Profile picture of ${name}`} className={`${size} shrink-0 rounded-2xl object-cover ring-2 ring-white/40`} />
    : <span className={`${size} shrink-0 rounded-2xl bg-gradient-to-br from-[#C77DFF] to-[#9D4EDD] text-[#17002e] flex items-center justify-center font-black`} aria-hidden="true">{initialsOf(name)}</span>;
}

function Notice({ kind, children, onClose }) {
  const ok = kind === 'success';
  const warn = kind === 'warning';
  const tone = ok ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : warn ? 'bg-amber-50 border-amber-200 text-amber-900' : 'bg-rose-50 border-rose-200 text-rose-900';
  return (
    <div role={ok || warn ? 'status' : 'alert'} className={`rounded-2xl px-4 py-3 text-sm flex items-start gap-2.5 border ${tone}`}>
      {ok ? <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" /> : <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />}
      <span className="flex-1 min-w-0 [overflow-wrap:anywhere]">{children}</span>
      {onClose && <button type="button" onClick={onClose} className="opacity-60 hover:opacity-100" aria-label="Dismiss message"><X className="w-4 h-4" /></button>}
    </div>
  );
}

function Row({ icon: Icon, label, children }) {
  return (
    <div className="flex items-start gap-3 py-3 border-b border-[#9D4EDD]/10 last:border-0">
      <Icon className="w-4 h-4 mt-0.5 shrink-0 text-[#9D4EDD]" aria-hidden="true" />
      <dt className="w-28 sm:w-32 shrink-0 text-xs font-bold uppercase tracking-wide text-slate-500 pt-0.5">{label}</dt>
      <dd className="flex-1 min-w-0 text-sm text-slate-900 break-words">{children}</dd>
    </div>
  );
}

/** Verification state comes only from the server; sending an email never shows "Verified". */
function EmailVerification({ email, verifiedAt, onVerified }) {
  const [st, setSt] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [wait, setWait] = useState(0);

  const refresh = useCallback(async (quiet = false) => {
    try {
      const s = await verificationApi.status();
      setSt(s);
      setWait(s.resend_available_in || 0);
      if (s.email_verified && !verifiedAt) onVerified();
      return s;
    } catch (e) { if (!quiet) setMsg({ kind: 'error', text: e.message }); return null; }
  }, [verifiedAt, onVerified]);

  useEffect(() => { refresh(true); }, [refresh]);
  // The link is usually opened in another tab or on a phone: re-check when the user comes back to this tab.
  useEffect(() => {
    const onFocus = () => { if (document.visibilityState === 'visible') refresh(true); };
    window.addEventListener('focus', onFocus);
    document.addEventListener('visibilitychange', onFocus);
    return () => { window.removeEventListener('focus', onFocus); document.removeEventListener('visibilitychange', onFocus); };
  }, [refresh]);
  useEffect(() => {
    if (wait <= 0) return undefined;
    const t = setTimeout(() => setWait(w => Math.max(0, w - 1)), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  const verified = Boolean(verifiedAt || st?.email_verified);
  if (verified) {
    return (
      <span className="inline-flex flex-wrap items-center gap-1 font-semibold text-emerald-700" data-testid="email-verified-yes">
        <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" /> Verified
        <span className="font-normal text-slate-500">({fmtDate(verifiedAt || st?.email_verified_at)})</span>
      </span>
    );
  }

  const send = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await verificationApi.send();
      setSt(r); setWait(r.resend_available_in || 60);
      const where = r.link_opens_at ? ` The link opens ${r.link_opens_at}.` : '';
      const localOnly = r.link_local_only
        ? ' That address works only on this computer, so open the email here (to open it on a phone, the server needs FRONTEND_URL set to an address the phone can reach).'
        : '';
      setMsg({ kind: r.link_local_only ? 'warning' : 'success', text: `A verification link was sent to ${r.sent_to}. It works once and expires in ${r.expires_minutes} minutes.${where}${localOnly} Open it to finish; this page updates when you come back.` });
    } catch (e) {
      if (e.code === 'already_verified') { onVerified(); refresh(true); return; }
      if (e.retryAfter) setWait(e.retryAfter);
      setMsg({ kind: 'error', text: e.message });
    } finally { setBusy(false); }
  };

  const checkAgain = async () => {
    setMsg(null);
    const s = await refresh();
    if (s && !s.email_verified) setMsg({ kind: 'error', text: 'Not verified yet. Open the link in the newest email, then check again.' });
  };

  const sentBefore = Boolean(st?.verification_sent_at);
  const expired = sentBefore && !st?.verification_pending;
  return (
    <div className="space-y-2" data-testid="email-verification">
      <span className="inline-flex items-center gap-1 font-semibold text-amber-700" data-testid="email-verified-no">
        <AlertTriangle className="w-3.5 h-3.5" aria-hidden="true" /> Not verified
      </span>
      {st?.verification_pending && (
        <p className="text-xs text-slate-600">Link sent {fmtDate(st.verification_sent_at)} to <span className="break-all">{email}</span>; it expires {fmtDate(st.verification_expires_at)}.</p>
      )}
      {expired && <p className="text-xs text-slate-600">The last link was sent {fmtDate(st.verification_sent_at)} and is no longer valid. Send a new one.</p>}
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" onClick={send} disabled={busy || wait > 0} className={`${btnSoft} text-left`} data-testid="send-verification">
          {busy ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <Mail className="w-4 h-4" aria-hidden="true" />}
          {sentBefore ? 'Resend Verification Email' : 'Send Verification Email'}
          {wait > 0 && !busy ? ` (${wait}s)` : ''}
        </button>
        {sentBefore && (
          <button type="button" onClick={checkAgain} className="text-xs font-bold text-[#5A189A] hover:underline" data-testid="check-verification">
            I opened the link — check again
          </button>
        )}
      </div>
      {msg && <Notice kind={msg.kind} onClose={() => setMsg(null)}>{msg.text}</Notice>}
    </div>
  );
}

function EditProfileModal({ profile, avatarSrc, onClose, onSaved }) {
  const [name, setName] = useState(profile.name || '');
  const [phone, setPhone] = useState(profile.phone || '');
  const [lang, setLang] = useState(profile.preferred_language || '');
  const [picture, setPicture] = useState(null);          // new data URL
  const [removePicture, setRemovePicture] = useState(false);
  const [touched, setTouched] = useState({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const firstField = useRef(null);

  useEffect(() => {
    firstField.current?.focus();
    const onKey = (e) => { if (e.key === 'Escape' && !saving) onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose, saving]);

  const nErr = nameError(name);
  const pErr = phoneError(phone);
  const preview = removePicture ? null : (picture || avatarSrc);

  const choosePicture = async (e) => {
    const f = e.target.files?.[0];
    e.target.value = '';
    if (!f) return;
    setError(null);
    try { setPicture(await pictureToDataUrl(f)); setRemovePicture(false); } catch (err) { setError(err.message); }
  };

  const save = async (e) => {
    e.preventDefault();
    setTouched({ name: true, phone: true });
    if (nErr || pErr || saving) return;
    setSaving(true); setError(null);
    try {
      const fields = {};
      const cleanName = name.split(/\s+/).filter(Boolean).join(' ');
      if (cleanName !== profile.name) fields.name = cleanName;
      if ((phone.trim() || null) !== (profile.phone || null)) fields.phone = phone.trim();
      if ((lang || null) !== (profile.preferred_language || null)) fields.preferred_language = lang || null;
      let latest = profile;
      if (Object.keys(fields).length) latest = await profileApi.update(fields);
      if (picture) latest = await profileApi.uploadAvatar(picture);
      else if (removePicture && profile.has_avatar) latest = await profileApi.removeAvatar();
      onSaved(latest, Object.keys(fields).length > 0 || Boolean(picture) || removePicture);
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-0 sm:p-4" role="dialog" aria-modal="true" aria-labelledby="edit-profile-title">
      <div className="absolute inset-0 bg-[#17002e]/60 backdrop-blur-sm" onClick={() => !saving && onClose()} aria-hidden="true" />
      <form onSubmit={save} noValidate className="relative w-full sm:max-w-lg max-h-[92vh] overflow-y-auto rounded-t-3xl sm:rounded-3xl bg-white shadow-2xl hc-surface">
        <div className="sanketika-glass-bg px-6 py-4 text-white flex items-center justify-between rounded-t-3xl">
          <h2 id="edit-profile-title" className="text-lg font-extrabold">Edit Profile</h2>
          <button type="button" onClick={onClose} disabled={saving} className="p-1.5 rounded-lg hover:bg-white/10" aria-label="Close"><X className="w-5 h-5" /></button>
        </div>
        <div className="px-6 py-5 space-y-5">
          {error && <Notice kind="error">{error}</Notice>}

          <div className="flex items-center gap-4">
            <Avatar src={preview} name={name || profile.name} size="w-16 h-16 text-xl" />
            <div className="flex flex-wrap gap-2">
              <label className={`${btnSoft} cursor-pointer`}>
                <ImageIcon className="w-4 h-4" aria-hidden="true" /> {preview ? 'Change picture' : 'Upload picture'}
                <input type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" onChange={choosePicture} data-testid="picture-input" />
              </label>
              {preview && (
                <button type="button" className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-sm font-semibold text-rose-700 hover:bg-rose-50" onClick={() => { setPicture(null); setRemovePicture(true); }}>
                  <Trash2 className="w-4 h-4" aria-hidden="true" /> Remove
                </button>
              )}
            </div>
          </div>
          <p className="-mt-2 text-xs text-slate-500">JPEG, PNG or WebP. It is cropped to a square and stored without its photo metadata.</p>

          <label className="block space-y-1.5">
            <span className="text-sm font-bold text-slate-800">Full name <span className="text-rose-600">*</span></span>
            <input ref={firstField} value={name} maxLength={150} onChange={e => setName(e.target.value)} onBlur={() => setTouched(t => ({ ...t, name: true }))}
                   className={inputCls} autoComplete="name" aria-invalid={Boolean(touched.name && nErr)} aria-describedby="name-err" name="name" />
            {touched.name && nErr && <span id="name-err" className="text-xs text-rose-700">{nErr}</span>}
          </label>

          <div className="space-y-1.5">
            <span className="text-sm font-bold text-slate-800">Email address</span>
            <p className="rounded-xl bg-slate-50 border border-slate-200 px-3 py-2.5 text-sm text-slate-700 break-all">{profile.email}</p>
            <span className="text-xs text-slate-500">Your sign-in email cannot be changed here: SANKETIKA cannot yet verify a new address.</span>
          </div>

          <label className="block space-y-1.5">
            <span className="text-sm font-bold text-slate-800">Phone number <span className="font-normal text-slate-500">(optional)</span></span>
            <input value={phone} onChange={e => setPhone(e.target.value)} onBlur={() => setTouched(t => ({ ...t, phone: true }))} inputMode="tel" autoComplete="tel"
                   placeholder="e.g. 98765 43210 or +91 98765 43210" className={inputCls} aria-invalid={Boolean(touched.phone && pErr)} aria-describedby="phone-err" name="phone" />
            {touched.phone && pErr && <span id="phone-err" className="text-xs text-rose-700">{pErr}</span>}
          </label>

          <label className="block space-y-1.5">
            <span className="text-sm font-bold text-slate-800">Preferred language</span>
            <select value={lang} onChange={e => setLang(e.target.value)} className={inputCls} name="preferred_language">
              <option value="">Not set</option>
              {LANGUAGE_OPTIONS.map(l => <option key={l.code} value={l.code}>{l.label}</option>)}
            </select>
            <span className="text-xs text-slate-500">Used as the app language each time you sign in.</span>
          </label>
        </div>
        <div className="px-6 py-4 border-t border-[#9D4EDD]/10 flex flex-col-reverse sm:flex-row sm:justify-end gap-2">
          <button type="button" onClick={onClose} disabled={saving} className={btnSoft}>Cancel</button>
          <button type="submit" disabled={saving} className={btnPrimary} data-testid="save-profile">
            {saving ? <><Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> Saving…</> : 'Save Changes'}
          </button>
        </div>
      </form>
    </div>
  );
}

function ChangePassword({ email }) {
  const { clearSessionOnly } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [cur, setCur] = useState(''); const [pw, setPw] = useState(''); const [pw2, setPw2] = useState('');
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const problem = !cur ? 'Enter your current password.'
    : pw.length < 8 ? 'The new password needs at least 8 characters.'
    : pw.length > 128 ? 'The new password can have at most 128 characters.'
    : pw !== pw2 ? 'The new passwords do not match.'
    : pw === cur ? 'The new password must be different from the current one.' : null;

  const submit = async (e) => {
    e.preventDefault();
    if (problem) { setError(problem); return; }
    setBusy(true); setError(null);
    try {
      await profileApi.changePassword({ currentPassword: cur, newPassword: pw, confirmPassword: pw2 });
      // The server ends every session after a password change, including this one.
      clearSessionOnly();
      navigate('/login', { replace: true, state: { passwordResetSuccess: true, email } });
    } catch (err) {
      setError(err.status === 401 ? 'Your current password is incorrect.' : err.message);
      setBusy(false);
    }
  };

  if (!open) {
    return <button type="button" className={btnSoft} onClick={() => setOpen(true)} data-testid="open-change-password"><KeyRound className="w-4 h-4" aria-hidden="true" /> Change Password</button>;
  }
  const field = (label, value, set, auto) => (
    <label className="block space-y-1">
      <span className="text-xs font-bold text-slate-700">{label}</span>
      <input type={show ? 'text' : 'password'} value={value} onChange={e => set(e.target.value)} autoComplete={auto} className={inputCls} />
    </label>
  );
  return (
    <form onSubmit={submit} noValidate className="w-full rounded-2xl border border-[#9D4EDD]/15 bg-[#FBF7FF] p-4 space-y-3" aria-label="Change password">
      {error && <Notice kind="error">{error}</Notice>}
      {field('Current password', cur, setCur, 'current-password')}
      {field('New password (at least 8 characters)', pw, setPw, 'new-password')}
      {field('Confirm new password', pw2, setPw2, 'new-password')}
      <button type="button" onClick={() => setShow(s => !s)} className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#5A189A]">
        {show ? <EyeOff className="w-3.5 h-3.5" aria-hidden="true" /> : <Eye className="w-3.5 h-3.5" aria-hidden="true" />} {show ? 'Hide passwords' : 'Show passwords'}
      </button>
      <p className="text-xs text-slate-500">After the change you are signed out everywhere and sign in again with the new password.</p>
      <div className="flex flex-wrap gap-2">
        <button type="submit" disabled={busy} className={btnPrimary}>{busy ? 'Changing…' : 'Change Password'}</button>
        <button type="button" disabled={busy} className={btnSoft} onClick={() => { setOpen(false); setCur(''); setPw(''); setPw2(''); setError(null); }}>Cancel</button>
      </div>
    </form>
  );
}

export default function ProfilePage() {
  const { user, logout, updateUser } = useAuth();
  const { setCurrentLang } = useLanguage();
  const [profile, setProfile] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [avatarSrc, setAvatarSrc] = useState(null);
  const [editing, setEditing] = useState(false);
  const [notice, setNotice] = useState(null);

  const loadAvatar = useCallback(async (p) => {
    setAvatarSrc(prev => { if (prev) URL.revokeObjectURL(prev); return null; });
    if (!p?.has_avatar) return;
    try { setAvatarSrc(await profileApi.avatarObjectUrl()); } catch { /* initials are shown instead */ }
  }, []);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      const p = await profileApi.get();
      setProfile(p);
      loadAvatar(p);
    } catch (e) { setLoadError(e.message); }
  }, [loadAvatar]);

  useEffect(() => { load(); }, [load, user?.id]);
  useEffect(() => () => { setAvatarSrc(prev => { if (prev) URL.revokeObjectURL(prev); return null; }); }, []);

  const onSaved = (p, changed) => {
    setProfile(p);
    setEditing(false);
    loadAvatar(p);
    updateUser({ name: p.name, preferred_language: p.preferred_language, avatar_updated_at: p.avatar_updated_at });
    if (p.preferred_language) setCurrentLang(p.preferred_language);
    setNotice(changed ? { kind: 'success', text: 'Your profile was saved.' } : { kind: 'success', text: 'Nothing was changed.' });
  };

  const name = profile?.name || user?.name || '';
  const email = profile?.email || user?.email || '';

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 sm:py-10 space-y-6">
      <div className="rounded-3xl overflow-hidden border border-[#9D4EDD]/15 shadow-[0_14px_36px_rgba(60,9,108,0.1)] bg-white hc-surface">
        <div className="sanketika-glass-bg px-6 sm:px-8 py-7 text-white flex flex-col sm:flex-row sm:items-center gap-5 sm:justify-between">
          <div className="flex items-center gap-4 min-w-0">
            <Avatar src={avatarSrc} name={name} />
            <div className="min-w-0">
              <span className="text-[11px] font-bold uppercase tracking-wider text-[#E0AAFF]">Authenticated Account</span>
              <h1 className="text-2xl sm:text-3xl font-extrabold mt-0.5 break-words" data-testid="profile-name">{name}</h1>
              <p className="text-sm text-[#D8B4E2] break-all" data-testid="profile-email">{email}</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 self-start sm:self-auto">
            <button type="button" onClick={() => { setNotice(null); setEditing(true); }} disabled={!profile}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-white text-[#3C096C] hover:bg-[#F0E4FF] disabled:opacity-50" data-testid="edit-profile">
              <Pencil className="w-4 h-4" aria-hidden="true" /> Edit Profile
            </button>
            <button type="button" onClick={() => logout({ redirect: true })} className="glass-btn-secondary inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold">
              <LogOut className="w-4 h-4" aria-hidden="true" /> Log Out
            </button>
          </div>
        </div>
        <div className="px-6 sm:px-8 py-5 flex flex-wrap gap-3 text-xs">
          <Link to="/dashboard" className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#3C096C] text-white font-bold hover:bg-[#240046] hc-btn-primary">
            <LayoutDashboard className="w-4 h-4" aria-hidden="true" /> Dashboard
          </Link>
          <Link to="/hub" className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#F0E4FF] text-[#3C096C] font-bold hover:bg-[#E4CCFF]">
            <Video className="w-4 h-4" aria-hidden="true" /> Open Live Communication Hub
          </Link>
          <Link to="/" className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-100 text-slate-700 font-bold hover:bg-slate-200">
            <Home className="w-4 h-4" aria-hidden="true" /> Welcome Page
          </Link>
        </div>
      </div>

      {notice && <Notice kind={notice.kind} onClose={() => setNotice(null)}>{notice.text}</Notice>}
      {loadError && (
        <div className="flex flex-col sm:flex-row sm:items-center gap-3">
          <div className="flex-1"><Notice kind="error">Your profile could not be loaded: {loadError}</Notice></div>
          <button type="button" className={btnSoft} onClick={load}>Try again</button>
        </div>
      )}

      {!profile && !loadError && (
        <div className="py-10 flex items-center justify-center gap-2 text-sm text-slate-500"><Loader2 className="w-4 h-4 animate-spin text-[#9D4EDD]" aria-hidden="true" /> Loading your profile…</div>
      )}

      {profile && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className={`${cardCls} p-6`} aria-labelledby="profile-info">
            <div className="flex items-center justify-between gap-3 mb-2">
              <h2 id="profile-info" className="text-lg font-extrabold text-[#240046]">Profile information</h2>
              <button type="button" onClick={() => { setNotice(null); setEditing(true); }} className="inline-flex items-center gap-1.5 text-xs font-bold text-[#5A189A] hover:underline">
                <Pencil className="w-3.5 h-3.5" aria-hidden="true" /> Edit
              </button>
            </div>
            <dl data-testid="profile-fields">
              <Row icon={User} label="Full name">{profile.name}</Row>
              <Row icon={Mail} label="Email">{profile.email}</Row>
              <Row icon={Phone} label="Phone">{profile.phone || NOT_PROVIDED}</Row>
              <Row icon={Languages} label="Preferred language">{langLabel(profile.preferred_language) || NOT_PROVIDED}</Row>
              <Row icon={ImageIcon} label="Profile picture">{profile.has_avatar ? 'Uploaded' : <span className="text-slate-400 italic">Not provided (initials shown)</span>}</Row>
            </dl>
          </section>

          <section className={`${cardCls} p-6 space-y-4`} aria-labelledby="account-security">
            <h2 id="account-security" className="text-lg font-extrabold text-[#240046]">Account &amp; security</h2>
            <dl>
              <Row icon={ShieldCheck} label="Status"><span className="inline-flex items-center gap-1 font-semibold text-emerald-700"><CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" /> {profile.account_status}</span></Row>
              <Row icon={Mail} label="Email verified"><EmailVerification email={profile.email} verifiedAt={profile.email_verified_at} onVerified={load} /></Row>
              <Row icon={CalendarDays} label="Member since">{fmtDate(profile.created_at)}</Row>
              <Row icon={Clock} label="Last updated">{fmtDate(profile.updated_at) || <span className="text-slate-400 italic">Not edited yet</span>}</Row>
              <Row icon={Hash} label="Account ID">{profile.id}</Row>
            </dl>
            <div className="flex flex-wrap gap-2">
              <ChangePassword email={profile.email} />
              <button type="button" onClick={() => logout({ redirect: true })} className={btnSoft}><LogOut className="w-4 h-4" aria-hidden="true" /> Log Out</button>
            </div>
            <p className="text-xs text-slate-500 flex items-start gap-1.5">
              <Info className="w-3.5 h-3.5 mt-0.5 shrink-0" aria-hidden="true" />
              Deleting an account is not available in SANKETIKA yet, so it is not offered here.
            </p>
          </section>
        </div>
      )}

      {editing && profile && <EditProfileModal profile={profile} avatarSrc={avatarSrc} onClose={() => setEditing(false)} onSaved={onSaved} />}
    </div>
  );
}
