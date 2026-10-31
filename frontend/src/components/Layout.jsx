import { useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { useMetadata } from '../config/MetadataContext';
import { useI18n } from '../i18n/I18nContext';
import { useTheme } from '../i18n/ThemeContext';
import Logo from './Logo';
import OnboardingGuide from './OnboardingGuide';

const icon = (children) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);

const ICONS = {
  dashboard: icon(<><rect x="3" y="3" width="7" height="7" rx="2" /><rect x="14" y="3" width="7" height="11" rx="2" /><rect x="3" y="14" width="7" height="7" rx="2" /><rect x="14" y="18" width="7" height="3" rx="1.5" /></>),
  leads: icon(<><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M19 8v6M22 11h-6" /></>),
  products: icon(<><path d="m21 8-9-5-9 5 9 5 9-5Z" /><path d="m3 8 9 5 9-5M3 12l9 5 9-5M3 16l9 5 9-5" /></>),
  campaigns: icon(<><path d="m3 11 18-5v12L3 14v-3Z" /><path d="M7 15v4a2 2 0 0 0 2 2h2v-5" /><path d="M17 7.2v9.6" /></>),
  chat: icon(<><path d="M12 2.75c.62 4.96 3.29 7.62 8.25 8.25-4.96.62-7.63 3.29-8.25 8.25C11.38 14.29 8.71 11.62 3.75 11 8.71 10.37 11.38 7.71 12 2.75Z" strokeLinejoin="round" /><path d="M19 3.5c.16 1.29.86 1.99 2.15 2.15C19.86 5.81 19.16 6.51 19 7.8c-.16-1.29-.86-1.99-2.15-2.15C18.14 5.49 18.84 4.79 19 3.5Z" fill="currentColor" /></>),
  users: icon(<><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="8.5" cy="7" r="4" /><path d="M17 11h6M20 8v6" /></>),
  system: icon(<><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.88l.06.06-2.83 2.83-.06-.06A1.7 1.7 0 0 0 15 19.4a1.7 1.7 0 0 0-1 .6 1.7 1.7 0 0 0-.4 1.1V21h-4v-.09A1.7 1.7 0 0 0 8.6 19.4a1.7 1.7 0 0 0-1.88.34l-.06.06-2.83-2.83.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-.6-1 1.7 1.7 0 0 0-1.1-.4H3v-4h.09A1.7 1.7 0 0 0 4.6 8.6a1.7 1.7 0 0 0-.34-1.88l-.06-.06 2.83-2.83.06.06A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-.6 1.7 1.7 0 0 0 .4-1.1V3h4v.09A1.7 1.7 0 0 0 15.4 4.6a1.7 1.7 0 0 0 1.88-.34l.06-.06 2.83 2.83-.06.06A1.7 1.7 0 0 0 19.4 9c.16.38.37.72.65 1 .3.3.7.45 1.1.4H21v4h-.09A1.7 1.7 0 0 0 19.4 15Z" /></>),
};

const UTILITY_ICONS = {
  bell: icon(<><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" /><path d="M10 21h4" /></>),
  help: icon(<><circle cx="12" cy="12" r="9" /><path d="M9.7 9a2.4 2.4 0 1 1 3.7 2c-.9.5-1.4 1-1.4 2" /><path d="M12 17h.01" /></>),
  theme: icon(<><path d="M20.8 13.1A8.5 8.5 0 1 1 10.9 3.2 6.6 6.6 0 0 0 20.8 13.1Z" /></>),
  account: icon(<><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>),
  logout: icon(<><path d="M10 17l5-5-5-5M15 12H3" /><path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5" /></>),
};

export default function Layout() {
  const auth = useAuth();
  const metadata = useMetadata();
  const { t, lang, setLang } = useI18n();
  const { theme, toggleTheme } = useTheme();
  const [guideOpen, setGuideOpen] = useState(false);
  const [passwordRequestCount, setPasswordRequestCount] = useState(0);
  const roles = [...auth.roles].filter((role) => ['admin', 'manager', 'sales_agent'].includes(role));
  const roleLabel = roles.map((role) => role.replaceAll('_', ' ')).join(' · ');
  const isAdmin = auth.hasRole('admin');

  useEffect(() => {
    if (!isAdmin) return undefined;
    let active = true;
    const refreshPasswordRequests = async () => {
      try {
        const response = await api.get('/password-reset-requests', { params: { status: 'pending' } });
        if (active) setPasswordRequestCount(response.data.length);
      } catch {
        if (active) setPasswordRequestCount(0);
      }
    };
    const syncPasswordRequestCount = (event) => setPasswordRequestCount(event.detail);
    window.addEventListener('password-requests-updated', syncPasswordRequestCount);
    refreshPasswordRequests();
    const interval = window.setInterval(refreshPasswordRequests, 60000);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener('password-requests-updated', syncPasswordRequestCount);
    };
  }, [isAdmin]);

  const links = [
    { to: '/dashboard', label: t('nav.dashboard'), roles: ['admin', 'manager'], icon: 'dashboard' },
    { to: '/leads', label: t('nav.leads'), roles: ['admin', 'manager', 'sales_agent'], icon: 'leads' },
    { to: '/products', label: t('nav.products'), roles: ['admin', 'manager', 'sales_agent'], icon: 'products' },
    { to: '/landing-pages', label: t('nav.campaigns'), roles: ['admin', 'manager', 'sales_agent'], icon: 'campaigns' },
    { to: '/chat', label: t('nav.chat'), roles: ['admin', 'manager', 'sales_agent'], icon: 'chat' },
    { to: '/users', label: t('nav.users'), roles: ['admin'], icon: 'users' },
    { to: '/system', label: t('nav.system'), roles: ['admin'], icon: 'system' },
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand sidebar-brand">
          <Logo size={42} showWordmark inverse />
          <span className="brand-environment">{metadata.organization_name}</span>
        </div>
        <div className="sidebar-section-label">Workspace</div>
        <nav className="sidebar-nav" aria-label="Primary navigation">
          {links.filter((link) => auth.hasRole(...link.roles)).map((link) => (
            <NavLink key={link.to} to={link.to} end={link.to === '/dashboard'} className="nav-link" title={link.label}>
              <span className="nav-icon">{ICONS[link.icon]}</span>
              <span className="nav-label">{link.label}</span>
              <span className="nav-indicator" />
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-user">
          <div className="user-avatar">{auth.displayName?.charAt(0)?.toUpperCase() || 'U'}</div>
          <div className="user-copy">
            <strong>{auth.displayName}</strong>
            <small>{roleLabel || 'User'}</small>
          </div>
          <button className="icon-button sidebar-logout" type="button" onClick={auth.logout} aria-label={t('actions.signOut')} title={t('actions.signOut')}>
            {UTILITY_ICONS.logout}
          </button>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div className="mobile-brand"><Logo size={34} showWordmark /></div>
          <div className="topbar-context">
            <p className="topbar-kicker">{metadata.organization_name}</p>
            <p className="topbar-title">{t('brand.workspace')}</p>
          </div>
          <div className="topbar-actions">
            <span className="connection-status"><span className="status-dot" />{t('system.connected')}</span>
            {isAdmin && <NavLink className="utility-button notification-button" to="/users" aria-label={t('users.passwordAlerts')} title={t('users.passwordAlerts')}>
              {UTILITY_ICONS.bell}{passwordRequestCount > 0 && <span className="notification-badge">{passwordRequestCount > 9 ? '9+' : passwordRequestCount}</span>}
            </NavLink>}
            <button className="utility-button language-button" type="button" onClick={() => setLang(lang === 'en' ? 'fr' : 'en')} aria-label={lang === 'en' ? 'Français' : 'English'}>
              {lang === 'en' ? 'FR' : 'EN'}
            </button>
            <button className="utility-button" type="button" onClick={toggleTheme} aria-label={theme === 'light' ? t('theme.dark') : t('theme.light')} title={theme === 'light' ? t('theme.dark') : t('theme.light')}>
              {UTILITY_ICONS.theme}
            </button>
            <NavLink className="utility-button" to="/account" aria-label={t('actions.account')} title={t('actions.account')}>
              {UTILITY_ICONS.account}
            </NavLink>
            <button className="utility-button" type="button" onClick={() => setGuideOpen(true)} aria-label={t('actions.help')} title={t('actions.help')}>
              {UTILITY_ICONS.help}
            </button>
            <button className="utility-button mobile-signout" type="button" onClick={auth.logout} aria-label={t('actions.signOut')} title={t('actions.signOut')}>
              {UTILITY_ICONS.logout}
            </button>
          </div>
        </header>
        <main className="main-content"><Outlet /></main>
      </div>
      <OnboardingGuide manualOpen={guideOpen} onManualClose={() => setGuideOpen(false)} />
    </div>
  );
}
