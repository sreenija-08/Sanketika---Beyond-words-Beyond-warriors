import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  Hand,
  LogIn,
  LogOut,
  MessageSquareText,
  Sparkles,
  UserCheck,
  Video
} from 'lucide-react';
import IslHeroIllustration from '../components/IslHeroIllustration';
import { useAuth } from '../context/AuthContext';

const FEATURES = [
  {
    icon: Hand,
    title: 'Two-Hand ISL Vision',
    description:
      'Tracks 21 landmarks on both left and right hands in real time, handling one-handed and two-handed Indian Sign Language cleanly.'
  },
  {
    icon: MessageSquareText,
    title: 'Two-Way Visual & Voice Bridge',
    description:
      'Converts recognized signs into clear English, Telugu, and Hindi captions with speech synthesis, plus Whisper voice-to-text responses.'
  },
  {
    icon: BookOpen,
    title: 'ISL Academy & Mitra AI',
    description:
      'Learn standardized ISL fingerspelling, grammar non-manual markers, and real-life scenarios grounded in the built-in curriculum.'
  }
];

const LandingPage = () => {
  const { isAuthenticated, user, logout } = useAuth();
  const navigate = useNavigate();

  const handleExploreHub = () => {
    if (isAuthenticated) {
      navigate('/hub');
    } else {
      navigate('/login', { state: { from: { pathname: '/hub' } } });
    }
  };

  return (
    <div className="sanketika-glass-bg min-h-screen text-white relative overflow-x-hidden flex flex-col">
      {/* Subtle Restrained Royal Purple Orbs & Minimal Floating Particles */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden" aria-hidden="true">
        <div className="absolute -top-24 -left-24 w-96 h-96 rounded-full bg-[#3C096C]/45 blur-3xl animate-glow-slow" />
        <div className="absolute top-1/3 -right-28 w-[26rem] h-[26rem] rounded-full bg-[#9D4EDD]/16 blur-3xl animate-glow-slow" />
        <div className="absolute bottom-0 left-1/3 w-80 h-80 rounded-full bg-[#C77DFF]/12 blur-3xl" />
        <span className="absolute top-24 left-[18%] w-1.5 h-1.5 rounded-full bg-[#E0AAFF]/45 animate-float-slow" />
        <span className="absolute top-52 right-[22%] w-2 h-2 rounded-full bg-[#C77DFF]/35 animate-float-slow" />
        <span className="absolute bottom-32 left-[12%] w-1.5 h-1.5 rounded-full bg-[#D8B4E2]/40 animate-float-slow" />
      </div>

      {/* Skip Link for Keyboard & Screen Reader Users */}
      <a
        href="#main-landing-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-xl focus:bg-white focus:text-[#240046] focus:font-bold"
      >
        Skip to main content
      </a>

      {/* Balanced Frosted Glass Top Bar */}
      <header className="relative z-20 border-b border-[#E0AAFF]/15 bg-[#240046]/45 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 min-h-[4.5rem] py-3 flex items-center justify-between gap-4">
          <Link
            to="/"
            className="flex items-center space-x-2.5 sm:space-x-3 min-w-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded-xl pr-1"
          >
            <div className="w-9 h-9 sm:w-10 sm:h-10 shrink-0 rounded-xl bg-gradient-to-tr from-[#3C096C] via-[#9D4EDD] to-[#E0AAFF] flex items-center justify-center text-white font-black text-lg sm:text-xl shadow-[0_6px_18px_rgba(36,0,70,0.45)] border border-[#E0AAFF]/25">
              सं
            </div>
            <div className="min-w-0">
              <div className="flex items-center space-x-2">
                <span className="font-extrabold text-base sm:text-lg tracking-tight text-white truncate">
                  SANKETIKA
                </span>
                <span className="hidden sm:inline-flex text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#E0AAFF]/15 text-[#E0AAFF] border border-[#E0AAFF]/25">
                  ISL AI
                </span>
              </div>
              <p className="text-[11px] text-[#D8B4E2] hidden sm:block">
                Beyond Words. Beyond Barriers.
              </p>
            </div>
          </Link>

          <div className="flex items-center space-x-2 sm:space-x-3 shrink-0">
            {isAuthenticated ? (
              <>
                <Link
                  to="/profile"
                  className="hidden sm:inline-flex items-center space-x-1.5 px-3 py-2 rounded-xl glass-panel-soft text-xs font-semibold text-[#E0AAFF] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                >
                  <UserCheck className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{user?.name?.split(' ')[0] || 'Account'}</span>
                </Link>
                <button
                  type="button"
                  onClick={() => navigate('/hub')}
                  className="px-3 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-bold glass-btn-primary inline-flex items-center space-x-1.5 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
                >
                  <Video className="w-4 h-4" aria-hidden="true" />
                  <span>Open Live Hub</span>
                </button>
                <button
                  type="button"
                  onClick={() => logout({ redirect: true })}
                  aria-label="Log out of your account"
                  className="p-2 rounded-xl glass-btn-secondary text-[#E0AAFF] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                >
                  <LogOut className="w-4 h-4" aria-hidden="true" />
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-2.5 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-bold glass-btn-secondary inline-flex items-center space-x-1 sm:space-x-1.5 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                >
                  <LogIn className="w-3.5 h-3.5 hidden sm:inline" aria-hidden="true" />
                  <span>Log In</span>
                </Link>
                <Link
                  to="/register"
                  className="px-3 sm:px-5 py-2 rounded-xl text-xs sm:text-sm font-extrabold glass-btn-primary inline-flex items-center space-x-1 sm:space-x-1.5 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
                >
                  <span>Get Started</span>
                  <ArrowRight className="w-3.5 h-3.5 sm:w-4 sm:h-4" aria-hidden="true" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Main Split-Screen Hero + Feature Preview */}
      <main id="main-landing-content" className="relative z-10 flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 flex flex-col justify-center space-y-14">
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-8 items-center">
          {/* Left Hero Copy & CTAs */}
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center space-x-2 px-3.5 py-1.5 rounded-full glass-panel-soft text-xs font-bold uppercase tracking-wider text-[#E0AAFF]">
              <Sparkles className="w-3.5 h-3.5 text-[#C77DFF]" aria-hidden="true" />
              <span>Beyond Words. Beyond Barriers.</span>
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight text-white leading-[1.08]">
              Communication{' '}
              <span className="bg-gradient-to-r from-[#E0AAFF] via-[#C77DFF] to-[#9D4EDD] bg-clip-text text-transparent">
                Without Barriers.
              </span>
            </h1>

            <p className="text-base sm:text-lg text-[#D8B4E2] max-w-xl leading-relaxed">
              SANKETIKA is an AI-powered Indian Sign Language (ISL) communication and learning
              platform connecting Deaf, hard-of-hearing, and hearing people through real-time
              two-hand sign recognition, multilingual visual captions, speech synthesis, and
              knowledge-base-grounded education.
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="flex flex-wrap items-center gap-3.5 pt-2">
              <Link
                to={isAuthenticated ? '/hub' : '/register'}
                className="px-7 py-3.5 rounded-2xl text-sm sm:text-base font-extrabold glass-btn-primary inline-flex items-center space-x-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
              >
                <span>{isAuthenticated ? 'Launch Live Hub' : 'Get Started'}</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>

              {!isAuthenticated && (
                <Link
                  to="/login"
                  className="px-7 py-3.5 rounded-2xl text-sm sm:text-base font-bold glass-btn-secondary inline-flex items-center space-x-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]"
                >
                  <LogIn className="w-4 h-4" aria-hidden="true" />
                  <span>Log In</span>
                </Link>
              )}

              <button
                type="button"
                onClick={handleExploreHub}
                className="px-4 py-3 text-sm font-semibold text-[#D8B4E2] hover:text-white underline decoration-[#C77DFF]/60 underline-offset-4 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] rounded-lg"
              >
                Explore Live Communication Hub →
              </button>
            </div>

            {/* Concise Accessibility Chips */}
            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-3 text-xs font-medium text-[#D8B4E2]">
              <span className="inline-flex items-center space-x-1.5">
                <span className="w-2 h-2 rounded-full bg-[#C77DFF]" aria-hidden="true" />
                <span>English · తెలుగు · हिन्दी</span>
              </span>
              <span className="inline-flex items-center space-x-1.5">
                <span className="w-2 h-2 rounded-full bg-[#E0AAFF]" aria-hidden="true" />
                <span>1-Hand & 2-Hand ISL Tracking</span>
              </span>
              <span className="inline-flex items-center space-x-1.5">
                <span className="w-2 h-2 rounded-full bg-[#9D4EDD]" aria-hidden="true" />
                <span>Whisper STT & Voice Output</span>
              </span>
            </div>
          </div>

          {/* Right ISL Hero Artwork */}
          <div className="lg:col-span-6">
            <IslHeroIllustration />
          </div>
        </section>

        {/* Subtle Accessibility-Focused Feature Preview */}
        <section aria-labelledby="accessibility-features-heading" className="space-y-4">
          <h2 id="accessibility-features-heading" className="sr-only">
            Key Accessibility Capabilities
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {FEATURES.map(({ icon: Icon, title, description }) => (
              <div
                key={title}
                className="glass-panel-soft rounded-3xl p-6 space-y-3 hover:border-[#E0AAFF]/35 transition"
              >
                <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-[#3C096C]/70 to-[#9D4EDD]/45 border border-[#E0AAFF]/25 flex items-center justify-center">
                  <Icon className="w-5 h-5 text-[#E0AAFF]" aria-hidden="true" />
                </div>
                <h3 className="text-base font-bold text-white">{title}</h3>
                <p className="text-sm text-[#D8B4E2] leading-relaxed">{description}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="relative z-10 border-t border-[#E0AAFF]/15 bg-[#240046]/55 backdrop-blur-md py-5 px-4">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-[#D8B4E2]">
          <span>SANKETIKA · AI-Powered Indian Sign Language Communication & Learning Platform</span>
          <span>WCAG Accessibility Focused · English · తెలుగు · हिन्दी</span>
        </div>
      </footer>
    </div>
  );
};

export default LandingPage;
