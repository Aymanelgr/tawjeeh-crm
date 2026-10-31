import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import axios from 'axios';
import { config } from '../config.js';

const fallback = {
  organization_name: 'Tawjeeh CRM',
  default_language: 'en',
  currency_code: 'MAD',
  timezone: 'Africa/Casablanca',
  consent_text_en: 'I agree that my information may be used to contact me and prepare my guidance plan.',
  consent_text_fr: 'J’accepte que mes informations soient utilisées pour me contacter et préparer mon plan d’orientation.',
  lead_statuses: ['Nouveau', 'À contacter', 'Contacté', 'Qualifié', 'Opportunité', 'Client', 'Perdu'],
  language_levels: ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'],
  financing_options: ['Limited', 'Medium', 'Good', 'High'],
  purchase_statuses: ['pending', 'paid', 'cancelled', 'refunded'],
  score_weights: { academic: 25, budget: 20, language: 15, motivation: 15, compatibility: 15, intent: 10 },
};

const MetadataContext = createContext(fallback);

export function MetadataProvider({ children }) {
  const [metadata, setMetadata] = useState(fallback);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let active = true;
    axios.get(`${config.apiBaseUrl}/metadata`)
      .then((response) => {
        if (!active) return;
        const next = { ...fallback, ...response.data };
        window.__APP_METADATA__ = next;
        setMetadata(next);
      })
      .catch(() => { window.__APP_METADATA__ = fallback; })
      .finally(() => { if (active) setReady(true); });
    return () => { active = false; };
  }, []);

  const value = useMemo(() => ({ ...metadata, ready }), [metadata, ready]);
  return <MetadataContext.Provider value={value}>{children}</MetadataContext.Provider>;
}

export function useMetadata() {
  return useContext(MetadataContext);
}
