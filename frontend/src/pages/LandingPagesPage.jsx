import { useEffect, useState } from 'react';
import { api, errorMessage, uploadImage } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import EmptyState from '../components/EmptyState';
import Loading from '../components/Loading';
import PageHeader from '../components/PageHeader';
import { useToast } from '../components/ToastProvider';
import { config } from '../config';
import { useI18n } from '../i18n/I18nContext';

const blankContent = () => ({ eyebrow: '', cta_label: '', form_title: '', form_subtitle: '', success_message: '', features: [] });
const newCampaign = () => ({
  name: '', slug: '', title: '', subtitle: '', published: false, active: true, sections: [],
  enabled_sections: ['personal', 'academic', 'financial', 'languages', 'motivation'], content: blankContent(),
});

export default function LandingPagesPage() {
  const auth = useAuth();
  const { t } = useI18n();
  const { notify } = useToast();
  const canEdit = auth.hasRole('admin', 'manager');
  const canDelete = auth.hasRole('admin');
  const [items, setItems] = useState(null);
  const [form, setForm] = useState(newCampaign());
  const [editingId, setEditingId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = () => api.get('/landing-pages').then((response) => setItems(response.data)).catch((err) => setError(errorMessage(err)));
  useEffect(() => { load(); }, []);

  const reset = () => { setForm(newCampaign()); setEditingId(null); };
  const updateContent = (field, value) => setForm((current) => ({ ...current, content: { ...current.content, [field]: value } }));
  const updateFeature = (index, field, value) => setForm((current) => {
    const features = [...current.content.features];
    while (features.length <= index) features.push({ title: '', body: '' });
    features[index] = { ...features[index], [field]: value };
    return { ...current, content: { ...current.content, features } };
  });
  const toggleSection = (section) => setForm((current) => ({
    ...current,
    enabled_sections: current.enabled_sections.includes(section)
      ? current.enabled_sections.filter((item) => item !== section)
      : [...current.enabled_sections, section],
  }));

  const submit = async (event) => {
    event.preventDefault(); setError(''); setBusy(true);
    const payload = {
      name: form.name, slug: form.slug, title: form.title, subtitle: form.subtitle,
      active: form.active, published: form.published,
      form_config: { version: 2, enabled_sections: form.enabled_sections, content: form.content },
      sections: form.sections.map((section, position) => ({ ...section, position })),
    };
    try {
      if (editingId) await api.put(`/landing-pages/${editingId}`, payload);
      else await api.post('/landing-pages', payload);
      notify(editingId ? t('campaigns.updated') : t('campaigns.created'));
      reset(); await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const startEdit = (item) => {
    setEditingId(item.id);
    setForm({
      name: item.name, slug: item.slug, title: item.title, subtitle: item.subtitle,
      active: item.active, published: item.published,
      enabled_sections: item.form_config?.enabled_sections || newCampaign().enabled_sections,
      content: { ...blankContent(), ...(item.form_config?.content || {}) },
      sections: item.sections.map(({ image_url, alt_text, position }) => ({ image_url, alt_text, position })),
    });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const addFiles = async (files) => {
    if (!files?.length) return;
    setBusy(true); setError('');
    try {
      const uploaded = await Promise.all(files.map((file) => uploadImage(file)));
      setForm((current) => ({ ...current, sections: [...current.sections, ...uploaded.map((result, index) => ({ image_url: result.url, alt_text: current.title || `${t('campaigns.image')} ${current.sections.length + index + 1}`, position: current.sections.length + index }))] }));
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };
  const updateSection = (index, changes) => setForm((current) => ({ ...current, sections: current.sections.map((section, position) => position === index ? { ...section, ...changes } : section) }));
  const removeSection = (index) => setForm((current) => ({ ...current, sections: current.sections.filter((_, position) => position !== index) }));
  const moveSection = (index, direction) => setForm((current) => {
    const destination = index + direction;
    if (destination < 0 || destination >= current.sections.length) return current;
    const sections = [...current.sections]; [sections[index], sections[destination]] = [sections[destination], sections[index]];
    return { ...current, sections };
  });
  const action = async (request, message) => { try { await request(); notify(message); await load(); } catch (err) { setError(errorMessage(err)); } };

  return <div className="page">
    <PageHeader eyebrow={t('campaigns.eyebrow')} title={t('campaigns.title')} subtitle={t('campaigns.subtitle')} />
    {error && <div className="alert alert-error" role="alert">{error}</div>}
    {canEdit && <section className="panel campaign-editor">
      <div className="panel-header"><div><h2>{editingId ? t('campaigns.edit') : t('campaigns.new')}</h2><small>{t('campaigns.editorHint')}</small></div>{editingId && <button className="button button-ghost" type="button" onClick={reset}>{t('actions.cancel')}</button>}</div>
      <form className="form-grid" onSubmit={submit}>
        <label>{t('campaigns.internalName')}<input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
        <label>{t('campaigns.slug')}<input required pattern="[a-z0-9]+(?:-[a-z0-9]+)*" value={form.slug} onChange={(event) => setForm({ ...form, slug: event.target.value.toLowerCase().replace(/[^a-z0-9-]+/g, '-') })} /></label>
        <label className="full">{t('campaigns.publicTitle')}<input required value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} /></label>
        <label className="full">{t('campaigns.publicSubtitle')}<textarea rows="2" value={form.subtitle} onChange={(event) => setForm({ ...form, subtitle: event.target.value })} /></label>
        <label>{t('campaigns.state')}<select value={String(form.active)} onChange={(event) => setForm({ ...form, active: event.target.value === 'true' })}><option value="true">{t('products.active')}</option><option value="false">{t('products.inactive')}</option></select></label>
        <label>{t('campaigns.publication')}<select value={String(form.published)} onChange={(event) => setForm({ ...form, published: event.target.value === 'true' })}><option value="false">{t('campaigns.draft')}</option><option value="true">{t('campaigns.published')}</option></select></label>

        <fieldset className="full editor-fieldset"><legend>{t('campaigns.content')}</legend><div className="form-grid">
          <label>{t('campaigns.eyebrowLabel')}<input value={form.content.eyebrow} onChange={(event) => updateContent('eyebrow', event.target.value)} /></label>
          <label>{t('campaigns.cta')}<input value={form.content.cta_label} onChange={(event) => updateContent('cta_label', event.target.value)} /></label>
          <label>{t('campaigns.formTitle')}<input value={form.content.form_title} onChange={(event) => updateContent('form_title', event.target.value)} /></label>
          <label>{t('campaigns.formSubtitle')}<input value={form.content.form_subtitle} onChange={(event) => updateContent('form_subtitle', event.target.value)} /></label>
          <label className="full">{t('campaigns.successMessage')}<textarea rows="2" value={form.content.success_message} onChange={(event) => updateContent('success_message', event.target.value)} /></label>
          {[0, 1, 2].map((index) => <div className="feature-editor full" key={index}><strong>{t('campaigns.feature')} {index + 1}</strong><input placeholder={t('campaigns.featureTitle')} value={form.content.features[index]?.title || ''} onChange={(event) => updateFeature(index, 'title', event.target.value)} /><input placeholder={t('campaigns.featureBody')} value={form.content.features[index]?.body || ''} onChange={(event) => updateFeature(index, 'body', event.target.value)} /></div>)}
        </div></fieldset>

        <fieldset className="full editor-fieldset"><legend>{t('campaigns.formSections')}</legend><div className="checkbox-grid">
          {['personal', 'academic', 'financial', 'languages', 'motivation'].map((section) => <label className="check-option" key={section}><input type="checkbox" checked={form.enabled_sections.includes(section)} disabled={section === 'personal'} onChange={() => toggleSection(section)} />{t(`publicLanding.${section}`)}</label>)}
        </div></fieldset>

        <div className="full section-builder"><div className="panel-header"><div><h3>{t('campaigns.images')}</h3><small>{t('campaigns.imagesHint')}</small></div><label className="button button-secondary file-button">{t('campaigns.upload')}<input hidden multiple accept="image/jpeg,image/png,image/webp,image/gif" type="file" disabled={busy} onChange={(event) => addFiles([...event.target.files])} /></label></div>
          {form.sections.length ? <div className="section-list">{form.sections.map((section, index) => <article key={`${section.image_url}-${index}`}><img src={section.image_url} alt="" /><label>{t('campaigns.alt')}<input value={section.alt_text} onChange={(event) => updateSection(index, { alt_text: event.target.value })} /></label><div className="section-actions"><button className="button button-small" disabled={!index} type="button" onClick={() => moveSection(index, -1)}>↑</button><button className="button button-small" disabled={index === form.sections.length - 1} type="button" onClick={() => moveSection(index, 1)}>↓</button><button className="button button-danger" type="button" onClick={() => removeSection(index)}>{t('actions.remove')}</button></div></article>)}</div> : <p className="muted">{t('campaigns.noImages')}</p>}
        </div>
        <div className="form-actions full"><button className="button button-primary" disabled={busy} type="submit">{busy ? t('actions.saving') : editingId ? t('products.saveChanges') : t('campaigns.create')}</button></div>
      </form>
    </section>}

    {!items ? <Loading label={t('actions.loading')} /> : !items.length ? <EmptyState title={t('campaigns.emptyTitle')} body={t('campaigns.emptyBody')} /> : <section className="cards-grid campaign-grid">{items.map((item) => <article className="campaign-card" key={item.id}>
      {item.sections[0] ? <img src={item.sections[0].image_url} alt={item.sections[0].alt_text} /> : <div className="campaign-placeholder">◇</div>}
      <div><div className="panel-header"><small>{item.name}</small><span className={`badge ${item.published ? 'badge-client' : 'badge-contacte'}`}>{item.published ? t('campaigns.published') : t('campaigns.draft')}</span></div><h2>{item.title}</h2><p>{item.subtitle}</p><code>{config.publicUrl}/p/{item.slug}</code></div>
      <footer><a className="button button-secondary" href={`/p/${item.slug}`} target="_blank" rel="noreferrer">{t('campaigns.preview')}</a>{canEdit && <><button className="button button-ghost" type="button" onClick={() => startEdit(item)}>{t('actions.edit')}</button><button className="button button-ghost" type="button" onClick={() => action(() => api.post(`/landing-pages/${item.id}/duplicate`), t('campaigns.duplicated'))}>{t('campaigns.duplicate')}</button><button className="button button-ghost" type="button" onClick={() => action(() => api.put(`/landing-pages/${item.id}`, { published: !item.published }), t('campaigns.publicationUpdated'))}>{item.published ? t('campaigns.unpublish') : t('campaigns.publish')}</button></>}{canDelete && <button className="button button-danger" type="button" onClick={() => window.confirm(t('campaigns.confirmDelete').replace('{name}', item.name)) && action(() => api.delete(`/landing-pages/${item.id}`), t('campaigns.deleted'))}>{t('actions.delete')}</button>}</footer>
    </article>)}</section>}
  </div>;
}
