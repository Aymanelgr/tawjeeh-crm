#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"
require_env_file
require_command curl
require_command jq

assert_json() {
  jq -e "$2" >/dev/null <<<"$1" || {
    echo "Assertion failed: $2" >&2
    echo "$1" >&2
    exit 1
  }
}

request() {
  curl --fail --silent --show-error --max-time 30 "$@"
}

RUN_ID="$(date +%s)-$RANDOM"
PRODUCT_ID=""
CAMPAIGN_ID=""
LEAD_ID=""

cleanup() {
  [[ -n "$LEAD_ID" ]] && request -X DELETE "${PUBLIC_URL}/api/v1/leads/${LEAD_ID}" "${AUTH[@]}" >/dev/null 2>&1 || true
  [[ -n "$CAMPAIGN_ID" ]] && request -X DELETE "${PUBLIC_URL}/api/v1/landing-pages/${CAMPAIGN_ID}" "${AUTH[@]}" >/dev/null 2>&1 || true
  [[ -n "$PRODUCT_ID" ]] && request -X DELETE "${PUBLIC_URL}/api/v1/products/${PRODUCT_ID}" "${AUTH[@]}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "[1/12] Frontend health and security headers"
HEADERS="$(curl -fsSI --max-time 15 "${PUBLIC_URL}/healthz")"
grep -qi '^X-Content-Type-Options: nosniff' <<<"$HEADERS"
grep -qi '^Content-Security-Policy:' <<<"$HEADERS"

echo "[2/12] Backend liveness and readiness"
assert_json "$(request "${PUBLIC_URL}/api/v1/health/live")" '.status == "ok"'
assert_json "$(request "${PUBLIC_URL}/api/v1/health/ready")" '.status == "ok" and .checks.database == "ok" and .checks.redis == "ok"'

echo "[3/12] Keycloak discovery"
DISCOVERY="$(request "${PUBLIC_URL}/auth/realms/${KEYCLOAK_REALM}/.well-known/openid-configuration")"
assert_json "$DISCOVERY" '.issuer | contains("/auth/realms/")'

echo "[4/12] Initial administrator authentication"
TOKEN_RESPONSE="$(request -X POST "${PUBLIC_URL}/auth/realms/${KEYCLOAK_REALM}/protocol/openid-connect/token" \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode "client_id=${KEYCLOAK_CLIENT_ID}" \
  --data-urlencode "username=${INITIAL_ADMIN_USERNAME}" \
  --data-urlencode "password=${INITIAL_ADMIN_PASSWORD}" \
  --data-urlencode 'grant_type=password')"
TOKEN="$(jq -r '.access_token // empty' <<<"$TOKEN_RESPONSE")"
[[ -n "$TOKEN" ]] || { echo "$TOKEN_RESPONSE" >&2; exit 1; }
AUTH=(-H "Authorization: Bearer ${TOKEN}")

echo "[5/12] Temporary product creation"
PRODUCT="$(request -X POST "${PUBLIC_URL}/api/v1/products" "${AUTH[@]}" -H 'Content-Type: application/json' \
  -d "{\"name\":\"QA Service ${RUN_ID}\",\"category\":\"Quality assurance\",\"description\":\"Temporary smoke-test service\",\"price\":100,\"active\":true}")"
PRODUCT_ID="$(jq -r '.id // empty' <<<"$PRODUCT")"
[[ -n "$PRODUCT_ID" ]]

echo "[6/12] Dashboard and metadata contracts"
assert_json "$(request "${PUBLIC_URL}/api/v1/dashboard/summary" "${AUTH[@]}")" 'has("total_leads") and has("conversion_rate")'
assert_json "$(request "${PUBLIC_URL}/api/v1/metadata")" '.organization_name and (.lead_statuses | length > 0) and .currency_code'

echo "[7/12] Temporary campaign creation and publication"
CAMPAIGN="$(request -X POST "${PUBLIC_URL}/api/v1/landing-pages" "${AUTH[@]}" -H 'Content-Type: application/json' \
  -d "{\"name\":\"QA Campaign ${RUN_ID}\",\"slug\":\"qa-${RUN_ID}\",\"title\":\"QA guidance assessment\",\"subtitle\":\"Temporary end-to-end validation\",\"active\":true,\"published\":true,\"form_config\":{\"version\":1},\"sections\":[]}")"
CAMPAIGN_ID="$(jq -r '.id // empty' <<<"$CAMPAIGN")"
CAMPAIGN_SLUG="$(jq -r '.slug // empty' <<<"$CAMPAIGN")"
[[ -n "$CAMPAIGN_ID" && -n "$CAMPAIGN_SLUG" ]]
assert_json "$(request "${PUBLIC_URL}/api/v1/public/landing-pages/${CAMPAIGN_SLUG}")" ".slug == \"${CAMPAIGN_SLUG}\""

echo "[8/12] Public lead submission"
EMAIL="qa.lead.${RUN_ID}@example.com"
LEAD="$(request -X POST "${PUBLIC_URL}/api/v1/public/landing-pages/${CAMPAIGN_SLUG}/submit" -H 'Content-Type: application/json' \
  -d "{\"first_name\":\"QA\",\"last_name\":\"Lead\",\"phone\":\"+212600000000\",\"email\":\"${EMAIL}\",\"city\":\"Casablanca\",\"program\":\"Master Cybersecurity\",\"academic_score\":16,\"budget\":12000,\"financing_capacity\":\"Good\",\"financing_source\":\"Family\",\"french_level\":\"B2\",\"english_level\":\"B1\",\"certificates\":[],\"languages\":[\"Arabic\",\"French\"],\"motivation\":\"I want to start my applications this year.\",\"study_objectives\":\"Study abroad\",\"open_answers\":{\"intent\":\"Contact me soon\"},\"consent_given\":true}")"
LEAD_ID="$(jq -r '.id // empty' <<<"$LEAD")"
[[ -n "$LEAD_ID" ]]
assert_json "$LEAD" '.score >= 0 and .score <= 100'

echo "[9/12] Lead visibility, note, and status update"
DETAIL="$(request "${PUBLIC_URL}/api/v1/leads/${LEAD_ID}" "${AUTH[@]}")"
assert_json "$DETAIL" ".email == \"${EMAIL}\""
assert_json "$(request -X POST "${PUBLIC_URL}/api/v1/leads/${LEAD_ID}/notes" "${AUTH[@]}" -H 'Content-Type: application/json' -d '{"content":"Smoke-test note"}')" '.content == "Smoke-test note"'
assert_json "$(request -X PATCH "${PUBLIC_URL}/api/v1/leads/${LEAD_ID}" "${AUTH[@]}" -H 'Content-Type: application/json' -d '{"status":"Qualifié"}')" '.status == "Qualifié"'

echo "[10/12] Purchase and automatic client conversion"
assert_json "$(request -X POST "${PUBLIC_URL}/api/v1/leads/${LEAD_ID}/purchases" "${AUTH[@]}" -H 'Content-Type: application/json' \
  -d "{\"product_id\":\"${PRODUCT_ID}\",\"amount\":100,\"status\":\"paid\"}")" '.status == "paid"'
assert_json "$(request "${PUBLIC_URL}/api/v1/leads/${LEAD_ID}" "${AUTH[@]}")" '.status == "Client"'

echo "[11/12] Authentication enforcement"
UNAUTH_CODE="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 15 "${PUBLIC_URL}/api/v1/leads")"
[[ "$UNAUTH_CODE" == "401" || "$UNAUTH_CODE" == "403" ]]

echo "[12/12] System contract"
assert_json "$(request "${PUBLIC_URL}/api/v1/system/info" "${AUTH[@]}")" '.ai.model and (.ai.status | length > 0)'

echo "Smoke tests passed; temporary CRM records will be removed."
