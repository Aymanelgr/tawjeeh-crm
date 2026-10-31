import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import {
  clearSession,
  completeLoginIfPresent,
  ensureFreshSession,
  loadSession,
  refreshSession,
  startLogin,
  startLogout,
} from './oidc';

export const keycloak = {
  authenticated: false,
  token: undefined,
  refreshToken: undefined,
  idToken: undefined,
  tokenParsed: undefined,
  login: () => startLogin(),
  logout: () => startLogout(),
  updateToken: async (minValidity = 5) => {
    const session = await ensureFreshSession(minValidity);
    if (!session) {
      keycloak.authenticated = false;
      return false;
    }
    applySession(session);
    return true;
  },
};

function applySession(session) {
  if (!session) {
    keycloak.authenticated = false;
    keycloak.token = undefined;
    keycloak.refreshToken = undefined;
    keycloak.idToken = undefined;
    keycloak.tokenParsed = undefined;
    return;
  }
  keycloak.authenticated = true;
  keycloak.token = session.access_token;
  keycloak.refreshToken = session.refresh_token;
  keycloak.idToken = session.id_token;
  keycloak.tokenParsed = session.tokenParsed;
}

async function initialize() {
  try {
    const session = (await completeLoginIfPresent()) || loadSession();
    if (session) {
      applySession(session);
      return true;
    }
  } catch (error) {
    clearSession();
    applySession(null);
    throw error;
  }
  applySession(null);
  return false;
}

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [state, setState] = useState({ ready: false, authenticated: false, error: null });

  useEffect(() => {
    let active = true;
    initialize()
      .then((authenticated) => {
        if (active) setState({ ready: true, authenticated: !!authenticated, error: null });
      })
      .catch((error) => {
        if (active) setState({ ready: true, authenticated: false, error });
      });

    const timer = window.setInterval(() => {
      const session = loadSession();
      if (!session) return;
      refreshSession(session)
        .then((fresh) => {
          applySession(fresh);
          setState((current) => ({ ...current, authenticated: true, error: null }));
        })
        .catch(() => startLogin());
    }, 30000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const value = useMemo(() => {
    const roles = new Set(keycloak.tokenParsed?.realm_access?.roles || []);
    return {
      ...state,
      keycloak,
      token: keycloak.token,
      username: keycloak.tokenParsed?.preferred_username || '',
      displayName: keycloak.tokenParsed?.name || keycloak.tokenParsed?.preferred_username || '',
      roles,
      hasRole: (...allowed) => allowed.some((role) => roles.has(role)),
      login: () => startLogin(),
      logout: () => startLogout(),
    };
  }, [state]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used within AuthProvider');
  return value;
}
