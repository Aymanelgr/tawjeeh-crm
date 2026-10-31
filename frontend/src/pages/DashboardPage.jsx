import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, errorMessage } from '../api/client';
import { useI18n } from '../i18n/I18nContext';
import Loading from '../components/Loading';
import MetricCard from '../components/MetricCard';
import EmptyState from '../components/EmptyState';

function Ranking({ title, items }) {
  return <section className="panel"><div className="panel-header"><h2>{title}</h2></div>
    {items?.length ? <ol className="ranking-list">{items.map((item) => <li key={item.name}><span>{item.name}</span><strong>{item.count}</strong></li>)}</ol> : <p className="muted">—</p>}
  </section>;
}

export default function DashboardPage() {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { api.get('/dashboard/summary').then((response) => setData(response.data)).catch((err) => setError(errorMessage(err))); }, []);
  if (!data && !error) return <Loading label={t('actions.loading')} />;
  const maximum = Math.max(1, ...(data?.leads_over_time || []).map((item) => item.count));
  return <div className="page">
    <header className="page-header"><div><p className="eyebrow">{t('dashboard.eyebrow')}</p><h1>{t('dashboard.title')}</h1><p>{t('dashboard.subtitle')}</p></div></header>
    {error && <div className="alert alert-error" role="alert">{error}</div>}
    {data && data.total_leads === 0 ? <EmptyState title={t('dashboard.emptyHint')} icon="↗" action={<Link className="button button-primary" to="/landing-pages">{t('dashboard.emptyAction')}</Link>} /> : data && <>
      <div className="metrics-grid"><MetricCard label={t('dashboard.totalLeads')} value={data.total_leads} /><MetricCard label={t('dashboard.newLeads')} value={data.new_leads} /><MetricCard label={t('dashboard.avgScore')} value={`${data.average_score}/100`} /><MetricCard label={t('dashboard.conversion')} value={`${data.conversion_rate}%`} /></div>
      <section className="panel trend-panel"><div className="panel-header"><div><h2>{t('dashboard.trend')}</h2><small>{t('dashboard.last30')}</small></div></div>
        {data.leads_over_time?.length ? <div className="trend-chart" role="img" aria-label={t('dashboard.trend')}>{data.leads_over_time.map((item) => <div className="trend-column" key={item.name}><strong>{item.count}</strong><span style={{ height: `${Math.max(8, (item.count / maximum) * 140)}px` }} /><small>{item.name.slice(5)}</small></div>)}</div> : <p className="muted">{t('dashboard.noData')}</p>}
      </section>
      <div className="two-columns"><Ranking title={t('dashboard.byStatus')} items={data.leads_by_status} /><Ranking title={t('dashboard.byCampaign')} items={data.leads_by_landing_page} /><Ranking title={t('dashboard.topRec')} items={data.most_recommended_products} /><Ranking title={t('dashboard.topSold')} items={data.most_sold_products} /></div>
    </>}
  </div>;
}
