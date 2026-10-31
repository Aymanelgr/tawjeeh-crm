import { useI18n } from '../i18n/I18nContext';
import { statusLabel } from '../constants';

export default function StatusBadge({ value }) {
  const { lang } = useI18n();
  const normalized = String(value || '').toLowerCase().replaceAll(' ', '-').replaceAll('à', 'a');
  return <span className={`badge badge-${normalized}`}>{statusLabel(value, lang)}</span>;
}
