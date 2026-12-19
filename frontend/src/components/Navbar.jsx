import React from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Video, Sparkles, BookOpen, MessageSquare, BarChart2, Eye, Globe, LogIn, LogOut, UserCheck } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { useAuth } from '../context/AuthContext';

const Navbar = ({ isHighContrast, toggleHighContrast }) => {
  const { currentLang, setCurrentLang, t } = useLanguage();
  const { isAuthenticated, user, logout } = useAuth();

  return (
    <header className={`sticky top-0 z-50 transition-colors border-b ${
      isHighContrast ? 'bg-black border-yellow-400 text-white' : 'bg-white/95 backdrop-blur-md border-slate-200 text-slate-800'
    }`}>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          
          {/* Logo & Brand */}
          <Link to="/" className="flex items-center space-x-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500 rounded-xl pr-1">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-teal-600 to-teal-400 flex items-center justify-center text-white shadow-md font-extrabold text-xl">
              सं
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <span className="font-extrabold text-lg tracking-tight bg-gradient-to-r from-teal-700 to-sky-600 bg-clip-text text-transparent">
                  SANKETIKA
                </span>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-teal-100 text-teal-800 border border-teal-200">
                  AI 2.0
                </span>
              </div>
              <p className="text-[11px] text-slate-500 hidden sm:block font-medium">
                {t('brandSubtitle')}
              </p>
            </div>
          </Link>

          {/* Navigation Tabs */}
          <nav className="hidden md:flex items-center space-x-1 p-1 bg-slate-100 rounded-2xl border border-slate-200">
            <NavLink
              to="/hub"
              className={({ isActive }) =>
                `px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 ${
                  isActive ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`
              }
            >
              <Video className="w-3.5 h-3.5 text-teal-600" />
              <span>{t('liveHub')}</span>
            </NavLink>

            <NavLink
              to="/scenarios"
              className={({ isActive }) =>
                `px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 ${
                  isActive ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`
              }
            >
              <Sparkles className="w-3.5 h-3.5 text-sky-600" />
              <span>{t('scenarios')}</span>
            </NavLink>

            <NavLink
              to="/academy"
              className={({ isActive }) =>
                `px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 ${
                  isActive ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`
              }
            >
              <BookOpen className="w-3.5 h-3.5 text-emerald-600" />
              <span>{t('academy')}</span>
            </NavLink>

            <NavLink
              to="/assistant"
              className={({ isActive }) =>
                `px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 ${
                  isActive ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`
              }
            >
              <MessageSquare className="w-3.5 h-3.5 text-indigo-600" />
              <span>{t('aiAssistant')}</span>
            </NavLink>

            <NavLink
              to="/analytics"
              className={({ isActive }) =>
                `px-3.5 py-1.5 rounded-xl text-xs font-bold transition flex items-center space-x-1.5 ${
                  isActive ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`
              }
            >
              <BarChart2 className="w-3.5 h-3.5 text-amber-600" />
              <span>{t('analytics')}</span>
            </NavLink>
          </nav>

          {/* Accessibility, Language & Auth Controls */}
          <div className="flex items-center space-x-2">
            
            {/* Trilingual Selector */}
            <div className="flex items-center bg-slate-100 p-1 rounded-xl border border-slate-200">
              <Globe className="w-3.5 h-3.5 text-slate-500 ml-1.5 mr-1" />
              <button
                onClick={() => setCurrentLang('en')}
                className={`px-2 py-0.5 text-xs font-bold rounded-lg transition ${
                  currentLang === 'en' ? 'bg-white text-teal-700 shadow-xs' : 'text-slate-500'
                }`}
              >
                EN
              </button>
              <button
                onClick={() => setCurrentLang('te')}
                className={`px-2 py-0.5 text-xs font-bold rounded-lg transition ${
                  currentLang === 'te' ? 'bg-white text-teal-700 shadow-xs' : 'text-slate-500'
                }`}
              >
                తెలుగు
              </button>
              <button
                onClick={() => setCurrentLang('hi')}
                className={`px-2 py-0.5 text-xs font-bold rounded-lg transition ${
                  currentLang === 'hi' ? 'bg-white text-teal-700 shadow-xs' : 'text-slate-500'
                }`}
              >
                हिन्दी
              </button>
            </div>

            {/* High Contrast Mode Toggle */}
            <button
              onClick={toggleHighContrast}
              title="Toggle WCAG High Contrast"
              aria-label="Toggle WCAG High Contrast"
              className={`p-2 rounded-xl text-xs font-bold border flex items-center space-x-1.5 transition ${
                isHighContrast
                  ? 'bg-yellow-400 text-black border-yellow-400'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-100'
              }`}
            >
              <Eye className="w-4 h-4" />
            </button>

            {isAuthenticated ? (
              <div className="hidden sm:flex items-center space-x-1.5">
                <Link
                  to="/profile"
                  className="px-2.5 py-1.5 rounded-xl bg-teal-50 border border-teal-200 text-teal-800 text-xs font-bold inline-flex items-center space-x-1 hover:bg-teal-100"
                >
                  <UserCheck className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>{user?.name?.split(' ')[0] || 'Account'}</span>
                </Link>
                <button
                  type="button"
                  onClick={() => logout({ redirect: true })}
                  title="Log Out"
                  aria-label="Log Out"
                  className="px-2.5 py-1.5 rounded-xl bg-white border border-slate-200 text-slate-700 hover:bg-rose-50 hover:text-rose-700 hover:border-rose-200 text-xs font-bold inline-flex items-center space-x-1 transition"
                >
                  <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
                  <span className="hidden lg:inline">Logout</span>
                </button>
              </div>
            ) : (
              <Link
                to="/login"
                className="hidden sm:inline-flex items-center space-x-1 px-3 py-1.5 rounded-xl bg-[#3C096C] text-white text-xs font-bold hover:bg-[#240046] transition"
              >
                <LogIn className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Log In</span>
              </Link>
            )}

          </div>

        </div>
      </div>
    </header>
  );
};

export default Navbar;
