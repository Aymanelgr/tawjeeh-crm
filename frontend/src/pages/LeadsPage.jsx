import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, errorMessage } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import EmptyState from '../components/EmptyState';
import Loading from '../components/Loading';
import PageHeader from '../components/PageHeader';
import Pagination from '../components/Pagination';
import StatusBadge from '../components/StatusBadge';
import { useMetadata } from '../config/MetadataContext';
import { formatDate, statusLabel } from '../constants';
import { useI18n } from '../i18n/I18nContext';

const defaults = { search: '', status: '', assigned_agent: '', min_score: '', sort_by: 'created_at', sort_order: 'desc' };

function fromParams(params) {
  return Object.fromEntries(Object.keys(defaults).map((key) => [key, params.get(key) || defaults[key]]));
}

export default function LeadsPage() {
  const auth = useAuth();
  const { t } = useI18n();
  const metadata = useMetadata();
  const [searchParams, setSearchParams] = useSearchParams();
  const canSeeAgents = auth.hasRole('admin', 'manager');
  const [data, setData] = useState(null);
  const [agents, setAgents] = useState([]);
  const [filters, setFilters] = useState(() => fromParams(searchParams));
  const [applied, setApplied] = useState(() => fromParams(searchParams));
  const [page, setPage] = useState(() => Math.max(1, Number(searchParams.get('page') || 1)));
  const [pageSize, setPageSize] = useState(() => Number(searchParams.get('page_size') || 20));
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const initialLoadRef = useRef(true);

  const load = useCallback((current, currentPage, currentPageSize) => {
    setLoading(true);
    setError('');
    const params = {
      search: current.search || undefined,
      status: current.status || undefined,
      assigned_agent: current.assigned_agent || undefined,
      min_score: current.min_score === '' ? undefined : Number(current.min_score),
      sort_by: current.sort_by,
      sort_order: current.sort_order,
      page: currentPage,
      page_size: currentPageSize,
    };
    setSearchParams(Object.fromEntries(Object.entries(params).filter(([, value]) => value !== undefined && value !== '')));
    api.get('/leads', { params })
      .then((response) => setData(response.data))
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, [setSearchParams]);

  useEffect(() => {
    if (initialLoadRef.current) {
      initialLoadRef.current = false;
      load(applied, page, pageSize);
      if (canSeeAgents) {
        api.get('/agents').then((response) => setAgents(response.data)).catch(() => {});
      }
    }
  }, [load, applied, page, pageSize, canSeeAgents]);

  const apply = () => {
    setApplied(filters);
    setPage(1);
    load(filters, 1, pageSize);
  };

  const changeFilter = (name, value, applyImmediately = false) => {
    const next = { ...filters, [name]: value };
    setFilters(next);
    if (applyImmediately) {
      setApplied(next);
      setPage(1);
      load(next, 1, pageSize);
    }
  };

  const reset = () => {
    setFilters(defaults);
    setApplied(defaults);
    setPage(1);
    load(defaults, 1, pageSize);
  };

  const changePage = (next) => {
    setPage(next);
    load(applied, next, pageSize);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const changePageSize = (value) => {
    const next = Number(value);
    setPageSize(next);
    setPage(1);
    load(applied, 1, next);
  };

  return (
    <div className="page">
      <PageHeader eyebrow={t('leads.eyebrow')} title={t('leads.title')} subtitle={t('leads.subtitle')} />
      <form className="panel filters filters-advanced" onSubmit={(event) => { event.preventDefault(); apply(); }}>
        <input className={filters.search ? 'filter-active' : ''} aria-label={t('leads.search')} placeholder={t('leads.search')} value={filters.search} onChange={(event) => changeFilter('search', event.target.value)} />
        <select className={filters.status ? 'filter-active' : ''} aria-label={t('leads.status')} value={filters.status} onChange={(event) => changeFilter('status', event.target.value, true)}>
          <option value="">{t('leads.allStatuses')}</option>
          {metadata.lead_statuses.map((item) => <option key={item} value={item}>{statusLabel(item, t)}</option>)}
        </select>
        {canSeeAgents && (
          <select className={filters.assigned_agent ? 'filter-active' : ''} aria-label={t('leads.advisor')} value={filters.assigned_agent} onChange={(event) => changeFilter('assigned_agent', event.target.value, true)}>
            <option value="">{t('leads.allAdvisors')}</option>
            {agents.filter((agent) => agent.active).map((agent) => <option key={agent.id} value={agent.username}>{agent.display_name}</option>)}
          </select>
        )}
        <input className={filters.min_score !== '' ? 'filter-active' : ''} aria-label={t('leads.minScore')} type="number" min="0" max="100" placeholder={t('leads.minScore')} value={filters.min_score} onChange={(event) => changeFilter('min_score', event.target.value)} onBlur={() => apply()} />
        <select aria-label={t('leads.sortBy')} value={filters.sort_by} onChange={(event) => changeFilter('sort_by', event.target.value, true)}>
          <option value="created_at">{t('leads.created')}</option><option value="score">{t('leads.score')}</option><option value="status">{t('leads.status')}</option><option value="last_name">{t('leads.lastName')}</option>
        </select>
        <select aria-label={t('leads.sortOrder')} value={filters.sort_order} onChange={(event) => changeFilter('sort_order', event.target.value, true)}>
          <option value="desc">{t('leads.desc')}</option><option value="asc">{t('leads.asc')}</option>
        </select>
        <div className="filter-actions">
          <button className="button button-filter" type="submit">{t('actions.apply')}</button>
          <button className="button button-ghost" type="button" onClick={reset}>{t('actions.reset')}</button>
        </div>
      </form>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {loading && !data ? <Loading label={t('actions.loading')} /> : data && (
        <section className="panel table-panel" aria-busy={loading}>
          <div className="panel-header">
            <h2>{t('leads.countLabel').replace('{count}', String(data.total))}</h2>
            <label className="page-size">{t('leads.perPage')}<select value={pageSize} onChange={(event) => changePageSize(event.target.value)}><option>20</option><option>50</option><option>100</option></select></label>
          </div>
          {!data.items.length ? <EmptyState title={t('leads.emptyTitle')} body={t('leads.emptyBody')} /> : (
            <div className="table-wrap"><table>
              <thead><tr><th>{t('leads.lead')}</th><th>{t('leads.program')}</th><th>{t('leads.advisor')}</th><th>{t('leads.score')}</th><th>{t('leads.status')}</th><th>{t('leads.createdCol')}</th></tr></thead>
              <tbody>{data.items.map((lead) => <tr key={lead.id}>
                <td><Link to={`/leads/${lead.id}`}><strong>{lead.first_name} {lead.last_name}</strong></Link><small>{lead.email}</small></td>
                <td>{lead.program || '—'}</td><td>{lead.assigned_agent_display_name || lead.assigned_agent_username || t('leads.unassigned')}</td>
                <td><span className={`score score-${lead.score >= 70 ? 'high' : lead.score >= 40 ? 'medium' : 'low'}`}>{lead.score}</span></td>
                <td><StatusBadge value={lead.status} /></td><td>{formatDate(lead.created_at)}</td>
              </tr>)}</tbody>
            </table></div>
          )}
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPageChange={changePage} />
        </section>
      )}
    </div>
  );
}
