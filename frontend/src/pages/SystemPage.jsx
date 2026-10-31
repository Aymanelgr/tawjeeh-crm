import { useEffect, useState } from 'react';
import { api, errorMessage } from '../api/client';
import Loading from '../components/Loading';
import PageHeader from '../components/PageHeader';
import { useToast } from '../components/ToastProvider';
import { useI18n } from '../i18n/I18nContext';

export default function SystemPage() {
  const { t } = useI18n();
  const { notify } = useToast();
  const [info, setInfo] = useState(null);
  const [settings, setSettings] = useState(null);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    Promise.all([api.get('/system/info'), api.get('/settings')])
      .then(([infoResponse, settingsResponse]) => {
        setInfo(infoResponse.data);
        setSettings(settingsResponse.data);
      })
      .catch((err) => setError(errorMessage(err)));
  }, []);

  const saveSettings = async (event) => {
    event.preventDefault(); setSaving(true); setError('');
    try {
      const response = await api.patch('/settings', {
        organization_name: settings.organization_name,
        default_language: settings.default_language,
        currency_code: settings.currency_code,
        timezone: settings.timezone,
        consent_text_en: settings.consent_text_en,
        consent_text_fr: settings.consent_text_fr,
      });
      setSettings(response.data);
      window.__APP_METADATA__ = { ...(window.__APP_METADATA__ || {}), ...response.data };
      notify(t('system.settingsSaved'));
    } catch (err) { setError(errorMessage(err)); }
    finally { setSaving(false); }
  };

  return (
    <div className="page">
      <PageHeader eyebrow={t('system.eyebrow')} title={t('system.title')} subtitle={t('system.subtitle')} />
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {!info || !settings ? <Loading label={t('actions.loading')} /> : <>
        <section className="panel settings-panel">
          <div className="panel-header"><div><h2>{t('system.organization')}</h2><small>{t('system.organizationHint')}</small></div></div>
          <form className="form-grid" onSubmit={saveSettings}>
            <label>{t('system.organizationName')}<input required value={settings.organization_name} onChange={(event) => setSettings({ ...settings, organization_name: event.target.value })} /></label>
            <label>{t('system.currency')}<input required minLength="3" maxLength="10" value={settings.currency_code} onChange={(event) => setSettings({ ...settings, currency_code: event.target.value.toUpperCase() })} /></label>
            <label>{t('system.defaultLanguage')}<select value={settings.default_language} onChange={(event) => setSettings({ ...settings, default_language: event.target.value })}><option value="en">English</option><option value="fr">Français</option></select></label>
            <label>{t('system.timezone')}<input required value={settings.timezone} onChange={(event) => setSettings({ ...settings, timezone: event.target.value })} /></label>
            <label className="full">{t('system.consentEn')}<textarea required rows="3" value={settings.consent_text_en} onChange={(event) => setSettings({ ...settings, consent_text_en: event.target.value })} /></label>
            <label className="full">{t('system.consentFr')}<textarea required rows="3" value={settings.consent_text_fr} onChange={(event) => setSettings({ ...settings, consent_text_fr: event.target.value })} /></label>
            <div className="form-actions full"><button className="button button-primary" disabled={saving} type="submit">{saving ? t('actions.saving') : t('actions.save')}</button></div>
          </form>
        </section>

        <div className="two-columns">
          <section className="panel"><div className="panel-header"><h2>{t('system.app')}</h2></div><dl className="details">
            <div><dt>{t('systemExtra.name')}</dt><dd>{settings.organization_name}</dd></div><div><dt>{t('system.env')}</dt><dd>{info.environment}</dd></div>
            <div><dt>{t('system.realm')}</dt><dd>{info.authentication.realm}</dd></div><div><dt>{t('system.client')}</dt><dd>{info.authentication.client_id}</dd></div>
          </dl></section>
          <section className="panel"><div className="panel-header"><h2>{t('system.ai')}</h2></div><dl className="details">
            <div><dt>{t('system.model')}</dt><dd>{info.ai.model}</dd></div>
            <div><dt>{t('system.aiStatus')}</dt><dd><span className={`badge ${info.ai.status === 'ready' ? 'badge-client' : 'badge-contacte'}`}>{info.ai.status}</span></dd></div>
            <div><dt>{t('system.fallback')}</dt><dd>{t('systemExtra.fallback')}</dd></div><div><dt>{t('system.runtime')}</dt><dd>{t('systemExtra.runtime')}</dd></div>
          </dl></section>
        </div>
      </>}
    </div>
  );
}
