import { useEffect, useMemo, useState } from 'react';
import { api, errorMessage } from '../api/client';
import EmptyState from '../components/EmptyState';
import Loading from '../components/Loading';
import PageHeader from '../components/PageHeader';
import { useToast } from '../components/ToastProvider';
import { useI18n } from '../i18n/I18nContext';
import './users.css';

const blankUser = () => ({
  username: '', email: '', first_name: '', last_name: '', role: 'sales_agent', initial_password: '',
});

function generatePassword() {
  const random = new Uint32Array(12);
  window.crypto.getRandomValues(random);
  const alphabet = 'abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#$%';
  return `Ta1!${[...random].map((value) => alphabet[value % alphabet.length]).join('')}`;
}

function roleKey(role) {
  return role === 'sales_agent' ? 'Sales' : role === 'manager' ? 'Manager' : 'Admin';
}

export default function UsersPage() {
  const { t } = useI18n();
  const { notify } = useToast();
  const [users, setUsers] = useState(null);
  const [roles, setRoles] = useState([]);
  const [passwordRequests, setPasswordRequests] = useState([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState(blankUser());
  const [editing, setEditing] = useState(null);
  const [resetting, setResetting] = useState(null);
  const [temporaryPassword, setTemporaryPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const load = async () => {
    try {
      const [userResponse, roleResponse, requestResponse] = await Promise.all([
        api.get('/users'), api.get('/users/roles'), api.get('/password-reset-requests', { params: { status: 'pending' } }),
      ]);
      setUsers(userResponse.data);
      setRoles(roleResponse.data);
      setPasswordRequests(requestResponse.data);
      window.dispatchEvent(new CustomEvent('password-requests-updated', { detail: requestResponse.data.length }));
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  useEffect(() => { load(); }, []);

  const counts = useMemo(() => Object.fromEntries(roles.map((role) => [role.name, users?.filter((user) => user.enabled && user.roles.includes(role.name)).length || 0])), [roles, users]);

  const closeCreate = () => { setCreateOpen(false); setForm(blankUser()); };
  const createUser = async (event) => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      await api.post('/users', form);
      notify(t('users.created'));
      closeCreate(); await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const startEdit = (user) => setEditing({
    id: user.id, username: user.username, email: user.email, first_name: user.first_name,
    last_name: user.last_name, role: user.roles[0] || 'sales_agent', enabled: user.enabled,
  });

  const updateUser = async (event) => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      const { id } = editing;
      const payload = { email: editing.email, first_name: editing.first_name, last_name: editing.last_name, role: editing.role, enabled: editing.enabled };
      await api.patch(`/users/${id}`, payload);
      notify(t('users.updated'));
      setEditing(null); await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const toggleUser = async (user) => {
    setBusy(true); setError('');
    try {
      await api.patch(`/users/${user.id}`, { enabled: !user.enabled });
      notify(user.enabled ? t('users.disabled') : t('users.enabled'));
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const openReset = (user, requestId = null) => { setResetting({ ...user, requestId }); setTemporaryPassword(generatePassword()); };
  const resetPassword = async (event) => {
    event.preventDefault(); setBusy(true); setError('');
    try {
      await api.post(`/users/${resetting.id}/reset-password`, { temporary_password: temporaryPassword });
      if (resetting.requestId) await api.patch(`/password-reset-requests/${resetting.requestId}`, { status: 'completed' });
      notify(t('users.passwordReset'));
      setResetting(null); setTemporaryPassword(''); await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  const dismissRequest = async (requestId) => {
    setBusy(true); setError('');
    try {
      await api.patch(`/password-reset-requests/${requestId}`, { status: 'dismissed' });
      notify(t('users.requestDismissed'));
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  };

  return (
    <div className="page">
      <PageHeader
        eyebrow={t('users.eyebrow')}
        title={t('users.title')}
        subtitle={t('users.subtitle')}
        actions={<button className="button button-primary" type="button" onClick={() => { setCreateOpen(true); setForm({ ...blankUser(), initial_password: generatePassword() }); }}>{t('users.add')}</button>}
      />
      {error && <div className="alert alert-error" role="alert">{error}</div>}

      {passwordRequests.length > 0 && <section className="password-request-panel" id="password-requests">
        <div className="password-request-heading">
          <span className="password-request-icon" aria-hidden="true">!</span>
          <div><p className="eyebrow">{t('users.requestEyebrow')}</p><h2>{t('users.requestTitle').replace('{count}', String(passwordRequests.length))}</h2><p>{t('users.requestBody')}</p></div>
        </div>
        <div className="password-request-list">
          {passwordRequests.map((passwordRequest) => {
            const account = users?.find((user) => user.id === passwordRequest.keycloak_user_id);
            return <article className="password-request-item" key={passwordRequest.id}>
              <div className="password-request-user"><strong>@{passwordRequest.username}</strong><small>{passwordRequest.email || t('users.noEmail')} · {new Date(passwordRequest.created_at).toLocaleString()}</small></div>
              <div className="password-request-actions"><button className="button button-primary" disabled={busy || !account} type="button" onClick={() => openReset(account, passwordRequest.id)}>{t('users.issuePassword')}</button><button className="button button-ghost" disabled={busy} type="button" onClick={() => dismissRequest(passwordRequest.id)}>{t('users.dismissRequest')}</button></div>
            </article>;
          })}
        </div>
      </section>}

      <section className="role-policy-grid" aria-label={t('users.roles')}>
        {roles.map((role) => <article className={`role-policy role-${role.name}`} key={role.name}>
          <span className="role-mark" aria-hidden="true">{role.name === 'admin' ? 'A' : role.name === 'manager' ? 'M' : 'S'}</span>
          <div><small>{t('users.activeCount').replace('{count}', String(counts[role.name] || 0))}</small><h2>{t(`users.role${roleKey(role.name)}`)}</h2><p>{t(`users.role${roleKey(role.name)}Body`)}</p></div>
        </article>)}
      </section>

      {createOpen && <section className="panel user-editor">
        <div className="panel-header"><div><h2>{t('users.createTitle')}</h2><small>{t('users.createHint')}</small></div><button className="button button-ghost" type="button" onClick={closeCreate}>{t('actions.cancel')}</button></div>
        <form className="form-grid" onSubmit={createUser}>
          <label>{t('users.firstName')}<input required autoComplete="off" value={form.first_name} onChange={(event) => setForm({ ...form, first_name: event.target.value })} /></label>
          <label>{t('users.lastName')}<input required autoComplete="off" value={form.last_name} onChange={(event) => setForm({ ...form, last_name: event.target.value })} /></label>
          <label>{t('users.username')}<input required minLength="3" pattern="[A-Za-z0-9._-]+" autoComplete="off" value={form.username} onChange={(event) => setForm({ ...form, username: event.target.value.toLowerCase() })} /></label>
          <label>{t('users.email')}<input required type="email" autoComplete="off" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
          <label>{t('users.role')}<select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>{roles.map((role) => <option key={role.name} value={role.name}>{t(`users.role${roleKey(role.name)}`)}</option>)}</select></label>
          <label>{t('users.temporaryPassword')}<div className="password-field"><input required minLength="12" type="text" autoComplete="new-password" value={form.initial_password} onChange={(event) => setForm({ ...form, initial_password: event.target.value })} /><button className="button button-secondary" type="button" onClick={() => setForm({ ...form, initial_password: generatePassword() })}>{t('users.generate')}</button></div><small>{t('users.passwordHint')}</small></label>
          <div className="form-actions full"><button className="button button-primary" disabled={busy} type="submit">{busy ? t('actions.saving') : t('users.create')}</button></div>
        </form>
      </section>}

      {editing && <section className="panel user-editor">
        <div className="panel-header"><div><h2>{t('users.editTitle')}</h2><small>@{editing.username}</small></div><button className="button button-ghost" type="button" onClick={() => setEditing(null)}>{t('actions.cancel')}</button></div>
        <form className="form-grid" onSubmit={updateUser}>
          <label>{t('users.firstName')}<input required value={editing.first_name} onChange={(event) => setEditing({ ...editing, first_name: event.target.value })} /></label>
          <label>{t('users.lastName')}<input required value={editing.last_name} onChange={(event) => setEditing({ ...editing, last_name: event.target.value })} /></label>
          <label>{t('users.email')}<input required type="email" value={editing.email} onChange={(event) => setEditing({ ...editing, email: event.target.value })} /></label>
          <label>{t('users.role')}<select value={editing.role} onChange={(event) => setEditing({ ...editing, role: event.target.value })}>{roles.map((role) => <option key={role.name} value={role.name}>{t(`users.role${roleKey(role.name)}`)}</option>)}</select></label>
          <label>{t('users.accountStatus')}<select value={String(editing.enabled)} onChange={(event) => setEditing({ ...editing, enabled: event.target.value === 'true' })}><option value="true">{t('users.active')}</option><option value="false">{t('users.inactive')}</option></select></label>
          <div className="form-actions full"><button className="button button-primary" disabled={busy} type="submit">{busy ? t('actions.saving') : t('actions.save')}</button></div>
        </form>
      </section>}

      {resetting && <section className="panel password-reset-panel">
        <div className="panel-header"><div><h2>{t('users.resetTitle')}</h2><small>{resetting.display_name} · @{resetting.username}</small></div><button className="button button-ghost" type="button" onClick={() => setResetting(null)}>{t('actions.cancel')}</button></div>
        <form onSubmit={resetPassword}><label>{t('users.newTemporaryPassword')}<div className="password-field"><input required minLength="12" type="text" autoComplete="new-password" value={temporaryPassword} onChange={(event) => setTemporaryPassword(event.target.value)} /><button className="button button-secondary" type="button" onClick={() => setTemporaryPassword(generatePassword())}>{t('users.generate')}</button></div><small>{t('users.resetHint')}</small></label><div className="form-actions"><button className="button button-primary" disabled={busy} type="submit">{t('users.resetAction')}</button></div></form>
      </section>}

      {!users ? <Loading label={t('actions.loading')} /> : !users.length ? <EmptyState title={t('users.emptyTitle')} body={t('users.emptyBody')} /> : <section className="panel table-panel users-table">
        <div className="panel-header"><div><h2>{t('users.directory')}</h2><small>{t('users.total').replace('{count}', String(users.length))}</small></div></div>
        <div className="table-wrap"><table><thead><tr><th>{t('users.user')}</th><th>{t('users.role')}</th><th>{t('users.accountStatus')}</th><th>{t('users.password')}</th><th>{t('users.createdAt')}</th><th>{t('users.actions')}</th></tr></thead>
          <tbody>{users.map((user) => <tr key={user.id}>
            <td><div className="table-user"><span>{user.display_name.charAt(0).toUpperCase()}</span><div><strong>{user.display_name}</strong><small>@{user.username} · {user.email}</small></div></div></td>
            <td><span className={`role-badge role-badge-${user.roles[0] || 'none'}`}>{user.roles[0] ? t(`users.role${roleKey(user.roles[0])}`) : '—'}</span></td>
            <td><span className={`badge ${user.enabled ? 'badge-client' : 'badge-lost'}`}>{user.enabled ? t('users.active') : t('users.inactive')}</span></td>
            <td>{user.required_actions.includes('UPDATE_PASSWORD') ? <span className="first-login-badge">{t('users.firstLogin')}</span> : <span className="muted">{t('users.configured')}</span>}</td>
            <td>{user.created_at ? new Date(user.created_at).toLocaleDateString() : '—'}</td>
            <td><div className="table-actions"><button className="button button-ghost" type="button" onClick={() => startEdit(user)}>{t('actions.edit')}</button><button className="button button-ghost" type="button" onClick={() => openReset(user)}>{t('users.reset')}</button><button className={`button ${user.enabled ? 'button-danger' : 'button-secondary'}`} disabled={busy} type="button" onClick={() => toggleUser(user)}>{user.enabled ? t('users.disable') : t('users.enable')}</button></div></td>
          </tr>)}</tbody></table></div>
      </section>}
    </div>
  );
}
