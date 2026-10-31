import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { api, aiApi, errorMessage } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { formatDateTime, formatMoney, statusLabel } from '../constants';
import { useMetadata } from '../config/MetadataContext';
import { useI18n } from '../i18n/I18nContext';
import Loading from '../components/Loading';
import StatusBadge from '../components/StatusBadge';
import { useToast } from '../components/ToastProvider';

function AiSparkIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none">
    <path d="M12 2.75c.62 4.96 3.29 7.62 8.25 8.25-4.96.62-7.63 3.29-8.25 8.25C11.38 14.29 8.71 11.62 3.75 11 8.71 10.37 11.38 7.71 12 2.75Z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" />
    <path d="M19 3.5c.16 1.29.86 1.99 2.15 2.15C19.86 5.81 19.16 6.51 19 7.8c-.16-1.29-.86-1.99-2.15-2.15C18.14 5.49 18.84 4.79 19 3.5Z" fill="currentColor" />
  </svg>;
}

function editableLead(lead) {
  return {
    first_name: lead.first_name, last_name: lead.last_name, phone: lead.phone, email: lead.email,
    city: lead.city, assigned_agent_username: lead.assigned_agent_username || '', program: lead.program,
    academic_score: String(lead.academic_score), budget: String(lead.budget), financing_capacity: lead.financing_capacity,
    financing_source: lead.financing_source, french_level: lead.french_level, english_level: lead.english_level,
    certificates: (lead.certificates || []).join(', '), languages: (lead.languages || []).join(', '),
    motivation: lead.motivation, study_objectives: lead.study_objectives,
  };
}

