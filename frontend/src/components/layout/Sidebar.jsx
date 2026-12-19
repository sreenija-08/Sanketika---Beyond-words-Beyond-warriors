import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { LogOut, ExternalLink, X } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useAuth } from '../../context/AuthContext';
import { NAV_GROUPS, isNavItemActive } from './navItems';

/**
 * Left vertical navigation in the landing page's royal-purple identity.
 * - md and up: sticky beside the content; `collapsed` shows icons only (tooltips via title).
 * - below md: a drawer opened from the header's menu button (`mobileOpen`), closed by the X, the backdrop, Escape or navigating.
 */
const Sidebar = ({ collapsed, mobileOpen, onCloseMobile, isHighContrast }) => {
  const location = useLocation();
  const { t } = useLanguage();
  const { user, logout } = useAuth();
  const compact = collapsed && !mobileOpen;           // the mobile drawer always shows labels

  const base = isHighContrast
    ? 'bg-black border-r-2 border-yellow-400 text-white'
    : 'bg-gradient-to-b from-[#17002e] via-[#240046] to-[#3C096C] border-r border-[#E0AAFF]/15 text-white';

  const itemClass = (active) => {
    if (isHighContrast) {
      return active ? 'bg-yellow-400 text-black' : 'text-white hover:bg-white/10';
    }
    return active
      ? 'bg-[#E0AAFF]/20 text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.12)] ring-1 ring-[#E0AAFF]/35'
      : 'text-[#D8B4E2] hover:bg-white/[0.07] hover:text-white';
  };

  const firstName = user?.name?.split(' ')[0] || 'Account';
  const initials = (user?.name || '?').split(' ').filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase();

  return (
    <aside
      id="app-sidebar"
      aria-label="Main navigation"
      className={`${base} flex flex-col h-screen shrink-0 transition-[width,transform] duration-200
        fixed inset-y-0 left-0 z-50 w-72 ${mobileOpen ? 'translate-x-0' : '-translate-x-full'}
        md:sticky md:top-0 md:translate-x-0 ${compact ? 'md:w-20' : 'md:w-72'}`}
    >
      {/* Brand (same mark as the landing page header) */}
      <div className={`flex items-center gap-3 px-4 h-[4.5rem] shrink-0 border-b ${isHighContrast ? 'border-yellow-400' : 'border-[#E0AAFF]/15'}`}>
        <Link to="/dashboard" className="flex items-center gap-3 min-w-0 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]" title="SANKETIKA">
          <div className="w-10 h-10 shrink-0 rounded-xl bg-gradient-to-tr from-[#3C096C] via-[#9D4EDD] to-[#E0AAFF] flex items-center justify-center text-white font-black text-xl shadow-[0_6px_18px_rgba(36,0,70,0.45)] border border-[#E0AAFF]/25">
            सं
          </div>
          {!compact && (
            <div className="min-w-0">
              <span className="block font-extrabold text-lg tracking-tight leading-tight">SANKETIKA</span>
              <span className={`block text-[11px] leading-tight truncate ${isHighContrast ? 'text-yellow-300' : 'text-[#D8B4E2]'}`}>{t('brandSubtitle')}</span>
            </div>
          )}
        </Link>
        <button type="button" onClick={onCloseMobile} aria-label="Close menu"
                className="md:hidden ml-auto p-2 rounded-lg text-[#E0AAFF] hover:bg-white/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]">
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Navigation groups (scrolls when taller than the screen) */}
      <nav className="flex-1 overflow-y-auto overscroll-contain px-3 py-4 space-y-5 sidebar-scroll">
        {NAV_GROUPS.map(group => (
          <div key={group.title}>
            {compact ? (
              <div className={`mx-3 mb-2 border-t ${isHighContrast ? 'border-yellow-400/60' : 'border-[#E0AAFF]/15'}`} aria-hidden="true" />
            ) : (
              <p className={`px-3 mb-2 text-[10px] font-bold uppercase tracking-[0.14em] ${isHighContrast ? 'text-yellow-300' : 'text-[#C77DFF]'}`}>{group.title}</p>
            )}
            <ul className="space-y-1">
              {group.items.map(item => {
                const Icon = item.icon;
                const label = item.labelKey ? t(item.labelKey) : item.label;
                const active = isNavItemActive(item, location);
                const cls = `group relative flex items-center gap-3 rounded-xl text-sm font-semibold transition-colors
                  focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF] ${compact ? 'justify-center px-0 py-2.5' : 'px-3 py-2.5'} ${itemClass(active)}`;
                const inner = (
                  <>
                    {active && !isHighContrast && (
                      <span className="absolute left-0 top-1/2 -translate-y-1/2 h-6 w-1 rounded-r-full bg-[#E0AAFF]" aria-hidden="true" />
                    )}
                    <Icon className={`w-[18px] h-[18px] shrink-0 ${active ? '' : isHighContrast ? '' : 'text-[#C77DFF] group-hover:text-[#E0AAFF]'}`} aria-hidden="true" />
                    {!compact && <span className="truncate">{label}</span>}
                    {!compact && item.external && <ExternalLink className="w-3.5 h-3.5 ml-auto opacity-60 shrink-0" aria-hidden="true" />}
                  </>
                );
                return (
                  <li key={item.to || item.href}>
                    {item.external ? (
                      <a href={item.href} target="_blank" rel="noreferrer" className={cls} title={compact ? `${label} (opens in a new tab)` : undefined}>
                        {inner}
                        <span className="sr-only">(opens in a new tab)</span>
                      </a>
                    ) : (
                      <Link to={item.to} className={cls} title={compact ? label : undefined} aria-current={active ? 'page' : undefined}>
                        {inner}
                      </Link>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {/* Signed-in user + logout */}
      <div className={`shrink-0 p-3 border-t ${isHighContrast ? 'border-yellow-400' : 'border-[#E0AAFF]/15'}`}>
        {!compact && (
          <Link to="/profile" className={`flex items-center gap-3 px-3 py-2 mb-2 rounded-xl ${isHighContrast ? 'hover:bg-white/10' : 'bg-white/[0.05] hover:bg-white/[0.09]'} transition-colors`}>
            <span className={`w-9 h-9 rounded-full flex items-center justify-center text-xs font-black shrink-0 ${isHighContrast ? 'bg-yellow-400 text-black' : 'bg-gradient-to-br from-[#C77DFF] to-[#9D4EDD] text-[#17002e]'}`}>
              {initials}
            </span>
            <span className="min-w-0">
              <span className="block text-sm font-bold truncate">{firstName}</span>
              <span className={`block text-[11px] truncate ${isHighContrast ? 'text-yellow-300' : 'text-[#D8B4E2]'}`}>{user?.email}</span>
            </span>
          </Link>
        )}
        <button
          type="button"
          onClick={() => logout({ redirect: true })}
          title="Log out"
          className={`w-full flex items-center gap-3 rounded-xl text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#E0AAFF]
            ${compact ? 'justify-center py-2.5' : 'px-3 py-2.5'}
            ${isHighContrast ? 'text-white hover:bg-white/10' : 'text-[#D8B4E2] hover:bg-rose-500/15 hover:text-rose-100'}`}
        >
          <LogOut className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
          {!compact && <span>Logout</span>}
        </button>
      </div>
    </aside>
  );
};

export default Sidebar;
