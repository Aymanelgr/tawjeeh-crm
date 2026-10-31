#!/bin/sh
set -eu
cat > /usr/share/nginx/html/config.js <<CONFIG
window.__APP_CONFIG__ = {
  publicUrl: "${APP_PUBLIC_URL:-http://127.0.0.1:3000}",
  apiBaseUrl: "/api/v1",
  keycloakUrl: "${APP_KEYCLOAK_URL:-http://127.0.0.1:3000/auth}",
  keycloakRealm: "${APP_KEYCLOAK_REALM:-tawjeeh}",
  keycloakClientId: "${APP_KEYCLOAK_CLIENT_ID:-tawjeeh-web}"
};
CONFIG
