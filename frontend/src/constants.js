const LABELS = {
  en: {
    Nouveau: 'New', 'À contacter': 'To contact', Contacté: 'Contacted', Qualifié: 'Qualified',
    Opportunité: 'Opportunity', Client: 'Client', Perdu: 'Lost',
  },
  fr: {
    Nouveau: 'Nouveau', 'À contacter': 'À contacter', Contacté: 'Contacté', Qualifié: 'Qualifié',
    Opportunité: 'Opportunité', Client: 'Client', Perdu: 'Perdu',
  },
};

export function statusLabel(value, tOrLang) {
  if (typeof tOrLang === 'function') {
    const translated = tOrLang(`status.${value}`);
    return translated !== `status.${value}` ? translated : LABELS.en[value] ?? value;
  }
  const lang = typeof tOrLang === 'string' ? tOrLang : localStorage.getItem('tawjeeh.lang') || 'en';
  return LABELS[lang]?.[value] || LABELS.en[value] || value || '—';
}

export function formatDate(value) {
  const lang = localStorage.getItem('tawjeeh.lang') || 'en';
  return new Date(value).toLocaleDateString(lang === 'fr' ? 'fr-FR' : 'en-US', { year: 'numeric', month: 'short', day: 'numeric' });
}

export function formatDateTime(value) {
  const lang = localStorage.getItem('tawjeeh.lang') || 'en';
  return new Date(value).toLocaleString(lang === 'fr' ? 'fr-FR' : 'en-US', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

export function formatMoney(value) {
  const lang = localStorage.getItem('tawjeeh.lang') || 'en';
  const currency = window.__APP_METADATA__?.currency_code || 'MAD';
  return new Intl.NumberFormat(lang === 'fr' ? 'fr-FR' : 'en-US', { style: 'currency', currency, maximumFractionDigits: 2 }).format(Number(value));
}
