import { useEffect, useMemo, useState } from 'react';
import { useAuth } from '../auth/AuthContext';
import { useI18n } from '../i18n/I18nContext';

const STORAGE_KEY = 'tawjeeh.onboarding.done';

function buildSteps(auth, t) {
  const isOps = auth.hasRole('admin', 'manager');
  const isAdmin = auth.hasRole('admin');
  return [
    { title: t('onboarding.welcome.title'), body: t('onboarding.welcome.body') },
    {
      title: isOps ? t('onboarding.dashboard.title') : t('onboarding.myLeads.title'),
      body: isOps ? t('onboarding.dashboard.body') : t('onboarding.myLeads.body'),
      route: isOps ? '/dashboard' : '/leads',
    },
    { title: t('onboarding.workLead.title'), body: t('onboarding.workLead.body'), route: '/leads' },
    { title: t('onboarding.products.title'), body: t('onboarding.products.body'), route: '/products' },
    { title: t('onboarding.campaigns.title'), body: t('onboarding.campaigns.body'), route: '/landing-pages' },
    ...(isAdmin ? [{ title: t('onboarding.advisors.title'), body: t('onboarding.advisors.body'), route: '/users' }] : []),
    { title: t('onboarding.ready.title'), body: t('onboarding.ready.body') },
  ];
}

export function resetOnboarding() {
  localStorage.removeItem(STORAGE_KEY);
}

export default function OnboardingGuide({ manualOpen = false, onManualClose }) {
  const auth = useAuth();
  const { t } = useI18n();
  const steps = useMemo(() => buildSteps(auth, t), [auth, t]);
  const [autoOpen, setAutoOpen] = useState(() => localStorage.getItem(STORAGE_KEY) !== '1');
  const [index, setIndex] = useState(0);

  const visible = auth.ready && auth.authenticated && (manualOpen || autoOpen);

  useEffect(() => {
    if (manualOpen) setIndex(0);
  }, [manualOpen]);

  if (!visible) return null;

  const step = steps[index];
  const isLast = index >= steps.length - 1;

  const finish = () => {
    localStorage.setItem(STORAGE_KEY, '1');
    setAutoOpen(false);
    onManualClose?.();
  };

  const next = () => {
    if (isLast) finish();
    else setIndex((current) => current + 1);
  };

  return (
    <div className="onboarding-backdrop" role="presentation" onClick={finish}>
      <section className="onboarding-card" role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <header className="onboarding-header">
          <p className="eyebrow">{t('onboarding.eyebrow')}</p>
          <h2>{step.title}</h2>
          <small>{t('onboarding.step')} {index + 1} {t('onboarding.of')} {steps.length}</small>
        </header>
        <p>{step.body}</p>
        {step.route && <a className="button button-secondary" href={step.route} onClick={finish}>{t('onboarding.open')}</a>}
        <footer className="onboarding-footer">
          <button className="button button-ghost" type="button" onClick={finish}>{t('onboarding.skip')}</button>
          <div className="onboarding-dots" aria-hidden="true">
            {steps.map((_, i) => <span key={i} className={i === index ? 'active' : ''} />)}
          </div>
          <button className="button button-primary" type="button" onClick={next}>{isLast ? t('onboarding.finish') : t('onboarding.next')}</button>
        </footer>
      </section>
    </div>
  );
}
