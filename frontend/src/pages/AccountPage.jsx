import { useEffect, useState } from 'react';
import { api, errorMessage } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import PageHeader from '../components/PageHeader';
import Loading from '../components/Loading';
import { useToast } from '../components/ToastProvider';
import { useI18n } from '../i18n/I18nContext';
import './account.css';

const COPY = {
  en: {
    eyebrow: 'Personal settings',
    title: 'My account',
    subtitle: 'Manage your personal information and secure your password.',
    profile: 'Profile information',
    profileHint: 'These details identify you throughout the workspace.',
    username: 'Username',
    role: 'Access role',
    firstName: 'First name',
    lastName: 'Last name',
    email: 'Work email',
    save: 'Save profile',
    saving: 'Saving…',
    saved: 'Profile updated.',
    security: 'Password and security',
    securityHint: 'Use your current password to authorize a secure password change.',
    currentPassword: 'Current password',
    newPassword: 'New password',
    confirmPassword: 'Confirm new password',
    passwordRule: 'Use at least 12 characters with uppercase, lowercase and a number.',
    changePassword: 'Change password',
    changing: 'Changing…',
    passwordChanged: 'Password changed successfully.',
    mismatch: 'The new passwords do not match.',
    samePassword: 'Choose a new password different from the current one.',
    admin: 'Administrator',
    manager: 'Manager',
    sales_agent: 'Sales advisor',
  },
  fr: {
    eyebrow: 'Paramètres personnels',
    title: 'Mon compte',
    subtitle: 'Gérez vos informations personnelles et sécurisez votre mot de passe.',
    profile: 'Informations du profil',
    profileHint: 'Ces informations vous identifient dans l’espace de travail.',
    username: 'Identifiant',
    role: 'Rôle d’accès',
    firstName: 'Prénom',
    lastName: 'Nom',
    email: 'E-mail professionnel',
    save: 'Enregistrer le profil',
    saving: 'Enregistrement…',
    saved: 'Profil mis à jour.',
    security: 'Mot de passe et sécurité',
    securityHint: 'Utilisez votre mot de passe actuel pour autoriser la modification.',
    currentPassword: 'Mot de passe actuel',
    newPassword: 'Nouveau mot de passe',
    confirmPassword: 'Confirmer le nouveau mot de passe',
    passwordRule: 'Utilisez au moins 12 caractères avec majuscule, minuscule et chiffre.',
    changePassword: 'Modifier le mot de passe',
    changing: 'Modification…',
    passwordChanged: 'Mot de passe modifié.',
    mismatch: 'Les nouveaux mots de passe ne correspondent pas.',
    samePassword: 'Choisissez un mot de passe différent du mot de passe actuel.',
    admin: 'Administrateur',
    manager: 'Responsable',
    sales_agent: 'Conseiller commercial',
  },
};

