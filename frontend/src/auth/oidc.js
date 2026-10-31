import { config } from '../config';

const STATE_KEY = 'tawjeeh.oauth.state';
const REDIRECT_KEY = 'tawjeeh.oauth.redirect';
const SESSION_KEY = 'tawjeeh.oauth.session';

function parseJwt(token) {
  const payload = token.split('.')[1];
  const normalized = payload.replace(/-/g, '+').replace(/_/g, '/');
  return JSON.parse(atob(normalized));
}

function authBase() {
  return `${config.keycloakUrl}/realms/${config.keycloakRealm}/protocol/openid-connect`;
}

function currentRedirectUri() {
  const url = new URL(window.location.href);
  url.search = '';
  url.hash = '';
  return url.toString();
}

export function loadSession() {
  const raw = sessionStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    sessionStorage.removeItem(SESSION_KEY);
    return null;
  }
}

function saveSession(session) {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function clearSession() {
  sessionStorage.removeItem(SESSION_KEY);
  sessionStorage.removeItem(STATE_KEY);
  sessionStorage.removeItem(REDIRECT_KEY);
}

export function startLogin() {
  const state = `${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
  const redirectUri = currentRedirectUri();
  sessionStorage.setItem(STATE_KEY, state);
  sessionStorage.setItem(REDIRECT_KEY, redirectUri);
  const params = new URLSearchParams({
    client_id: config.keycloakClientId,
    redirect_uri: redirectUri,
    response_type: 'code',
    scope: 'openid',
    state,
  });
  window.location.assign(`${authBase()}/auth?${params}`);
}

export function startLogout() {
  const session = loadSession();
  clearSession();
  const params = new URLSearchParams({
    client_id: config.keycloakClientId,
    post_logout_redirect_uri: window.location.origin,
  });
  if (session?.id_token) {
    params.set('id_token_hint', session.id_token);
  }
  window.location.assign(`${authBase()}/logout?${params}`);
}

async function exchangeCode(code, redirectUri) {
  const body = new URLSearchParams({
    grant_type: 'authorization_code',
    code,
    redirect_uri: redirectUri,
    client_id: config.keycloakClientId,
  });
  const response = await fetch(`${authBase()}/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body,
  });
  if (!response.ok) {
    throw new Error(`Token exchange failed (${response.status})`);
  }
  const data = await response.json();
  return {
    access_token: data.access_token,
    refresh_token: data.refresh_token,
    id_token: data.id_token,
    expires_at: Date.now() + (data.expires_in * 1000),
    tokenParsed: parseJwt(data.access_token),
  };
}

export async function completeLoginIfPresent() {
  const params = new URLSearchParams(window.location.search);
  const code = params.get('code');
  const state = params.get('state');
  if (!code) return null;

  const expected = sessionStorage.getItem(STATE_KEY);
  if (!expected || expected !== state) {
    throw new Error('Invalid OAuth state');
  }

  const redirectUri = sessionStorage.getItem(REDIRECT_KEY) || currentRedirectUri();
  const session = await exchangeCode(code, redirectUri);
  saveSession(session);
  sessionStorage.removeItem(STATE_KEY);
  sessionStorage.removeItem(REDIRECT_KEY);
  window.history.replaceState({}, document.title, redirectUri);
  return session;
}

export async function refreshSession(session) {
  const body = new URLSearchParams({
    grant_type: 'refresh_token',
    refresh_token: session.refresh_token,
    client_id: config.keycloakClientId,
  });
  const response = await fetch(`${authBase()}/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body,
  });
  if (!response.ok) {
    throw new Error(`Refresh token failed (${response.status})`);
  }
  const data = await response.json();
  const updated = {
    access_token: data.access_token,
    refresh_token: data.refresh_token || session.refresh_token,
    id_token: data.id_token || session.id_token,
    expires_at: Date.now() + (data.expires_in * 1000),
    tokenParsed: parseJwt(data.access_token),
  };
  saveSession(updated);
  return updated;
}

export async function ensureFreshSession(minValiditySeconds = 30) {
  let session = loadSession();
  if (!session) return null;
  const remainingMs = session.expires_at - Date.now();
  if (remainingMs > minValiditySeconds * 1000) return session;
  return refreshSession(session);
}
