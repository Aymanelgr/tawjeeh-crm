import { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import axios from 'axios';
import Logo from '../components/Logo';
import Loading from '../components/Loading';
import { config } from '../config';
import { useMetadata } from '../config/MetadataContext';
import { useI18n } from '../i18n/I18nContext';

const initialForm = {
  first_name: '', last_name: '', phone: '', email: '', city: '', program: '', academic_score: '', budget: '',
  financing_capacity: '', financing_source: '', french_level: 'A1', english_level: 'A1', certificates: '', languages: '',
  motivation: '', study_objectives: '', open_answers: { intent: '' }, consent_given: false,
};

export default function PublicLandingPage() {
  const { slug } = useParams();
  const { t, lang, setLang } = useI18n();
  const metadata = useMetadata();
  const formRef = useRef(null);
  const [landing, setLanding] = useState(null);
  const [form, setForm] = useState(initialForm);
  const [step, setStep] = useState(0);
  const [state, setState] = useState({ loading: true, sending: false, error: '', success: false });

  useEffect(() => {
    axios.get(`${config.apiBaseUrl}/public/landing-pages/${slug}`)
      .then((response) => { setLanding(response.data); setState((current) => ({ ...current, loading: false })); })
      .catch(() => setState({ loading: false, sending: false, error: t('public.unavailable'), success: false }));
  }, [slug, t]);

  const enabled = landing?.form_config?.enabled_sections || ['personal', 'academic', 'financial', 'languages', 'motivation'];
  const steps = [
    { id: 'personal', label: t('publicLanding.personal') },
    { id: 'academic', label: t('publicLanding.academic') },
    { id: 'financial', label: t('publicLanding.financial') },
    { id: 'languages', label: t('publicLanding.languages') },
    { id: 'motivation', label: t('publicLanding.motivation') },
  ].filter((item) => item.id === 'personal' || enabled.includes(item.id));
  const content = landing?.form_config?.content || {};
  const current = steps[Math.min(step, steps.length - 1)];
  const isLast = step === steps.length - 1;
  const set = (field, value) => setForm((valueNow) => ({ ...valueNow, [field]: value }));

  const next = () => {
    if (!formRef.current?.reportValidity()) return;
    setStep((value) => Math.min(value + 1, steps.length - 1));
    document.getElementById('assessment')?.scrollIntoView({ behavior: 'smooth' });
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!isLast) { next(); return; }
    setState((value) => ({ ...value, sending: true, error: '' }));
    const payload = {
      ...form,
      academic_score: Number(form.academic_score || 0), budget: Number(form.budget || 0),
      certificates: form.certificates.split(',').map((value) => value.trim()).filter(Boolean),
      languages: form.languages.split(',').map((value) => value.trim()).filter(Boolean),
    };
    try {
      await axios.post(`${config.apiBaseUrl}/public/landing-pages/${slug}/submit`, payload);
      setState({ loading: false, sending: false, error: '', success: true });
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (error) {
      const detail = error.response?.data?.detail;
      const message = Array.isArray(detail) ? detail.map((item) => item.msg).join(', ') : detail;
      setState((value) => ({ ...value, sending: false, error: message || t('publicLanding.submitError') }));
    }
  };

  if (state.loading) return <div className="public-page"><Loading label={t('public.loading')} /></div>;
  if (!landing) return <div className="public-page"><div className="public-error"><Logo size={44} /><h1>{t('public.unavailable')}</h1><p>{state.error}</p></div></div>;
  if (state.success) return <div className="public-page"><div className="public-success"><Logo size={48} /><div className="success-icon">✓</div><h1>{t('public.thanks')}, {form.first_name}!</h1><p>{content.success_message || t('public.sent')}</p></div></div>;

  const consent = lang === 'fr' ? metadata.consent_text_fr : metadata.consent_text_en;
  return <div className="public-page">
    <header className="public-topbar"><div className="public-brand"><Logo size={38} /><strong>{metadata.organization_name}</strong></div><button className="public-lang" type="button" onClick={() => setLang(lang === 'en' ? 'fr' : 'en')}>{lang === 'en' ? 'Français' : 'English'}</button></header>
    <section className="public-hero"><div className="public-hero-grid"><div className="public-hero-copy">
      {content.eyebrow && <p className="eyebrow">{content.eyebrow}</p>}<h1>{landing.title}</h1><p className="hero-lead">{landing.subtitle}</p>
      <div className="hero-actions"><a href="#assessment" className="button button-primary">{content.cta_label || t('publicLanding.start')}</a></div>
    </div>{landing.sections?.[0] && <div className="public-hero-image"><img src={landing.sections[0].image_url} alt={landing.sections[0].alt_text} /></div>}</div></section>

    {landing.sections?.length > 1 && <section className="public-gallery">{landing.sections.slice(1).map((section) => <figure key={section.id}><img src={section.image_url} alt={section.alt_text} loading="lazy" />{section.alt_text && <figcaption>{section.alt_text}</figcaption>}</figure>)}</section>}
    {content.features?.some((feature) => feature.title || feature.body) && <section className="public-features">{content.features.filter((feature) => feature.title || feature.body).map((feature, index) => <article key={`${feature.title}-${index}`}><span className="feature-number">0{index + 1}</span><h3>{feature.title}</h3><p>{feature.body}</p></article>)}</section>}

    <section id="assessment" className="public-form-section"><div className="form-intro"><p className="eyebrow">{t('publicLanding.formEyebrow')}</p><h2>{content.form_title || t('publicLanding.formTitle')}</h2><p>{content.form_subtitle || t('publicLanding.formSubtitle')}</p></div>
      <div className="form-progress"><div><span style={{ width: `${((step + 1) / steps.length) * 100}%` }} /></div><small>{t('onboarding.step')} {step + 1} {t('onboarding.of')} {steps.length} · {current.label}</small></div>
      {state.error && <div className="alert alert-error" role="alert">{state.error}</div>}
      <form ref={formRef} className="student-form" onSubmit={submit}>
        {current.id === 'personal' && <fieldset><legend>{current.label}</legend><div className="form-grid">
          <label>{t('leadDetail.firstName')}<input required autoComplete="given-name" value={form.first_name} onChange={(event) => set('first_name', event.target.value)} /></label>
          <label>{t('leadDetail.lastName')}<input required autoComplete="family-name" value={form.last_name} onChange={(event) => set('last_name', event.target.value)} /></label>
          <label>{t('leadDetail.phone')}<input required autoComplete="tel" value={form.phone} onChange={(event) => set('phone', event.target.value)} /></label>
          <label>{t('leadDetail.email')}<input required type="email" autoComplete="email" value={form.email} onChange={(event) => set('email', event.target.value)} /></label>
          <label>{t('leadDetail.city')}<input autoComplete="address-level2" value={form.city} onChange={(event) => set('city', event.target.value)} /></label>
        </div></fieldset>}
        {current.id === 'academic' && <fieldset><legend>{current.label}</legend><div className="form-grid"><label>{t('leadDetail.program')}<input value={form.program} onChange={(event) => set('program', event.target.value)} /></label><label>{t('leadDetail.grade')}<input type="number" min="0" max="20" step="0.1" value={form.academic_score} onChange={(event) => set('academic_score', event.target.value)} /></label></div></fieldset>}
        {current.id === 'financial' && <fieldset><legend>{current.label}</legend><div className="form-grid">
          <label>{t('publicLanding.budgetLabel')} ({metadata.currency_code})<input type="number" min="0" value={form.budget} onChange={(event) => set('budget', event.target.value)} /></label>
          <label>{t('leadDetail.financingCapacity')}<select value={form.financing_capacity} onChange={(event) => set('financing_capacity', event.target.value)}><option value="">{t('publicLanding.select')}</option>{metadata.financing_options.map((option) => <option key={option} value={option}>{t(`financing.${option}`)}</option>)}</select></label>
          <label>{t('leadDetail.financingSource')}<input value={form.financing_source} onChange={(event) => set('financing_source', event.target.value)} /></label>
        </div></fieldset>}
        {current.id === 'languages' && <fieldset><legend>{current.label}</legend><div className="form-grid">
          <label>{t('leadDetail.french')}<select value={form.french_level} onChange={(event) => set('french_level', event.target.value)}>{metadata.language_levels.map((value) => <option key={value}>{value}</option>)}</select></label>
          <label>{t('leadDetail.english')}<select value={form.english_level} onChange={(event) => set('english_level', event.target.value)}>{metadata.language_levels.map((value) => <option key={value}>{value}</option>)}</select></label>
          <label>{t('leadDetail.certificates')}<input value={form.certificates} onChange={(event) => set('certificates', event.target.value)} /></label><label>{t('leadDetail.languagesSpoken')}<input value={form.languages} onChange={(event) => set('languages', event.target.value)} /></label>
        </div></fieldset>}
        {current.id === 'motivation' && <fieldset><legend>{current.label}</legend><div className="form-grid">
          <label className="full">{t('publicLanding.motivationQuestion')}<textarea required rows="4" value={form.motivation} onChange={(event) => set('motivation', event.target.value)} /></label>
          <label className="full">{t('publicLanding.goalsQuestion')}<textarea required rows="4" value={form.study_objectives} onChange={(event) => set('study_objectives', event.target.value)} /></label>
          <label className="full">{t('publicLanding.startQuestion')}<input value={form.open_answers.intent} onChange={(event) => setForm({ ...form, open_answers: { intent: event.target.value } })} /></label>
        </div></fieldset>}
        {isLast && <label className="consent"><input required type="checkbox" checked={form.consent_given} onChange={(event) => set('consent_given', event.target.checked)} />{consent}</label>}
        <div className="public-form-actions">{step > 0 && <button className="button button-secondary" type="button" onClick={() => setStep((value) => value - 1)}>{t('actions.back')}</button>}<button className="button button-primary" disabled={state.sending} type="submit">{state.sending ? t('public.submitting') : isLast ? t('publicLanding.submit') : t('onboarding.next')}</button></div>
      </form>
    </section>
    <footer className="public-footer"><Logo size={32} /><p>© {new Date().getFullYear()} {metadata.organization_name}</p></footer>
  </div>;
}
