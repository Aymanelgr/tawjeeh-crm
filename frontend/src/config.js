const fallback = {
  publicUrl: window.location.origin,
  apiBaseUrl: '/api/v1',
  keycloakUrl: `${window.location.origin}/auth`,
  keycloakRealm: 'tawjeeh',
  keycloakClientId: 'tawjeeh-web',
};

export const config = { ...fallback, ...(window.__APP_CONFIG__ || {}) };
