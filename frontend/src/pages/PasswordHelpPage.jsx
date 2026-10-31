import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api, errorMessage } from '../api/client';
import Logo from '../components/Logo';
import { useI18n } from '../i18n/I18nContext';
import './password-help.css';

const COPY = {
  en: {
    eyebrow: 'Account assistance',
    title: 'Password help',
    body: 'Enter your username and your administrator will help you restore access.',
    label: 'Username',
    placeholder: 'Enter your username',
    submit: 'Notify administrator',
    sending: 'Sending request…',
    successTitle: 'Your administrator has been notified',
    successBody: 'They will create a temporary password and share it with you securely. You will choose a new password when you next sign in.',
    back: 'Back to sign in',
    privacy: 'For security, the same confirmation is shown for every request.',
    panelTitle: 'Get back to your workspace',
    panelBody: 'Submit your username. Your administrator will review the request and provide a temporary password securely.',
    step1: 'Submit your username',
    step2: 'An administrator reviews the alert',
    step3: 'Receive a temporary password securely',
  },
  fr: {
    eyebrow: 'Assistance au compte',
    title: 'Aide pour le mot de passe',
    body: 'Saisissez votre identifiant afin que votre administrateur vous aide à rétablir l’accès.',
    label: 'Identifiant',
    placeholder: 'Saisissez votre identifiant',
    submit: 'Notifier l’administrateur',
    sending: 'Envoi de la demande…',
    successTitle: 'Votre administrateur a été informé',
    successBody: 'Il créera un mot de passe temporaire et vous le transmettra de manière sécurisée. Vous choisirez un nouveau mot de passe lors de votre prochaine connexion.',
    back: 'Retour à la connexion',
    privacy: 'Pour votre sécurité, la même confirmation s’affiche pour chaque demande.',
    panelTitle: 'Retrouvez l’accès à votre espace',
    panelBody: 'Envoyez votre identifiant. Votre administrateur vérifiera la demande et vous transmettra un mot de passe temporaire de manière sécurisée.',
    step1: 'Envoyez votre identifiant',
    step2: 'Un administrateur traite l’alerte',
    step3: 'Recevez le mot de passe en toute sécurité',
  },
};

export default function PasswordHelpPage() {
  const { lang } = useI18n();
  const copy = COPY[lang] || COPY.en;
  const [username, setUsername] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api.post('/public/password-help', { username });
      setSent(true);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="password-help-page">
      <section className="password-help-story">
        <Logo size={48} showWordmark inverse />
        <div className="password-help-story-copy">
          <p className="eyebrow">{copy.eyebrow}</p>
          <h1>{copy.panelTitle}</h1>
          <p>{copy.panelBody}</p>
          <ol>
            <li><span>01</span>{copy.step1}</li>
            <li><span>02</span>{copy.step2}</li>
            <li><span>03</span>{copy.step3}</li>
          </ol>
        </div>
      </section>
      <section className="password-help-workspace">
        <div className="password-help-card">
          <Logo size={42} showWordmark />
          {!sent ? (
            <>
              <div className="password-help-heading">
                <p className="eyebrow">{copy.eyebrow}</p>
                <h2>{copy.title}</h2>
                <p>{copy.body}</p>
              </div>
              {error && <div className="alert alert-error" role="alert">{error}</div>}
              <form onSubmit={submit}>
                <label>{copy.label}
                  <input required minLength="3" maxLength="100" autoComplete="username" autoFocus value={username} placeholder={copy.placeholder} onChange={(event) => setUsername(event.target.value)} />
                </label>
                <button className="button button-primary button-wide" disabled={busy} type="submit">{busy ? copy.sending : copy.submit}</button>
              </form>
              <small className="password-help-privacy">{copy.privacy}</small>
            </>
          ) : (
            <div className="password-help-success" role="status">
              <span aria-hidden="true">✓</span>
              <h2>{copy.successTitle}</h2>
              <p>{copy.successBody}</p>
            </div>
          )}
          <Link className="password-help-back" to="/login">← {copy.back}</Link>
        </div>
      </section>
    </main>
  );
}
