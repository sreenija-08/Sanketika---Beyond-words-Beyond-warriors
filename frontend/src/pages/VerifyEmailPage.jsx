import React, { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Loader2, MailCheck } from 'lucide-react';
import AuthVisualPanel from '../components/AuthVisualPanel';
import { useAuth } from '../context/AuthContext';
import { profileApi, verificationApi } from '../services/profileApi';

const btnPrimary = 'glass-btn-primary px-5 py-3 rounded-xl text-xs sm:text-sm font-extrabold inline-flex items-center space-x-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white';
const btnSecondary = 'glass-btn-secondary px-5 py-3 rounded-xl text-xs sm:text-sm font-bold inline-flex items-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]';

const TITLES = {
  expired: 'Link expired',
  replaced: 'Link no longer valid',
  invalid: 'Invalid link',
  too_many_attempts: 'Too many attempts',
};

/** Opened from the verification email. The server marks the address verified only if the token is valid. */
const VerifyEmailPage = () => {
  const [searchParams] = useSearchParams();
  const token = (searchParams.get('token') || '').trim();
  const { user, token: authToken, updateUser } = useAuth();
  const [state, setState] = useState({ phase: 'checking' });
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;     // the token is single-use: never send it twice (React dev mode runs effects twice)
    started.current = true;
    if (!token) {
      setState({ phase: 'error', code: 'invalid', message: 'This link has no verification code. Open the link from the email again, or copy the whole link into your browser.' });
      return;
    }
    (async () => {
      try {
        const r = await verificationApi.confirm(token);
        let mine = null;
        if (authToken) {
          // Signed in on this browser: read the account back from the server, so the page shows its real state.
          try { mine = await profileApi.get(); } catch { mine = null; }
          if (mine && mine.email === r.email) updateUser({ email_verified_at: mine.email_verified_at });
        }
        setState({ phase: 'done', result: r, signedInAs: mine?.email || null });
      } catch (e) {
        setState({ phase: 'error', code: e.code || (e.status === 0 ? 'unreachable' : 'error'), message: e.message });
      }
    })();
  }, [token, authToken, updateUser]);

  const signedIn = Boolean(user);
  return (
    <div className="sanketika-glass-bg min-h-screen text-white relative overflow-x-hidden flex items-center py-8 sm:py-12 px-4 sm:px-6 lg:px-8">
      <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
        <div className="absolute -top-24 -right-24 w-96 h-96 rounded-full bg-[#9D4EDD]/20 blur-3xl animate-glow-slow" />
        <div className="absolute bottom-0 -left-24 w-96 h-96 rounded-full bg-[#3C096C]/45 blur-3xl" />
      </div>
      <main className="relative z-10 max-w-6xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
        <div className="lg:col-span-6">
          <AuthVisualPanel heading="Verify Your Email Address"
            subtitle="Confirming your email shows that this address really belongs to your SANKETIKA account." />
        </div>
        <div className="lg:col-span-6 w-full max-w-md mx-auto lg:max-w-none">
          <section aria-labelledby="verify-heading" aria-live="polite" className="glass-panel rounded-[2rem] p-6 sm:p-8 space-y-6" data-testid="verify-email-result">
            <div className="flex items-center gap-3">
              <MailCheck className="w-7 h-7 text-[#E0AAFF]" aria-hidden="true" />
              <h1 id="verify-heading" className="text-2xl font-extrabold">Email verification</h1>
            </div>

            {state.phase === 'checking' && (
              <p className="flex items-center gap-2 text-sm text-[#E0AAFF]">
                <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> Checking your verification link…
              </p>
            )}

            {state.phase === 'done' && (
              <div className="space-y-4">
                <div role="status" className="rounded-2xl bg-emerald-950/60 border border-emerald-300/50 px-4 py-3.5 text-sm flex items-start space-x-2.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-300 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>
                    <strong className="font-bold">{state.result.status === 'verified' ? 'Email verified. ' : 'Already verified. '}</strong>
                    <span className="break-all">{state.result.email}</span> is confirmed for your SANKETIKA account.
                  </span>
                </div>
                {state.signedInAs && state.signedInAs !== state.result.email && (
                  <p className="text-xs text-[#E0AAFF]">This browser is signed in as a different account ({state.signedInAs}); that account was not changed.</p>
                )}
                <div className="flex flex-wrap gap-3">
                  {signedIn
                    ? <Link to="/profile" className={btnPrimary}><span>Go to My Profile</span></Link>
                    : <Link to="/login" state={{ email: state.result.email }} className={btnPrimary}><span>Log In</span></Link>}
                  <Link to="/" className={btnSecondary}>Welcome Page</Link>
                </div>
              </div>
            )}

            {state.phase === 'error' && (
              <div className="space-y-4">
                <div role="alert" className="rounded-2xl bg-rose-950/65 border border-rose-300/50 px-4 py-3.5 text-xs sm:text-sm text-white flex items-start space-x-2.5">
                  <AlertCircle className="w-4 h-4 text-rose-300 shrink-0 mt-0.5" aria-hidden="true" />
                  <span><strong className="font-bold">{TITLES[state.code] || 'Could not verify'}: </strong>{state.message}</span>
                </div>
                <p className="text-xs text-[#E0AAFF]">Your email address was not marked as verified.
                  {' '}You can send a new link from Profile → Account &amp; security.</p>
                <div className="flex flex-wrap gap-3">
                  {signedIn
                    ? <Link to="/profile#account-security" className={btnPrimary}><span>Send a New Link</span></Link>
                    : <Link to="/login" className={btnPrimary}><span>Log In to Send a New Link</span></Link>}
                  <Link to="/" className={btnSecondary}>Welcome Page</Link>
                </div>
              </div>
            )}
          </section>
        </div>
      </main>
    </div>
  );
};

export default VerifyEmailPage;
