import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { useMetadata } from '../config/MetadataContext';
import { useI18n } from '../i18n/I18nContext';
import { useTheme } from '../i18n/ThemeContext';
import Logo from '../components/Logo';
import Loading from '../components/Loading';

const CHECK_ICON = (
  <svg viewBox="0 0 20 20" fill="none" aria-hidden="true">
    <path d="m5 10 3 3 7-7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export default function LoginPage() {
  const auth = useAuth();
  const metadata = useMetadata();
  const { t, lang, setLang } = useI18n();
  const { theme, toggleTheme } = useTheme();

  if (!auth.ready) return <Loading label={t('actions.loading')} />;
  if (auth.authenticated) return <Navigate to={auth.hasRole('admin', 'manager') ? '/dashboard' : '/leads'} replace />;

  const features = [t('login.feature1'), t('login.feature2'), t('login.feature3')];

  return (
    <div className="auth-page">
      <section className="auth-showcase">
        <div className="auth-showcase-inner">
          <Logo size={48} showWordmark inverse />
          <div className="auth-message">
            <p className="eyebrow">{t('brand.edition')}</p>
            <h1>{t('login.title')}</h1>
            <p>{t('login.subtitle')}</p>
          </div>
          <ul className="auth-features">
            {features.map((feature) => <li key={feature}><span>{CHECK_ICON}</span>{feature}</li>)}
          </ul>
        </div>
        <div className="auth-pattern" aria-hidden="true"><span /><span /><span /></div>
        <footer>{metadata.organization_name} · {t('brand.workspace')}</footer>
      </section>

      <section className="auth-access">
        <div className="auth-toolbar">
          <button className="utility-button language-button" type="button" onClick={() => setLang(lang === 'en' ? 'fr' : 'en')} aria-label={lang === 'en' ? 'Français' : 'English'}>
            {lang === 'en' ? 'FR' : 'EN'}
          </button>
          <button className="utility-button" type="button" onClick={toggleTheme} aria-label={theme === 'light' ? t('theme.dark') : t('theme.light')}>
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M20.8 13.1A8.5 8.5 0 1 1 10.9 3.2 6.6 6.6 0 0 0 20.8 13.1Z" /></svg>
          </button>
        </div>
        <div className="auth-card">
          <div className="auth-card-brand"><Logo size={44} showWordmark /></div>
          <p className="auth-overline">{metadata.organization_name}</p>
          <h2>{t('login.accessTitle')}</h2>
          <p>{t('login.accessBody')}</p>
          {auth.error && <div className="alert alert-error" role="alert">{t('login.error')}</div>}
          <button className="button button-primary button-wide auth-submit" type="button" onClick={auth.login}>
            <span>{t('login.button')}</span><span aria-hidden="true">→</span>
          </button>
          <div className="auth-security">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><rect x="4" y="10" width="16" height="11" rx="3" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /></svg>
            <span>{t('login.secure')}</span>
          </div>
          <Link className="auth-password-help" to="/password-help">{t('login.passwordHelp')}</Link>
        </div>
        <p className="auth-copyright">© {new Date().getFullYear()} Tawjeeh</p>
      </section>
    </div>
  );
}
