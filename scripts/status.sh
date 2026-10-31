#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"
require_env_file

echo "== Containers =="
compose ps

echo
echo "== Application endpoints =="
for item in \
  "frontend|${PUBLIC_URL}/healthz" \
  "backend|${PUBLIC_URL}/api/v1/health/ready" \
  "keycloak|${PUBLIC_URL}/auth/realms/${KEYCLOAK_REALM}/.well-known/openid-configuration"; do
  name="${item%%|*}"; url="${item#*|}"
  code="$(curl -sS -o /tmp/tawjeeh-status-body -w '%{http_code}' --max-time 10 "$url" || true)"
  printf '%-12s HTTP %s  %s\n' "$name" "${code:-000}" "$url"
done
rm -f /tmp/tawjeeh-status-body

echo
echo "== Local AI =="
if curl -fsS --max-time 5 http://127.0.0.1:1234/v1/models >/tmp/tawjeeh-models.json 2>/dev/null; then
  if command -v jq >/dev/null; then jq -r '.data[]?.id // empty' /tmp/tawjeeh-models.json; else cat /tmp/tawjeeh-models.json; fi
else
  echo "LM Studio is unavailable; deterministic fallback remains active."
fi
rm -f /tmp/tawjeeh-models.json