export default function AccountPage() {
  const auth = useAuth();
  const { lang } = useI18n();
  const { notify } = useToast();
  const copy = COPY[lang] || COPY.en;
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({ first_name: '', last_name: '', email: '' });
  const [passwords, setPasswords] = useState({ current_password: '', new_password: '', confirmation: '' });
  const [profileBusy, setProfileBusy] = useState(false);
  const [passwordBusy, setPasswordBusy] = useState(false);
  const [profileError, setProfileError] = useState('');
  const [passwordError, setPasswordError] = useState('');

  useEffect(() => {
    api.get('/users/me')
      .then((response) => {
        setProfile(response.data);
        setForm({
          first_name: response.data.first_name,
          last_name: response.data.last_name,
          email: response.data.email,
        });
      })
      .catch((error) => setProfileError(errorMessage(error)));
  }, []);

  const saveProfile = async (event) => {
    event.preventDefault();
    setProfileBusy(true);
    setProfileError('');
    try {
      const response = await api.patch('/users/me', form);
      setProfile(response.data);
      notify(copy.saved);
    } catch (error) {
      setProfileError(errorMessage(error));
    } finally {
      setProfileBusy(false);
    }
  };

  const changePassword = async (event) => {
    event.preventDefault();
    setPasswordError('');
    if (passwords.new_password !== passwords.confirmation) {
      setPasswordError(copy.mismatch);
      return;
    }
    if (passwords.new_password === passwords.current_password) {
      setPasswordError(copy.samePassword);
      return;
    }
    setPasswordBusy(true);
    try {
      await api.post('/users/me/password', {
        current_password: passwords.current_password,
        new_password: passwords.new_password,
      });
      setPasswords({ current_password: '', new_password: '', confirmation: '' });
      notify(copy.passwordChanged);
    } catch (error) {
      setPasswordError(errorMessage(error));
    } finally {
      setPasswordBusy(false);
    }
  };

  if (!profile && !profileError) return <Loading label={copy.title} />;

  return (
    <div className="page">
      <PageHeader eyebrow={copy.eyebrow} title={copy.title} subtitle={copy.subtitle} />
      <div className="account-grid">
        <section className="panel account-panel">
          <div className="panel-header"><div><h2>{copy.profile}</h2><small>{copy.profileHint}</small></div></div>
          {profileError && <div className="alert alert-error" role="alert">{profileError}</div>}
          {profile && <>
            <div className="account-identity">
              <span>{profile.display_name?.charAt(0)?.toUpperCase() || 'U'}</span>
              <div><strong>{profile.display_name}</strong><small>@{profile.username}</small></div>
            </div>
            <dl className="account-access">
              <div><dt>{copy.username}</dt><dd>@{profile.username}</dd></div>
              <div><dt>{copy.role}</dt><dd>{profile.roles.map((role) => copy[role] || role).join(' · ')}</dd></div>
            </dl>
            <form className="form-grid" onSubmit={saveProfile}>
              <label>{copy.firstName}<input required autoComplete="given-name" value={form.first_name} onChange={(event) => setForm({ ...form, first_name: event.target.value })} /></label>
              <label>{copy.lastName}<input required autoComplete="family-name" value={form.last_name} onChange={(event) => setForm({ ...form, last_name: event.target.value })} /></label>
              <label className="full">{copy.email}<input required type="email" autoComplete="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
              <div className="form-actions full"><button className="button button-primary" disabled={profileBusy} type="submit">{profileBusy ? copy.saving : copy.save}</button></div>
            </form>
          </>}
        </section>

        <section className="panel account-panel account-security">
          <div className="panel-header"><div><h2>{copy.security}</h2><small>{copy.securityHint}</small></div></div>
          {passwordError && <div className="alert alert-error" role="alert">{passwordError}</div>}
          <form onSubmit={changePassword}>
            <label>{copy.currentPassword}<input required type="password" autoComplete="current-password" value={passwords.current_password} onChange={(event) => setPasswords({ ...passwords, current_password: event.target.value })} /></label>
            <label>{copy.newPassword}<input required minLength="12" maxLength="128" type="password" autoComplete="new-password" value={passwords.new_password} onChange={(event) => setPasswords({ ...passwords, new_password: event.target.value })} /></label>
            <label>{copy.confirmPassword}<input required minLength="12" maxLength="128" type="password" autoComplete="new-password" value={passwords.confirmation} onChange={(event) => setPasswords({ ...passwords, confirmation: event.target.value })} /></label>
            <small className="account-password-rule">{copy.passwordRule}</small>
            <button className="button button-primary" disabled={passwordBusy} type="submit">{passwordBusy ? copy.changing : copy.changePassword}</button>
          </form>
          <div className="account-security-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M12 3 5 6v5c0 4.8 2.8 8.3 7 10 4.2-1.7 7-5.2 7-10V6l-7-3Z" /><path d="m9.5 12 1.7 1.7 3.6-4" /></svg>
            <span>{auth.displayName}</span>
          </div>
        </section>
      </div>
    </div>
  );
}
