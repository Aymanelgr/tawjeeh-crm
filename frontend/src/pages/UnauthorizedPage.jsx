import { Link } from 'react-router-dom';
import { useI18n } from '../i18n/I18nContext';

export default function UnauthorizedPage() {
  const { t } = useI18n();
  return (
    <div className="empty-state">
      <h1>{t('unauthorized.title')}</h1>
      <p>{t('unauthorized.body')}</p>
      <Link className="button button-primary" to="/leads">{t('unauthorized.back')}</Link>
    </div>
  );
}
