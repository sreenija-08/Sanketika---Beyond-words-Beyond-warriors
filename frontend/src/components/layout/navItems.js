import {
  LayoutDashboard,
  Video,
  Sparkles,
  MessageSquare,
  GraduationCap,
  Layers,
  HelpCircle,
  TrendingUp,
  Target,
  Hand,
  MessagesSquare,
  BarChart2,
  UserCircle,
  Languages
} from 'lucide-react';

/**
 * Left sidebar navigation. Only routes and pages that exist in the project are listed:
 * React routes in src/App.jsx, in-page sections (#id) of existing pages, and the static practice pages in /public.
 * labelKey = key in LanguageContext UI_TRANSLATIONS (translated where a translation already exists); label = English fallback.
 */
export const NAV_GROUPS = [
  {
    title: 'Core Workspace',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/hub', labelKey: 'liveHub', label: 'Live Communication Hub', icon: Video },
      { to: '/translator', label: 'Universal Translator', icon: Languages },
      { to: '/scenarios', labelKey: 'scenarios', label: 'Scenario Assist', icon: Sparkles },
      { to: '/assistant', labelKey: 'aiAssistant', label: 'Mitra AI Assistant', icon: MessageSquare }
    ]
  },
  {
    title: 'Learning Studio',
    items: [
      { to: '/academy', labelKey: 'academy', label: 'ISL Academy', icon: GraduationCap, prefix: true },
      { to: '/academy/vocabulary', label: 'Vocabulary', icon: Layers, prefix: true },
      { to: '/academy/practice', label: 'Practice', icon: Target, prefix: true },
      { to: '/quizzes', label: 'Quizzes', icon: HelpCircle, prefix: true },
      { to: '/progress', label: 'My Progress', icon: TrendingUp },
      { href: '/sign-practice.html', label: 'Word Sign Practice', icon: Hand, external: true },
      { href: '/sentence-practice.html', label: 'Sentence Practice', icon: MessagesSquare, external: true },
      { to: '/analytics', labelKey: 'analytics', label: 'Learning Analytics', icon: BarChart2 }
    ]
  },
  {
    title: 'Account',
    items: [{ to: '/profile', label: 'Profile', icon: UserCircle }]
  }
];

// Hash sections per path, so "/academy" is not shown active while "/academy#quiz" is.
const SECTION_HASHES = NAV_GROUPS.flatMap(g => g.items)
  .filter(i => i.to && i.to.includes('#'))
  .reduce((acc, i) => {
    const [path, hash] = i.to.split('#');
    (acc[path] = acc[path] || []).push('#' + hash);
    return acc;
  }, {});

// Items with prefix: true also stay active on their sub-pages (e.g. /academy/alphabet/alphabet-a), unless a more
// specific item matches (e.g. /academy/vocabulary/... belongs to "Vocabulary", not "ISL Academy").
const PREFIX_PATHS = NAV_GROUPS.flatMap(g => g.items).filter(i => i.to && i.prefix).map(i => i.to);

export function isNavItemActive(item, location) {
  if (!item.to) return false;
  const [path, hash] = item.to.split('#');
  if (location.pathname !== path) {
    if (!item.prefix || !location.pathname.startsWith(path + '/')) return false;
    return !PREFIX_PATHS.some(p => p.length > path.length && (location.pathname === p || location.pathname.startsWith(p + '/')));
  }
  if (hash) return location.hash === '#' + hash;
  return !(SECTION_HASHES[path] || []).includes(location.hash);
}

// Title + group for the top header breadcrumb.
export function pageInfo(location, t) {
  for (const g of NAV_GROUPS) {
    for (const i of g.items) {
      if (i.to && isNavItemActive(i, location)) {
        return { group: g.title, title: i.labelKey ? t(i.labelKey) : i.label };
      }
    }
  }
  return { group: 'SANKETIKA', title: '' };
}
