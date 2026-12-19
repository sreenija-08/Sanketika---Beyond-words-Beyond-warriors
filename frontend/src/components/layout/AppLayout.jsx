import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Menu, PanelLeftClose, PanelLeftOpen, Globe, Eye, ChevronRight } from 'lucide-react';
import Sidebar from './Sidebar';
import { useLanguage } from '../../context/LanguageContext';
import { useAuth } from '../../context/AuthContext';
import { pageInfo } from './navItems';

const COLLAPSE_KEY = 'sanketika_sidebar_collapsed';

/**
 * Authenticated app shell: left sidebar + minimal top header (title/breadcrumb, language, high contrast, user) + page content.
 * Desktop: persistent sidebar (collapsible to icons). Tablet: starts collapsed. Mobile: drawer behind the menu button.
 */
const AppLayout = ({ isHighContrast, toggleHighContrast, children }) => {
  const location = useLocation();
  const { currentLang, setCurrentLang, t } = useLanguage();
  const { user } = useAuth();

  const [collapsed, setCollapsed] = useState(() => {
    const saved = localStorage.getItem(COLLAPSE_KEY);
    if (saved !== null) return saved === '1';
    return typeof window !== 'undefined' && window.innerWidth < 1024;   // tablet: start collapsed
  });
  const [mobileOpen, setMobileOpen] = useState(false);

  const toggleCollapsed = () => setCollapsed(c => { localStorage.setItem(COLLAPSE_KEY, c ? '0' : '1'); return !c; });

  // Close the mobile drawer on navigation; scroll to an in-page section (#id) or to the top of a new page.
  useEffect(() => {
    setMobileOpen(false);
    if (location.hash) {
      const id = location.hash.slice(1);
      let tries = 0;
      const go = () => {
        const el = document.getElementById(id);
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
        else if (tries++ < 20) setTimeout(go, 100);       // the section may render after its data loads
      };
      go();
    } else {
      window.scrollTo({ top: 0 });
    }
  }, [location.pathname, location.hash]);

  useEffect(() => {
    if (!mobileOpen) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') setMobileOpen(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileOpen]);

  const info = pageInfo(location, t);
  const firstName = user?.name?.split(' ')[0] || 'Account';
  const initials = (user?.name || '?').split(' ').filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase();

  const langBtn = (code, label) => (
    <button
      type="button"
      onClick={() => setCurrentLang(code)}
      aria-pressed={currentLang === code}
      className={`px-2 py-0.5 text-xs font-bold rounded-lg transition ${
        isHighContrast
          ? currentLang === code ? 'bg-yellow-400 text-black' : 'text-white'
          : currentLang === code ? 'bg-white text-[#5A189A] shadow-sm' : 'text-[#5A189A]/70 hover:text-[#3C096C]'
      }`}
    >
      {label}
    </button>
  );

  return (
    <div className={`min-h-screen flex font-sans ${isHighContrast ? 'bg-black text-white' : 'bg-[#F7F1FD] text-slate-900'}`}>
      <a href="#main-app-content" className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[60] focus:px-4 focus:py-2 focus:rounded-xl focus:bg-white focus:text-[#240046] focus:font-bold">
        Skip to main content
      </a>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 bg-[#17002e]/60 backdrop-blur-sm md:hidden" onClick={() => setMobileOpen(false)} aria-hidden="true" />
      )}
      <Sidebar collapsed={collapsed} mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} isHighContrast={isHighContrast} />

      <div className="flex-1 min-w-0 flex flex-col">
        {/* Minimal top header */}
        <header className={`sticky top-0 z-30 border-b ${
          isHighContrast ? 'bg-black border-yellow-400' : 'bg-white/80 backdrop-blur-xl border-[#9D4EDD]/15 shadow-[0_1px_12px_rgba(60,9,108,0.06)]'
        }`}>
          <div className="h-16 px-3 sm:px-6 flex items-center gap-3">
            <button type="button" onClick={() => setMobileOpen(true)} aria-label="Open menu" aria-controls="app-sidebar" aria-expanded={mobileOpen}
                    className={`md:hidden p-2 rounded-xl ${isHighContrast ? 'text-yellow-300 hover:bg-white/10' : 'text-[#5A189A] hover:bg-[#F0E4FF]'}`}>
              <Menu className="w-5 h-5" />
            </button>
            <button type="button" onClick={toggleCollapsed} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                    className={`hidden md:inline-flex p-2 rounded-xl ${isHighContrast ? 'text-yellow-300 hover:bg-white/10' : 'text-[#5A189A] hover:bg-[#F0E4FF]'}`}>
              {collapsed ? <PanelLeftOpen className="w-5 h-5" /> : <PanelLeftClose className="w-5 h-5" />}
            </button>

            <div className="min-w-0 flex-1">
              <div className={`hidden sm:flex items-center gap-1 text-[11px] font-semibold ${isHighContrast ? 'text-yellow-300' : 'text-[#9D4EDD]'}`}>
                <span>{info.group}</span>
                {info.title && <ChevronRight className="w-3 h-3" aria-hidden="true" />}
              </div>
              <p className={`text-base sm:text-lg font-extrabold truncate leading-tight ${isHighContrast ? 'text-white' : 'text-[#240046]'}`} aria-live="polite">
                {info.title || 'SANKETIKA'}
              </p>
            </div>

            <div className={`hidden sm:flex items-center p-1 rounded-xl border ${isHighContrast ? 'border-yellow-400' : 'bg-[#F0E4FF] border-[#E4CCFF]'}`} role="group" aria-label="Language">
              <Globe className={`w-3.5 h-3.5 ml-1.5 mr-1 ${isHighContrast ? 'text-yellow-300' : 'text-[#9D4EDD]'}`} aria-hidden="true" />
              {langBtn('en', 'EN')}
              {langBtn('te', 'తెలుగు')}
              {langBtn('hi', 'हिन्दी')}
            </div>
            <select
              value={currentLang}
              onChange={e => setCurrentLang(e.target.value)}
              aria-label="Language"
              className={`sm:hidden text-xs font-bold rounded-xl px-2 py-1.5 border ${isHighContrast ? 'bg-black text-white border-yellow-400' : 'bg-[#F0E4FF] text-[#5A189A] border-[#E4CCFF]'}`}
            >
              <option value="en">EN</option>
              <option value="te">తెలుగు</option>
              <option value="hi">हिन्दी</option>
            </select>

            <button
              type="button"
              onClick={toggleHighContrast}
              title="Toggle WCAG High Contrast"
              aria-label="Toggle WCAG High Contrast"
              aria-pressed={isHighContrast}
              className={`p-2 rounded-xl border transition ${
                isHighContrast ? 'bg-yellow-400 text-black border-yellow-400' : 'bg-white text-[#5A189A] border-[#E4CCFF] hover:bg-[#F0E4FF]'
              }`}
            >
              <Eye className="w-4 h-4" />
            </button>

            <Link to="/profile" className={`flex items-center gap-2 pl-1 pr-1 sm:pr-3 py-1 rounded-full border transition ${
              isHighContrast ? 'border-yellow-400 hover:bg-white/10' : 'bg-white border-[#E4CCFF] hover:bg-[#F8F2FF]'
            }`} title="Profile">
              <span className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-black ${
                isHighContrast ? 'bg-yellow-400 text-black' : 'bg-gradient-to-br from-[#9D4EDD] to-[#3C096C] text-white'
              }`}>{initials}</span>
              <span className={`hidden sm:inline text-xs font-bold max-w-[8rem] truncate ${isHighContrast ? 'text-white' : 'text-[#3C096C]'}`}>{firstName}</span>
            </Link>
          </div>
        </header>

        <main id="main-app-content" className="flex-1 min-w-0">
          {children}
        </main>

        <footer className={`py-5 border-t text-center text-xs ${
          isHighContrast ? 'border-yellow-400 text-yellow-300 bg-black' : 'border-[#9D4EDD]/15 text-[#5A189A]/70 bg-white/60'
        }`}>
          <div className="px-4 flex flex-col sm:flex-row items-center justify-between gap-2">
            <span>Sanketika AI · Indian Sign Language Accessibility Platform</span>
            <span>ISL Curriculum · Multilingual Support (English, Telugu, Hindi)</span>
          </div>
        </footer>
      </div>
    </div>
  );
};

export default AppLayout;
