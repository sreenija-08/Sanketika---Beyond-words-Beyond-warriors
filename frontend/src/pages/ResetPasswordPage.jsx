import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Lock,
  ShieldCheck
} from 'lucide-react';
import AuthVisualPanel from '../components/AuthVisualPanel';
import { useAuth } from '../context/AuthContext';
import { submitResetPassword, verifyResetToken } from '../services/api';

function getPasswordStrength(pw) {
  if (!pw) return { label: 'Enter password', score: 0, barClass: 'w-0 bg-slate-500' };
  let score = 0;
  if (pw.length >= 8) score++;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score++;
  if (/\d/.test(pw)) score++;
  if (/[^A-Za-z0-9]/.test(pw)) score++;

  if (score <= 1) return { label: 'Weak — add uppercase, numbers, or symbols', score: 1, barClass: 'w-1/4 bg-rose-400' };
  if (score === 2) return { label: 'Fair — add numbers or symbols', score: 2, barClass: 'w-2/4 bg-amber-300' };
  if (score === 3) return { label: 'Good password', score: 3, barClass: 'w-3/4 bg-[#C77DFF]' };
  return { label: 'Strong password', score: 4, barClass: 'w-full bg-emerald-400' };
}

const ResetPasswordPage = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { clearSessionOnly } = useAuth();
  const token = (searchParams.get('token') || '').trim();

  const [isVerifying, setIsVerifying] = useState(true);
  const [tokenValid, setTokenValid] = useState(false);
  const [tokenError, setTokenError] = useState('');

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    const check = async () => {
      if (!token) {
        if (active) {
          setTokenValid(false);
          setTokenError('No password reset token was found in this link.');
          setIsVerifying(false);
        }
        return;
      }
      const res = await verifyResetToken(token);
      if (!active) return;
      setTokenValid(Boolean(res.valid));
      setTokenError(res.valid ? '' : (res.message || 'Invalid or expired password reset link.'));
      setIsVerifying(false);
    };
    check();
    return () => {
      active = false;
    };
  }, [token]);

  const validate = () => {
    const errs = {};
    if (newPassword.length < 8) {
      errs.newPassword = 'New password must be at least 8 characters long.';
    }
    if (!confirmPassword || confirmPassword !== newPassword) {
      errs.confirmPassword = 'Passwords do not match.';
    }
    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setServerError('');
    setSuccessMessage('');

    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const res = await submitResetPassword({
        token,
        new_password: newPassword,
        new_password_confirmation: confirmPassword
      });
      if (!res.ok) {
        setServerError(res.message || 'Could not reset password.');
        return;
      }

      clearSessionOnly();
      setSuccessMessage(
        res.message || 'Password updated successfully! Redirecting you to Log In...'
      );
      setTimeout(() => {
        navigate('/login', {
          replace: true,
          state: { passwordResetSuccess: true }
        });
      }, 1300);
    } finally {
      setIsSubmitting(false);
    }
  };

  const strength = getPasswordStrength(newPassword);

  return (
    <div className="sanketika-glass-bg min-h-screen text-white relative overflow-x-hidden flex items-center py-8 sm:py-12 px-4 sm:px-6 lg:px-8">
      <div className="pointer-events-none fixed inset-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-24 -right-24 w-96 h-96 rounded-full bg-[#9D4EDD]/20 blur-3xl animate-glow-slow" />
        <div className="absolute bottom-0 -left-24 w-96 h-96 rounded-full bg-[#3C096C]/45 blur-3xl" />
      </div>

      <main className="relative z-10 max-w-6xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
        <div className="lg:col-span-6">
          <AuthVisualPanel
            heading="Set a New Password for SANKETIKA"
            subtitle="Choose a strong password. Existing sessions will be signed out automatically once your password is updated."
          />
        </div>

        <div className="lg:col-span-6 w-full max-w-md mx-auto lg:max-w-none">
          <section
            aria-labelledby="reset-heading"
            className="glass-panel rounded-[2rem] p-6 sm:p-8 space-y-6"
          >
            <div className="space-y-1.5">
              <div className="inline-flex items-center space-x-2 text-xs font-bold uppercase tracking-wider text-[#E0AAFF]">
                <KeyRound className="w-4 h-4 text-[#C77DFF]" aria-hidden="true" />
                <span>Secure Password Reset</span>
              </div>
              <h2 id="reset-heading" className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Reset Password
              </h2>
            </div>

            {isVerifying ? (
              <div className="py-10 flex flex-col items-center justify-center space-y-3 text-[#E0AAFF]">
                <Loader2 className="w-7 h-7 animate-spin text-[#C77DFF]" aria-hidden="true" />
                <p className="text-sm font-medium">Verifying your reset link...</p>
              </div>
            ) : !tokenValid ? (
              <div className="space-y-4">
                <div
                  role="alert"
                  className="rounded-2xl bg-rose-950/65 border border-rose-300/50 px-4 py-3.5 text-xs sm:text-sm text-white flex items-start space-x-2.5"
                >
                  <AlertCircle className="w-4 h-4 text-rose-300 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>
                    <strong className="font-bold">Invalid or Expired Link: </strong>
                    {tokenError}
                  </span>
                </div>
                <div className="flex flex-wrap gap-3">
                  <Link
                    to="/forgot-password"
                    className="glass-btn-primary px-5 py-3 rounded-xl text-xs sm:text-sm font-extrabold inline-flex items-center space-x-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
                  >
                    <span>Request a New Reset Link</span>
                  </Link>
                  <Link
                    to="/login"
                    className="glass-btn-secondary px-5 py-3 rounded-xl text-xs sm:text-sm font-bold inline-flex items-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                  >
                    Back to Log In
                  </Link>
                </div>
              </div>
            ) : (
              <>
                {serverError && (
                  <div
                    role="alert"
                    aria-live="assertive"
                    className="rounded-2xl bg-rose-950/65 border border-rose-300/50 px-4 py-3 text-xs sm:text-sm text-white flex items-start space-x-2.5"
                  >
                    <AlertCircle className="w-4 h-4 text-rose-300 shrink-0 mt-0.5" aria-hidden="true" />
                    <span>
                      <strong className="font-bold">Reset Failed: </strong>
                      {serverError}
                    </span>
                  </div>
                )}

                {successMessage && (
                  <div
                    role="status"
                    aria-live="polite"
                    className="rounded-2xl bg-emerald-950/65 border border-emerald-300/50 px-4 py-3 text-xs sm:text-sm text-white flex items-start space-x-2.5"
                  >
                    <CheckCircle2 className="w-4 h-4 text-emerald-300 shrink-0 mt-0.5" aria-hidden="true" />
                    <span>{successMessage}</span>
                  </div>
                )}

                <form onSubmit={handleSubmit} noValidate className="space-y-4">
                  {/* New Password */}
                  <div>
                    <label htmlFor="reset-new-password" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                      New Password
                    </label>
                    <div className="relative">
                      <Lock className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                      <input
                        id="reset-new-password"
                        name="new_password"
                        type={showNewPassword ? 'text' : 'password'}
                        autoComplete="new-password"
                        required
                        value={newPassword}
                        onChange={(e) => {
                          setNewPassword(e.target.value);
                          if (fieldErrors.newPassword) setFieldErrors((p) => ({ ...p, newPassword: '' }));
                        }}
                        placeholder="Minimum 8 characters"
                        aria-invalid={Boolean(fieldErrors.newPassword)}
                        aria-describedby={fieldErrors.newPassword ? 'reset-new-error' : 'reset-strength-label'}
                        className="glass-input w-full rounded-xl pl-10 pr-11 py-3 text-sm"
                      />
                      <button
                        type="button"
                        onClick={() => setShowNewPassword((prev) => !prev)}
                        aria-label={showNewPassword ? 'Hide new password' : 'Show new password'}
                        aria-pressed={showNewPassword}
                        className="absolute right-3 top-1/2 -translate-y-1/2 p-1 rounded-lg text-[#E0AAFF] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                      >
                        {showNewPassword ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}
                      </button>
                    </div>

                    {/* Password Strength Indicator */}
                    <div className="mt-2 space-y-1">
                      <div className="h-1.5 w-full rounded-full bg-white/15 overflow-hidden">
                        <div className={`h-full transition-all duration-300 ${strength.barClass}`} />
                      </div>
                      <p id="reset-strength-label" className="text-[11px] text-[#D8B4E2]">
                        {strength.label}
                      </p>
                    </div>

                    {fieldErrors.newPassword && (
                      <p id="reset-new-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                        <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                        <span>{fieldErrors.newPassword}</span>
                      </p>
                    )}
                  </div>

                  {/* Confirm Password */}
                  <div>
                    <label htmlFor="reset-confirm-password" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                      Confirm Password
                    </label>
                    <div className="relative">
                      <Lock className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                      <input
                        id="reset-confirm-password"
                        name="new_password_confirmation"
                        type={showConfirmPassword ? 'text' : 'password'}
                        autoComplete="new-password"
                        required
                        value={confirmPassword}
                        onChange={(e) => {
                          setConfirmPassword(e.target.value);
                          if (fieldErrors.confirmPassword) setFieldErrors((p) => ({ ...p, confirmPassword: '' }));
                        }}
                        placeholder="Re-enter your new password"
                        aria-invalid={Boolean(fieldErrors.confirmPassword)}
                        aria-describedby={fieldErrors.confirmPassword ? 'reset-confirm-error' : undefined}
                        className="glass-input w-full rounded-xl pl-10 pr-11 py-3 text-sm"
                      />
                      <button
                        type="button"
                        onClick={() => setShowConfirmPassword((prev) => !prev)}
                        aria-label={showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'}
                        aria-pressed={showConfirmPassword}
                        className="absolute right-3 top-1/2 -translate-y-1/2 p-1 rounded-lg text-[#E0AAFF] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                      >
                        {showConfirmPassword ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}
                      </button>
                    </div>
                    {fieldErrors.confirmPassword && (
                      <p id="reset-confirm-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                        <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                        <span>{fieldErrors.confirmPassword}</span>
                      </p>
                    )}
                  </div>

                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="glass-btn-primary w-full py-3.5 rounded-xl font-extrabold text-sm flex items-center justify-center space-x-2 disabled:opacity-65 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
                  >
                    {isSubmitting ? (
                      <>
                        <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                        <span>Updating Password...</span>
                      </>
                    ) : (
                      <>
                        <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                        <span>Reset Password</span>
                      </>
                    )}
                  </button>
                </form>
              </>
            )}
          </section>
        </div>
      </main>
    </div>
  );
};

export default ResetPasswordPage;