export default function LeadDetailPage() {
  const { id } = useParams();
  const auth = useAuth();
  const metadata = useMetadata();
  const { t } = useI18n();
  const { notify } = useToast();
  const canManage = auth.hasRole('admin', 'manager');
  const [lead, setLead] = useState(null);
  const [products, setProducts] = useState([]);
  const [agents, setAgents] = useState([]);
  const [draft, setDraft] = useState(null);
  const [editing, setEditing] = useState(false);
  const [note, setNote] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const requests = [api.get(`/leads/${id}`), api.get('/products', { params: { active: true } })];
      if (canManage) requests.push(api.get('/agents'));
      const [leadResponse, productsResponse, agentsResponse] = await Promise.all(requests);
      setLead(leadResponse.data);
      setProducts(productsResponse.data);
      if (agentsResponse) setAgents(agentsResponse.data);
    } catch (err) { setError(errorMessage(err)); }
  }, [canManage, id]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!lead || !['pending', 'processing'].includes(lead.recommendation_status)) return undefined;
    const timer = window.setInterval(() => api.get(`/leads/${id}`).then((response) => setLead(response.data)).catch(() => {}), 2500);
    return () => window.clearInterval(timer);
  }, [id, lead]);

  const update = async (changes) => {
    setBusy(true); setError('');
    try { const response = await api.patch(`/leads/${id}`, changes); setLead(response.data); notify(t('leadDetail.saved')); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const saveProfile = async (event) => {
    event.preventDefault();
    const payload = {
      ...draft, assigned_agent_username: draft.assigned_agent_username || null,
      academic_score: Number(draft.academic_score || 0), budget: Number(draft.budget || 0),
      certificates: draft.certificates.split(',').map((item) => item.trim()).filter(Boolean),
      languages: draft.languages.split(',').map((item) => item.trim()).filter(Boolean),
    };
    if (!canManage) delete payload.assigned_agent_username;
    setBusy(true); setError('');
    try {
      const response = await api.patch(`/leads/${id}`, payload);
      setLead(response.data); setEditing(false); setDraft(null); notify(t('leadDetail.saved'));
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const addNote = async (event) => {
    event.preventDefault();
    if (!note.trim()) return;
    setBusy(true); setError('');
    try { await api.post(`/leads/${id}/notes`, { content: note.trim() }); setNote(''); await load(); notify(t('leadDetail.noteAdded')); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const recommend = async () => {
    setBusy(true); setError('');
    try {
      const response = await aiApi.post(`/leads/${id}/recommend`);
      setLead(response.data);
      notify(t('leadDetail.recommendationReady'));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const registerPurchase = async (product) => {
    setBusy(true); setError('');
    try { await api.post(`/leads/${id}/purchases`, { product_id: product.id, amount: product.price, status: 'paid' }); await load(); notify(t('leadDetail.saleRegistered')); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const updatePurchase = async (purchaseId, status) => {
    setBusy(true); setError('');
    try { await api.patch(`/leads/${id}/purchases/${purchaseId}`, { status }); await load(); notify(t('leadDetail.saleUpdated')); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  if (!lead && !error) return <Loading label={t('actions.loading')} />;
  if (!lead) return <div className="alert alert-error" role="alert">{error}</div>;
  const recommendationBusy = ['pending', 'processing'].includes(lead.recommendation_status);

  return <div className="page">
    <header className="page-header detail-header">
      <div><p className="eyebrow">{t('leadDetail.eyebrow')}</p><h1>{lead.first_name} {lead.last_name}</h1><p>{lead.email} · {lead.phone} · {lead.city}</p></div>
      <div className="lead-score" aria-label={`${lead.score}/100`}><strong>{lead.score}</strong><span>/100</span><small>{t('leadDetail.closeProb')} {Math.round(lead.purchase_probability * 100)}%</small></div>
    </header>
    {error && <div className="alert alert-error" role="alert">{error}</div>}
    {canManage && <section className="panel lead-assignment-panel">
      <div><p className="eyebrow">{t('leadDetail.assignmentEyebrow')}</p><h2>{t('leadDetail.assignmentTitle')}</h2><small>{t('leadDetail.assignmentHint')}</small></div>
      <label>{t('leadDetail.advisor')}<select disabled={busy} value={lead.assigned_agent_username || ''} onChange={(event) => update({ assigned_agent_username: event.target.value || null })}><option value="">{t('leadDetail.unassigned')}</option>{agents.filter((agent) => agent.active).map((agent) => <option key={agent.id} value={agent.username}>{agent.display_name}</option>)}</select></label>
    </section>}
    <div className="detail-grid">
      <section className="panel">
        <div className="panel-header"><h2>{t('leadDetail.profile')}</h2><div className="header-actions"><StatusBadge value={lead.status} />{!editing && <button className="button button-secondary" type="button" onClick={() => { setDraft(editableLead(lead)); setEditing(true); }}>{t('leadDetail.editProfile')}</button>}</div></div>
        {editing ? <form className="form-grid" onSubmit={saveProfile}>
          <label>{t('leadDetail.firstName')}<input required autoComplete="given-name" value={draft.first_name} onChange={(e) => setDraft({ ...draft, first_name: e.target.value })} /></label>
          <label>{t('leadDetail.lastName')}<input required autoComplete="family-name" value={draft.last_name} onChange={(e) => setDraft({ ...draft, last_name: e.target.value })} /></label>
          <label>{t('leadDetail.phone')}<input required autoComplete="tel" value={draft.phone} onChange={(e) => setDraft({ ...draft, phone: e.target.value })} /></label>
          <label>{t('leadDetail.email')}<input required type="email" autoComplete="email" value={draft.email} onChange={(e) => setDraft({ ...draft, email: e.target.value })} /></label>
          <label>{t('leadDetail.city')}<input value={draft.city} onChange={(e) => setDraft({ ...draft, city: e.target.value })} /></label>
          <label>{t('leadDetail.program')}<input value={draft.program} onChange={(e) => setDraft({ ...draft, program: e.target.value })} /></label>
          <label>{t('leadDetail.grade')} (/20)<input type="number" min="0" max="20" step="0.1" value={draft.academic_score} onChange={(e) => setDraft({ ...draft, academic_score: e.target.value })} /></label>
          <label>{t('leadDetail.budget')} ({metadata.currency_code})<input type="number" min="0" value={draft.budget} onChange={(e) => setDraft({ ...draft, budget: e.target.value })} /></label>
          <label>{t('leadDetail.financingCapacity')}<select value={draft.financing_capacity} onChange={(e) => setDraft({ ...draft, financing_capacity: e.target.value })}><option value="">—</option>{metadata.financing_options.map((option) => <option key={option} value={option}>{t(`financing.${option}`)}</option>)}</select></label>
          <label>{t('leadDetail.financingSource')}<input value={draft.financing_source} onChange={(e) => setDraft({ ...draft, financing_source: e.target.value })} /></label>
          <label>{t('leadDetail.french')}<select value={draft.french_level} onChange={(e) => setDraft({ ...draft, french_level: e.target.value })}>{metadata.language_levels.map((level) => <option key={level}>{level}</option>)}</select></label>
          <label>{t('leadDetail.english')}<select value={draft.english_level} onChange={(e) => setDraft({ ...draft, english_level: e.target.value })}>{metadata.language_levels.map((level) => <option key={level}>{level}</option>)}</select></label>
          <label>{t('leadDetail.certificates')}<input value={draft.certificates} onChange={(e) => setDraft({ ...draft, certificates: e.target.value })} /></label>
          <label>{t('leadDetail.languagesSpoken')}<input value={draft.languages} onChange={(e) => setDraft({ ...draft, languages: e.target.value })} /></label>
          {canManage && <label>{t('leadDetail.advisor')}<select value={draft.assigned_agent_username} onChange={(e) => setDraft({ ...draft, assigned_agent_username: e.target.value })}><option value="">{t('leadDetail.unassigned')}</option>{agents.filter((agent) => agent.active).map((agent) => <option key={agent.id} value={agent.username}>{agent.display_name}</option>)}</select></label>}
          <label className="full">{t('leadDetail.motivation')}<textarea rows="4" value={draft.motivation} onChange={(e) => setDraft({ ...draft, motivation: e.target.value })} /></label>
          <label className="full">{t('leadDetail.goals')}<textarea rows="4" value={draft.study_objectives} onChange={(e) => setDraft({ ...draft, study_objectives: e.target.value })} /></label>
          <div className="form-actions full"><button className="button button-primary" disabled={busy} type="submit">{busy ? t('actions.saving') : t('leadDetail.saveRecalculate')}</button><button className="button button-ghost" type="button" onClick={() => { setEditing(false); setDraft(null); }}>{t('actions.cancel')}</button></div>
        </form> : <>
          <label>{t('leadDetail.status')}<select value={lead.status} disabled={busy} onChange={(e) => update({ status: e.target.value })}>{metadata.lead_statuses.map((item) => <option key={item} value={item}>{statusLabel(item, t)}</option>)}</select></label>
          <dl className="details">
            <div><dt>{t('leadDetail.program')}</dt><dd>{lead.program || '—'}</dd></div><div><dt>{t('leadDetail.grade')}</dt><dd>{lead.academic_score}/20</dd></div>
            <div><dt>{t('leadDetail.budget')}</dt><dd>{formatMoney(lead.budget)}</dd></div><div><dt>{t('leadDetail.financing')}</dt><dd>{lead.financing_capacity ? t(`financing.${lead.financing_capacity}`) : '—'} · {lead.financing_source || '—'}</dd></div>
            <div><dt>{t('leadDetail.french')}</dt><dd>{lead.french_level}</dd></div><div><dt>{t('leadDetail.english')}</dt><dd>{lead.english_level}</dd></div>
            <div><dt>{t('leadDetail.advisor')}</dt><dd>{lead.assigned_agent_display_name || lead.assigned_agent_username || t('leadDetail.unassigned')}</dd></div><div><dt>{t('leadDetail.languages')}</dt><dd>{lead.languages.join(', ') || '—'}</dd></div>
          </dl><h3>{t('leadDetail.motivation')}</h3><p>{lead.motivation || t('leadDetail.notProvided')}</p><h3>{t('leadDetail.goals')}</h3><p>{lead.study_objectives || t('leadDetail.notProvided')}</p>
        </>}
      </section>
      <section className="panel"><div className="panel-header"><h2>{t('leadDetail.scoring')}</h2><small>{t('leadDetail.total')} {lead.score}/100</small></div><div className="score-breakdown">{Object.entries(lead.score_breakdown || {}).map(([name, value]) => <div key={name}><span>{t(`score.${name}`)}</span><progress max={metadata.score_weights[name] || 25} value={value} /><strong>{value}</strong></div>)}</div></section>
      <section className="panel ai-recommendation-panel">
        <div className="panel-header ai-recommendation-header">
          <div className="ai-recommendation-title"><span className="ai-spark"><AiSparkIcon /></span><div><span className="ai-kicker">{t('leadDetail.aiPowered')}</span><h2>{t('leadDetail.recommendations')}</h2></div></div>
          <button className="button button-ai" type="button" disabled={busy || recommendationBusy} onClick={recommend}><AiSparkIcon /><span>{recommendationBusy || busy ? t('leadDetail.aiWorking') : t('leadDetail.rerunAi')}</span></button>
        </div>
        <div className="ai-recommendation-meta"><p>{t('leadDetail.aiHint')}</p><span className={`recommendation-state recommendation-state-${lead.recommendation_status}`}>{t(`status.${lead.recommendation_status}`)}</span></div>
        {lead.recommendations.length ? <div className="recommendations">{lead.recommendations.map((item) => { const product = products.find((candidate) => candidate.id === item.product_id); const isAi = item.source === 'ai'; return <article key={item.id}><div><span className="rank">#{item.rank}</span><strong>{item.product_name}</strong><span className={`recommendation-source ${isAi ? 'recommendation-source-ai' : ''}`}>{isAi && <AiSparkIcon />}{t(isAi ? 'leadDetail.aiSource' : 'leadDetail.rulesSource')}</span><small>{Math.round(item.confidence * 100)}%</small></div><p>{item.justification}</p>{product && <button className="button button-small" disabled={busy} type="button" onClick={() => registerPurchase(product)}>{t('leadDetail.registerSale')}</button>}</article>; })}</div> : <div className="ai-empty-state"><AiSparkIcon /><div><strong>{t('leadDetail.noRecs')}</strong><p>{t('leadDetail.aiEmptyHint')}</p></div></div>}
      </section>
      <section className="panel"><div className="panel-header"><h2>{t('leadDetail.sales')}</h2><small>{lead.purchases.length} {t('leadDetail.purchases')}</small></div>{lead.purchases.length ? <div className="purchase-list">{lead.purchases.map((purchase) => { const product = products.find((candidate) => candidate.id === purchase.product_id); return <article key={purchase.id}><div><strong>{product?.name || purchase.product_name || purchase.product_id}</strong><small>{formatDateTime(purchase.purchased_at)}</small></div><div className="purchase-value"><select aria-label={t('leadDetail.saleStatus')} disabled={busy} value={purchase.status} onChange={(event) => updatePurchase(purchase.id, event.target.value)}>{metadata.purchase_statuses.map((status) => <option key={status} value={status}>{t(`status.${status}`)}</option>)}</select><span>{formatMoney(purchase.amount)}</span></div></article>; })}</div> : <p className="muted">{t('leadDetail.noSales')}</p>}</section>
      <section className="panel"><div className="panel-header"><h2>{t('leadDetail.notes')}</h2></div><form onSubmit={addNote}><textarea rows="4" value={note} onChange={(e) => setNote(e.target.value)} placeholder={t('leadDetail.notePlaceholder')} /><button className="button button-primary" disabled={busy || !note.trim()} type="submit">{t('leadDetail.addNote')}</button></form><div className="timeline">{lead.notes.map((item) => <article key={item.id}><strong>{item.author_username}</strong><small>{formatDateTime(item.created_at)}</small><p>{item.content}</p></article>)}</div></section>
      <section className="panel"><div className="panel-header"><h2>{t('leadDetail.history')}</h2></div><div className="timeline compact">{lead.history.map((item) => <article key={item.id}><strong>{item.field_name}</strong><small>{item.actor_username} · {formatDateTime(item.created_at)}</small><p>{item.old_value || '—'} → {item.new_value || '—'}</p></article>)}</div></section>
    </div>
  </div>;
}
