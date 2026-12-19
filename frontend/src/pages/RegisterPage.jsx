import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  User,
  UserPlus
} from 'lucide-react';
import AuthVisualPanel from '../components/AuthVisualPanel';
import { useAuth } from '../context/AuthContext';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const RegisterPage = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const intendedFrom = location.state?.from;

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [acceptedTerms, setAcceptedTerms] = useState(false);

  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [serverError, setServerError] = useState('');
  const [successMessage, setSuccessMessage] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const validate = () => {
    const errs = {};
    const trimmedName = fullName.trim();
    const trimmedEmail = email.trim();

    if (trimmedName.length < 2) {
      errs.fullName = 'Please enter your full name (at least 2 characters).';
    }
    if (!EMAIL_REGEX.test(trimmedEmail)) {
      errs.email = 'Please enter a valid email address.';
    }
    if (password.length < 8) {
      errs.password = 'Password must be at least 8 characters long.';
    }
    if (confirmPassword !== password || !confirmPassword) {
      errs.confirmPassword = 'Passwords do not match.';
    }
    if (!acceptedTerms) {
      errs.acceptedTerms = 'Please accept the Terms of Service and Privacy Policy to continue.';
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
      const res = await register({
        name: fullName.trim(),
        email: email.trim().toLowerCase(),
        password,
        passwordConfirmation: confirmPassword
      });

      if (!res.ok) {
        setServerError(res.message || 'Could not create your account. Please try again.');
        return;
      }

      setSuccessMessage('Account created successfully! Redirecting you to Log In...');
      setTimeout(() => {
        navigate('/login', {
          replace: true,
          state: {
            email: email.trim().toLowerCase(),
            justRegistered: true,
            from: intendedFrom
          }
        });
      }, 1200);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="sanketika-glass-bg min-h-screen text-white relative overflow-x-hidden flex items-center py-8 sm:py-12 px-4 sm:px-6 lg:px-8">
      {/* Restrained Royal Purple Ambient Glows */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-20 -right-20 w-96 h-96 rounded-full bg-[#9D4EDD]/20 blur-3xl animate-glow-slow" />
        <div className="absolute bottom-0 -left-24 w-96 h-96 rounded-full bg-[#3C096C]/45 blur-3xl" />
      </div>

      <main className="relative z-10 max-w-6xl w-full mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-12 items-center">
        {/* Left Split-Screen Visual Column */}
        <div className="lg:col-span-6">
          <AuthVisualPanel
            heading="Join SANKETIKA for Inclusive ISL Communication"
            subtitle="Create your account to save conversation streams, track ISL Academy progress, practice signs, and learn with Mitra AI."
          />
        </div>

        {/* Right Split-Screen Frosted Glass Registration Card */}
        <div className="lg:col-span-6 w-full max-w-md mx-auto lg:max-w-none">
          <section
            aria-labelledby="register-heading"
            className="glass-panel rounded-[2rem] p-6 sm:p-8 space-y-6"
          >
            <div className="space-y-1.5">
              <div className="inline-flex items-center space-x-2 text-xs font-bold uppercase tracking-wider text-[#E0AAFF]">
                <UserPlus className="w-4 h-4 text-[#C77DFF]" aria-hidden="true" />
                <span>Create Account</span>
              </div>
              <h2 id="register-heading" className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Sign Up for SANKETIKA
              </h2>
              <p className="text-xs sm:text-sm text-[#D8B4E2]">
                Start your personalized Indian Sign Language accessibility experience.
              </p>
            </div>

            {/* Accessible Server Error Banner (Icon + Text, never color alone) */}
            {serverError && (
              <div
                role="alert"
                aria-live="assertive"
                className="rounded-2xl bg-rose-950/65 border border-rose-300/50 px-4 py-3 text-xs sm:text-sm text-white flex items-start space-x-2.5"
              >
                <AlertCircle className="w-4 h-4 text-rose-300 shrink-0 mt-0.5" aria-hidden="true" />
                <span>
                  <strong className="font-bold">Registration Error: </strong>
                  {serverError}
                </span>
              </div>
            )}

            {/* Accessible Success Banner */}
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
              {/* Full Name */}
              <div>
                <label htmlFor="reg-full-name" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                  Full Name
                </label>
                <div className="relative">
                  <User className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                  <input
                    id="reg-full-name"
                    name="name"
                    type="text"
                    autoComplete="name"
                    required
                    value={fullName}
                    onChange={(e) => {
                      setFullName(e.target.value);
                      if (fieldErrors.fullName) setFieldErrors((p) => ({ ...p, fullName: '' }));
                    }}
                    placeholder="e.g. Aarav Sharma"
                    aria-invalid={Boolean(fieldErrors.fullName)}
                    aria-describedby={fieldErrors.fullName ? 'reg-name-error' : undefined}
                    className="glass-input w-full rounded-xl pl-10 pr-4 py-3 text-sm"
                  />
                </div>
                {fieldErrors.fullName && (
                  <p id="reg-name-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldErrors.fullName}</span>
                  </p>
                )}
              </div>

              {/* Email Address */}
              <div>
                <label htmlFor="reg-email" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                  <input
                    id="reg-email"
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
                    aria-describedby={fieldErrors.email ? 'reg-email-error' : undefined}
                    className="glass-input w-full rounded-xl pl-10 pr-4 py-3 text-sm"
                  />
                </div>
                {fieldErrors.email && (
                  <p id="reg-email-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldErrors.email}</span>
                  </p>
                )}
              </div>

              {/* Password */}
              <div>
                <label htmlFor="reg-password" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                  <input
                    id="reg-password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    required
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (fieldErrors.password) setFieldErrors((p) => ({ ...p, password: '' }));
                    }}
                    placeholder="Minimum 8 characters"
                    aria-invalid={Boolean(fieldErrors.password)}
                    aria-describedby={fieldErrors.password ? 'reg-password-error' : 'reg-password-hint'}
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
                <p id="reg-password-hint" className="mt-1 text-[11px] text-[#E0AAFF]/75">
                  Use at least 8 characters to protect your account.
                </p>
                {fieldErrors.password && (
                  <p id="reg-password-error" role="alert" className="mt-1 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldErrors.password}</span>
                  </p>
                )}
              </div>

              {/* Confirm Password */}
              <div>
                <label htmlFor="reg-confirm-password" className="block text-xs font-bold uppercase tracking-wide text-[#E0AAFF] mb-1.5">
                  Confirm Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-[#C77DFF] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" aria-hidden="true" />
                  <input
                    id="reg-confirm-password"
                    name="password_confirmation"
                    type={showConfirmPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    required
                    value={confirmPassword}
                    onChange={(e) => {
                      setConfirmPassword(e.target.value);
                      if (fieldErrors.confirmPassword) setFieldErrors((p) => ({ ...p, confirmPassword: '' }));
                    }}
                    placeholder="Re-enter your password"
                    aria-invalid={Boolean(fieldErrors.confirmPassword)}
                    aria-describedby={fieldErrors.confirmPassword ? 'reg-confirm-error' : undefined}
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
                  <p id="reg-confirm-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldErrors.confirmPassword}</span>
                  </p>
                )}
              </div>

              {/* Terms and Privacy Checkbox */}
              <div className="pt-1">
                <label className="flex items-start space-x-2.5 cursor-pointer text-xs text-[#E0AAFF]/90 select-none">
                  <input
                    id="reg-terms"
                    type="checkbox"
                    checked={acceptedTerms}
                    onChange={(e) => {
                      setAcceptedTerms(e.target.checked);
                      if (fieldErrors.acceptedTerms) setFieldErrors((p) => ({ ...p, acceptedTerms: '' }));
                    }}
                    aria-invalid={Boolean(fieldErrors.acceptedTerms)}
                    aria-describedby={fieldErrors.acceptedTerms ? 'reg-terms-error' : undefined}
                    className="mt-0.5 w-4 h-4 rounded border-[#C77DFF] text-[#9D4EDD] bg-[#240046] focus:ring-2 focus:ring-[#E0AAFF]"
                  />
                  <span className="leading-relaxed">
                    I agree to Sanketika’s Terms of Service and Privacy Policy (conversations and
                    learning progress are securely stored in your Sanketika account).
                  </span>
                </label>
                {fieldErrors.acceptedTerms && (
                  <p id="reg-terms-error" role="alert" className="mt-1.5 text-xs text-rose-200 flex items-center space-x-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-rose-300 shrink-0" aria-hidden="true" />
                    <span>{fieldErrors.acceptedTerms}</span>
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
                    <span>Creating Account...</span>
                  </>
                ) : (
                  <>
                    <UserPlus className="w-4 h-4" aria-hidden="true" />
                    <span>Sign Up</span>
                  </>
                )}
              </button>
            </form>

            <div className="pt-2 border-t border-[#E0AAFF]/20 text-center text-xs sm:text-sm text-[#D8B4E2]">
              Already have an account?{' '}
              <Link
                to="/login"
                state={{ from: intendedFrom }}
                className="font-bold text-white hover:text-[#E0AAFF] underline decoration-[#C77DFF] underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded px-1"
              >
                Log In
              </Link>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
};

export default RegisterPage;
