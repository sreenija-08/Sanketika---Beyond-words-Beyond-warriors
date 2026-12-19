import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  LogIn,
  Mail
} from 'lucide-react';
import AuthVisualPanel from '../components/AuthVisualPanel';
import { useAuth } from '../context/AuthContext';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const LoginPage = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const prefilledEmail = location.state?.email || '';
  const justRegistered = Boolean(location.state?.justRegistered);
  const passwordResetSuccess = Boolean(location.state?.passwordResetSuccess);
  const redirectTarget =
    location.state?.from?.pathname && location.state.from.pathname.startsWith('/')
      ? location.state.from.pathname
      : '/dashboard';

  const [email, setEmail] = useState(prefilledEmail);
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);

  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const validate = () => {
    const errs = {};
    if (!EMAIL_REGEX.test(email.trim())) {
      errs.email = 'Please enter a valid email address.';
    }
    if (!password) {
      errs.password = 'Please enter your password.';
    }
    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setServerError('');
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const res = await login({
        email: email.trim().toLowerCase(),
        password,
        rememberMe
      });
      if (!res.ok) {
        setServerError(res.message || 'Invalid email or password.');
        return;
      }
      navigate(redirectTarget, { replace: true });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="sanketika-glass-bg min-h-screen text-white relative overflow-x-hidden flex items-center py-8 sm:py-12 px-4 sm:px-6 lg:px-8">
      {/* Restrained Royal Purple Ambient Glows */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-24 -left-24 w-96 h-96 rounded-full bg-[#9D4EDD]/20 blur-3xl animate-glow-slow" />
        <div className="absolute bottom-0 -right-24 w-96 h-96 rounded-full bg-[#3C096C]/45 blur-3xl" />
      </div>

      <main className="relative z-10 max-w-6xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
        {/* Left Split-Screen Visual Column */}
        <div className="lg:col-span-6">
          <AuthVisualPanel
            heading="Welcome Back to SANKETIKA"
            subtitle="Sign in to continue your Indian Sign Language communication hub, saved transcripts, and ISL Academy learning progress."
          />
        </div>

        {/* Right Split-Screen Frosted Glass Login Card */}
        <div className="lg:col-span-6 w-full max-w-md mx-auto lg:max-w-none">
          <section
            aria-labelledby="login-heading"
            className="glass-panel rounded-[2rem] p-6 sm:p-8 space-y-6"
          >
            <div className="space-y-1.5">
              <div className="inline-flex items-center space-x-2 text-xs font-bold uppercase tracking-wider text-[#E0AAFF]">
                <LogIn className="w-4 h-4 text-[#C77DFF]" aria-hidden="true" />
                <span>Secure Sign In</span>
              </div>
              <h2 id="login-heading" className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Log In to Your Account
              </h2>
              <p className="text-xs sm:text-sm text-[#D8B4E2]">
                Access the Live Communication Hub and your personalized workspace.
              </p>
            </div>

            {justRegistered && !serverError && (
              <div
                role="status"
                aria-live="polite"
                className="rounded-2xl bg-emerald-950/65 border border-emerald-300/50 px-4 py-3 text-xs sm:text-sm text-white flex items-start space-x-2.5"
              >
                <CheckCircle2 className="w-4 h-4 text-emerald-300 shrink-0 mt-0.5" aria-hidden="true" />
                <span>Account created! Enter your password below to log in.</span>
              </div>
            )}

            {passwordResetSuccess && !serverError && (
              <div
                role="status"
                aria-live="polite"
                className="rounded-2xl bg-emerald-950/65 border border-emerald-300/50 px-4 py-3 text-xs sm:text-sm text-white flex items-start space-x-2.5"
              >
                <CheckCircle2 className="w-4 h-4 text-emerald-300 shrink-0 mt-0.5" aria-hidden="true" />
                <span>Password updated successfully! Please log in with your new password.</span>
              </div>
            )}

            {serverError && (
              <div
                role="alert"
                aria-live="assertive"
                className="rounded-2xl bg-rose-950/65 border border-rose-300/50 px-4 py-3 text-xs sm:text-sm text-white flex items-start space-x-2.5"
              >
                <AlertCircle className="w-4 h-4 text-rose-300 shrink-0 mt-0.5" aria-hidden="true" />
                <span>
                  <strong className="font-bold">Sign-In Failed: </strong>
                  {serverError}
                </span>
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              {/* Email Address */}
              <div>
                <label htmlFor="login-email" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                  <input
                    id="login-email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => {
                      setEmail(e.target.value);
                      if (fieldErrors.email) setFieldErrors((p) => ({ ...p, email: '' }));
                    }}
                    placeholder="you@example.com"
                    aria-invalid={Boolean(fieldErrors.email)}
                    aria-describedby={fieldErrors.email ? 'login-email-error' : undefined}
                    className="glass-input w-full rounded-xl pl-10 pr-4 py-3 text-sm"
                  />
                </div>
                {fieldErrors.email && (
                  <p id="login-email-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldErrors.email}</span>
                  </p>
                )}
              </div>

              {/* Password */}
              <div>
                <label htmlFor="login-password" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                  <input
                    id="login-password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (fieldErrors.password) setFieldErrors((p) => ({ ...p, password: '' }));
                    }}
                    placeholder="Enter your password"
                    aria-invalid={Boolean(fieldErrors.password)}
                    aria-describedby={fieldErrors.password ? 'login-password-error' : undefined}
                    className="glass-input w-full rounded-xl pl-10 pr-11 py-3 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    aria-pressed={showPassword}
                    className="absolute right-3 top-1/2 -translate-y-1/2 p-1 rounded-lg text-[#E0AAFF] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" aria-hidden="true" /> : <Eye className="w-4 h-4" aria-hidden="true" />}
                  </button>
                </div>
                {fieldErrors.password && (
                  <p id="login-password-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldErrors.password}</span>
                  </p>
                )}
              </div>

              {/* Remember Me & Forgot Password */}
              <div className="flex items-center justify-between gap-2 pt-1">
                <label className="inline-flex items-center space-x-2 cursor-pointer text-xs text-[#E0AAFF]/90 select-none">
                  <input
                    id="login-remember"
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="w-4 h-4 rounded border-[#C77DFF] text-[#9D4EDD] bg-[#240046] focus:ring-2 focus:ring-[#E0AAFF]"
                  />
                  <span>Remember me on this device</span>
                </label>

                <Link
                  to="/forgot-password"
                  className="text-xs font-bold text-[#E0AAFF] hover:text-white underline decoration-[#C77DFF]/60 underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded px-1 py-0.5"
                >
                  Forgot Password?
                </Link>
              </div>

              <button
                type="submit"
                disabled={isSubmitting}
                className="glass-btn-primary w-full py-3.5 rounded-xl font-extrabold text-sm flex items-center justify-center space-x-2 disabled:opacity-65 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                    <span>Signing In...</span>
                  </>
                ) : (
                  <>
                    <LogIn className="w-4 h-4" aria-hidden="true" />
                    <span>Log In</span>
                  </>
                )}
              </button>
            </form>

            <div className="pt-2 border-t border-[#E0AAFF]/20 text-center text-xs sm:text-sm text-[#D8B4E2]">
              Don’t have an account?{' '}
              <Link
                to="/register"
                state={{ from: location.state?.from }}
                className="font-bold text-white hover:text-[#E0AAFF] underline decoration-[#C77DFF] underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded px-1"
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

export default LoginPage;
