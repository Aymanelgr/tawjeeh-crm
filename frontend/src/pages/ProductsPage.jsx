import { useEffect, useState } from 'react';
import { api, errorMessage, uploadImage } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import EmptyState from '../components/EmptyState';
import Loading from '../components/Loading';
import PageHeader from '../components/PageHeader';
import { useToast } from '../components/ToastProvider';
import { useMetadata } from '../config/MetadataContext';
import { formatMoney } from '../constants';
import { useI18n } from '../i18n/I18nContext';

const newProduct = () => ({ name: '', category: '', description: '', price: '', active: true, image_url: '' });

export default function ProductsPage() {
  const auth = useAuth(); const { t } = useI18n(); const metadata = useMetadata(); const { notify } = useToast();
  const canEdit = auth.hasRole('admin', 'manager'); const canDelete = auth.hasRole('admin');
  const [products, setProducts] = useState(null); const [form, setForm] = useState(newProduct());
  const [editingId, setEditingId] = useState(null); const [busy, setBusy] = useState(false); const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');
  const load = () => api.get('/products').then((response) => setProducts(response.data)).catch((err) => setError(errorMessage(err)));
  useEffect(() => { load(); }, []);
  const reset = () => { setForm(newProduct()); setEditingId(null); };

  const submit = async (event) => {
    event.preventDefault(); setError(''); setBusy(true);
    try {
      const payload = { ...form, price: Number(form.price), image_url: form.image_url || null };
      if (editingId) await api.put(`/products/${editingId}`, payload); else await api.post('/products', payload);
      notify(editingId ? t('products.updated') : t('products.created')); reset(); await load();
    } catch (err) { setError(errorMessage(err)); } finally { setBusy(false); }
  };
  const startEdit = (product) => { setEditingId(product.id); setForm({ ...product, price: String(product.price), image_url: product.image_url || '' }); window.scrollTo({ top: 0, behavior: 'smooth' }); };
  const upload = async (file) => { if (!file) return; setBusy(true); setError(''); try { const result = await uploadImage(file); setForm((current) => ({ ...current, image_url: result.url })); notify(t('products.imageReady')); } catch (err) { setError(errorMessage(err)); } finally { setBusy(false); } };
  const toggle = async (product) => { try { await api.put(`/products/${product.id}`, { active: !product.active }); notify(t('products.statusUpdated')); await load(); } catch (err) { setError(errorMessage(err)); } };
  const remove = async (product) => { if (!window.confirm(t('products.confirmDelete').replace('{name}', product.name))) return; try { await api.delete(`/products/${product.id}`); notify(t('products.deleted')); await load(); } catch (err) { setError(errorMessage(err)); } };
  const visible = products?.filter((product) => filter === 'all' || (filter === 'active' ? product.active : !product.active));

  return <div className="page">
    <PageHeader eyebrow={t('products.eyebrow')} title={t('products.title')} subtitle={t('products.subtitle')} actions={products && <div className="segmented"><button className={filter === 'all' ? 'active' : ''} type="button" onClick={() => setFilter('all')}>{t('products.all')}</button><button className={filter === 'active' ? 'active' : ''} type="button" onClick={() => setFilter('active')}>{t('products.active')}</button><button className={filter === 'inactive' ? 'active' : ''} type="button" onClick={() => setFilter('inactive')}>{t('products.inactive')}</button></div>} />
    {error && <div className="alert alert-error" role="alert">{error}</div>}
    {canEdit && <section className="panel product-editor"><div className="panel-header"><div><h2>{editingId ? t('products.edit') : t('products.add')}</h2><small>{t('products.editorHint')}</small></div>{editingId && <button className="button button-ghost" type="button" onClick={reset}>{t('actions.cancel')}</button>}</div>
      <form className="form-grid" onSubmit={submit}><label>{t('products.name')}<input required value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label><label>{t('products.category')}<input required value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })} /></label>
        <label>{t('products.price')} ({metadata.currency_code})<input required min="0" step="0.01" type="number" value={form.price} onChange={(event) => setForm({ ...form, price: event.target.value })} /></label><label>{t('leads.status')}<select value={String(form.active)} onChange={(event) => setForm({ ...form, active: event.target.value === 'true' })}><option value="true">{t('products.active')}</option><option value="false">{t('products.inactive')}</option></select></label>
        <label className="full">{t('products.description')}<textarea required rows="3" value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></label><label className="full">{t('products.upload')}<input accept="image/jpeg,image/png,image/webp,image/gif" type="file" disabled={busy} onChange={(event) => upload(event.target.files?.[0])} /></label>
        {form.image_url && <div className="image-preview full"><img src={form.image_url} alt={t('products.preview')} /></div>}<div className="form-actions full"><button className="button button-primary" disabled={busy} type="submit">{busy ? t('actions.saving') : editingId ? t('products.saveChanges') : t('products.create')}</button></div>
      </form></section>}
    {!products ? <Loading label={t('actions.loading')} /> : !visible.length ? <EmptyState title={t('products.emptyTitle')} body={t('products.emptyBody')} /> : <section className="cards-grid">{visible.map((product) => <article className="product-card" key={product.id}>
      <div className="product-image">{product.image_url ? <img src={product.image_url} alt="" /> : <span>{product.category.slice(0, 1).toUpperCase()}</span>}</div><div><small>{product.category}</small><h2>{product.name}</h2><p>{product.description}</p><strong>{formatMoney(product.price)}</strong></div>
      <footer><span className={`badge ${product.active ? 'badge-client' : 'badge-perdu'}`}>{product.active ? t('products.active') : t('products.inactive')}</span>{canEdit && <><button className="button button-ghost" type="button" onClick={() => startEdit(product)}>{t('actions.edit')}</button><button className="button button-ghost" type="button" onClick={() => toggle(product)}>{product.active ? t('products.disable') : t('products.enable')}</button></>}{canDelete && <button className="button button-danger" type="button" onClick={() => remove(product)}>{t('actions.delete')}</button>}</footer>
    </article>)}</section>}
  </div>;
}
