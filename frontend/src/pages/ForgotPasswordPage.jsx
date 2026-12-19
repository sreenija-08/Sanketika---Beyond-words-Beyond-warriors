import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  KeyRound,
  Loader2,
  Mail,
  Send
} from 'lucide-react';
import AuthVisualPanel from '../components/AuthVisualPanel';
import { requestForgotPassword } from '../services/api';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const ForgotPasswordPage = () => {
  const [email, setEmail] = useState('');
  const [fieldError, setFieldError] = useState('');
  const [serverError, setServerError] = useState('');
  const [serverErrorTitle, setServerErrorTitle] = useState('Email Delivery Unavailable');
  const [successMessage, setSuccessMessage] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setFieldError('');
    setServerError('');
    setServerErrorTitle('Email Delivery Unavailable');
    setSuccessMessage('');

    const trimmed = email.trim().toLowerCase();
    if (!EMAIL_REGEX.test(trimmed)) {
      setFieldError('Please enter a valid registered email address.');
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await requestForgotPassword({ email: trimmed });
      if (!res.ok) {
        if (res.statusCode === 503 && /smtp|not configured/i.test(res.message || '')) {
          setServerErrorTitle('SMTP Configuration Required');
        } else if (res.statusCode === 503 && /database/i.test(res.message || '')) {
          setServerErrorTitle('Service Temporarily Unavailable');
        } else if (res.statusCode === 429) {
          setServerErrorTitle('Too Many Requests');
        } else {
          setServerErrorTitle('Email Delivery Unavailable');
        }
        setServerError(
          res.message ||
            'Unable to send password reset email. Please verify email server configuration.'
        );
        return;
      }
      setSuccessMessage(
        res.message ||
          'If an account with that email address exists, a password reset link has been sent.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="sanketika-glass-bg min-h-screen text-white relative overflow-x-hidden flex items-center py-8 sm:py-12 px-4 sm:px-6 lg:px-8">
      <div className="pointer-events-none fixed inset-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-24 -left-24 w-96 h-96 rounded-full bg-[#9D4EDD]/20 blur-3xl animate-glow-slow" />
        <div className="absolute bottom-0 -right-24 w-96 h-96 rounded-full bg-[#3C096C]/45 blur-3xl" />
      </div>

      <main className="relative z-10 max-w-6xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
        <div className="lg:col-span-6">
          <AuthVisualPanel
            heading="Recover Access to SANKETIKA"
            subtitle="Enter your registered email address and we will verify delivery through our configured SMTP mail service."
          />
        </div>

        <div className="lg:col-span-6 w-full max-w-md mx-auto lg:max-w-none">
          <section
            aria-labelledby="forgot-heading"
            className="glass-panel rounded-[2rem] p-6 sm:p-8 space-y-6"
          >
            <div className="space-y-1.5">
              <div className="inline-flex items-center space-x-2 text-xs font-bold uppercase tracking-wider text-[#E0AAFF]">
                <KeyRound className="w-4 h-4 text-[#C77DFF]" aria-hidden="true" />
                <span>Password Recovery</span>
              </div>
              <h2 id="forgot-heading" className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Forgot Password?
              </h2>
              <p className="text-xs sm:text-sm text-[#D8B4E2]">
                Enter your email address below to receive a single-use password reset link.
              </p>
            </div>

            {serverError && (
              <div
                role="alert"
                aria-live="assertive"
                className="rounded-2xl bg-rose-950/65 border border-rose-300/50 px-4 py-3 text-xs sm:text-sm text-white flex items-start space-x-2.5"
              >
                <AlertCircle className="w-4 h-4 text-rose-300 shrink-0 mt-0.5" aria-hidden="true" />
                <span>
                  <strong className="font-bold">{serverErrorTitle}: </strong>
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
              <div>
                <label htmlFor="forgot-email" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                  Registered Email Address
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                  <input
                    id="forgot-email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => {
                      setEmail(e.target.value);
                      if (fieldError) setFieldError('');
                    }}
                    placeholder="you@example.com"
                    aria-invalid={Boolean(fieldError)}
                    aria-describedby={fieldError ? 'forgot-email-error' : undefined}
                    className="glass-input w-full rounded-xl pl-10 pr-4 py-3 text-sm"
                  />
                </div>
                {fieldError && (
                  <p id="forgot-email-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldError}</span>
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
                    <span>Sending Reset Link...</span>
                  </>
                ) : (
                  <>
                    <Send className="w-4 h-4" aria-hidden="true" />
                    <span>Send Reset Link</span>
                  </>
                )}
              </button>
            </form>

            <div className="pt-2 border-t border-[#E0AAFF]/20 flex items-center justify-between text-xs sm:text-sm text-[#D8B4E2]">
              <Link
                to="/login"
                className="inline-flex items-center space-x-1.5 font-bold text-white hover:text-[#E0AAFF] underline decoration-[#C77DFF] underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded px-1"
              >
                <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Back to Log In</span>
              </Link>
              <Link
                to="/register"
                className="font-semibold text-[#E0AAFF] hover:text-white underline decoration-[#C77DFF]/60 underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded px-1"
              >
                Create Account
              </Link>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
};

export default ForgotPasswordPage;
