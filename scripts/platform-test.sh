#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"

RUN_LOCAL_QA=true
START_STACK=false

usage() {
  cat <<'USAGE'
Usage: ./scripts/platform-test.sh [options]

Runs the complete Tawjeeh CRM quality suite and a cleanup-safe live end-to-end test.

Options:
  --live-only   Skip source validation, backend tests, and frontend tests.
  --start       Build and start the stack before live tests.
  -h, --help    Show this help.

The live suite creates isolated users and CRM records with a qa_* prefix. It
restores application settings and removes all generated users, records, media,
password requests, and advisor rows on exit, including after a failed test.
USAGE
}

while (($#)); do
  case "$1" in
    --live-only) RUN_LOCAL_QA=false ;;
    --start) START_STACK=true ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift
done

require_env_file
require_command curl
require_command jq
require_command base64
select_docker_command

BODY_FILE="$(mktemp)"
PNG_FILE="$(mktemp --suffix=.png)"
RUN_KEY="$(date +%s)_$RANDOM"
RUN_SLUG="${RUN_KEY//_/-}"
API_BASE="${PUBLIC_URL%/}/api/v1"
AUTH_BASE="${PUBLIC_URL%/}/auth"
PASS_COUNT=0
CURRENT_CHECK="initialization"
CLEANING_UP=false

KC_ADMIN_TOKEN=""
APP_ADMIN_TOKEN=""
MANAGER_TOKEN=""
AGENT1_TOKEN=""
AGENT2_TOKEN=""

BOOTSTRAP_ADMIN_ID=""
MANAGER_ID=""
AGENT1_ID=""
AGENT2_ID=""
AGENT1_ROW_ID=""
PASSWORD_REQUEST_ID=""
PRODUCT_ID=""
LANDING_ID=""
LANDING_COPY_ID=""
LEAD1_ID=""
LEAD2_ID=""
MEDIA_FILENAME=""
MEDIA_URL=""
ORIGINAL_SETTINGS=""
SETTINGS_CHANGED=false

BOOTSTRAP_ADMIN_USERNAME="qa_admin_${RUN_KEY}"
MANAGER_USERNAME="qa_manager_${RUN_KEY}"
AGENT1_USERNAME="qa_agent1_${RUN_KEY}"
AGENT2_USERNAME="qa_agent2_${RUN_KEY}"
BOOTSTRAP_ADMIN_PASSWORD="TawjeehQaAdmin1!${RUN_KEY}"
MANAGER_PASSWORD="TawjeehQaManager1!${RUN_KEY}"
AGENT1_PASSWORD="TawjeehQaAgent1!${RUN_KEY}"
AGENT1_NEW_PASSWORD="TawjeehQaAgent2!${RUN_KEY}"
AGENT2_PASSWORD="TawjeehQaSecond1!${RUN_KEY}"

HTTP_CODE=""
HTTP_BODY=""

section() {
  CURRENT_CHECK="$1"
  printf '\n==> %s\n' "$1"
}

pass() {
  PASS_COUNT=$((PASS_COUNT + 1))
  printf '  [PASS] %s\n' "$1"
}

fail() {
  printf '  [FAIL] %s\n' "$1" >&2
  if [[ -n "${2:-}" ]]; then
    printf '         %s\n' "$2" >&2
  fi
  return 1
}

http_call() {
  local method="$1"
  local url="$2"
  local token="${3:-}"
  local data="${4-__NO_BODY__}"
  local content_type="${5:-application/json}"
  local -a args=(
    --silent --show-error --max-time 45
    --output "$BODY_FILE" --write-out '%{http_code}'
    --request "$method"
    --header 'Accept: application/json'
  )
  [[ -n "$token" ]] && args+=(--header "Authorization: Bearer $token")
  if [[ "$data" != "__NO_BODY__" ]]; then
    args+=(--header "Content-Type: $content_type" --data "$data")
  fi
  HTTP_CODE="$(curl "${args[@]}" "$url")"
  HTTP_BODY="$(<"$BODY_FILE")"
}

api_call() {
  local method="$1"
  local path="$2"
  local token="${3:-}"
  local data="${4-__NO_BODY__}"
  http_call "$method" "$API_BASE$path" "$token" "$data"
}

expect_status() {
  local expected="$1"
  local label="$2"
  case ",$expected," in
    *",$HTTP_CODE,"*) pass "$label (HTTP $HTTP_CODE)" ;;
    *) fail "$label" "expected HTTP {${expected//,/ or }}, received $HTTP_CODE; body: ${HTTP_BODY:0:800}" ;;
  esac
}

assert_json() {
  local body="$1"
  local filter="$2"
  local label="$3"
  if jq -e "$filter" >/dev/null 2>&1 <<<"$body"; then
    pass "$label"
  else
    fail "$label" "jq assertion failed: $filter; body: ${body:0:800}"
  fi
}

get_token() {
  local realm="$1"
  local client="$2"
  local username="$3"
  local password="$4"
  local scope="${5:-}"
  local -a args=(
    --silent --show-error --max-time 30
    --output "$BODY_FILE" --write-out '%{http_code}'
    --request POST
    --header 'Content-Type: application/x-www-form-urlencoded'
    --data-urlencode "client_id=$client"
    --data-urlencode "username=$username"
    --data-urlencode "password=$password"
    --data-urlencode 'grant_type=password'
  )
  [[ -n "$scope" ]] && args+=(--data-urlencode "scope=$scope")
  local code
  code="$(curl "${args[@]}" "$AUTH_BASE/realms/$realm/protocol/openid-connect/token")"
  local body
  body="$(<"$BODY_FILE")"
  [[ "$code" == "200" ]] || fail "Authenticate $username" "HTTP $code: ${body:0:500}"
  jq -er '.access_token' <<<"$body"
}

kc_call() {
  local method="$1"
  local path="$2"
  local data="${3-__NO_BODY__}"
  http_call "$method" "$AUTH_BASE/admin/realms/$KEYCLOAK_REALM$path" "$KC_ADMIN_TOKEN" "$data"
}

kc_find_user_id() {
  local username="$1"
  kc_call GET "/users?username=$username&exact=true"
  [[ "$HTTP_CODE" == "200" ]] || fail "Resolve Keycloak user $username" "HTTP $HTTP_CODE"
  jq -er --arg username "$username" '.[] | select(.username == $username) | .id' <<<"$HTTP_BODY"
}

kc_set_password() {
  local user_id="$1"
  local password="$2"
  local temporary="${3:-false}"
  local payload
  payload="$(jq -nc --arg value "$password" --argjson temporary "$temporary" '{type:"password", value:$value, temporary:$temporary}')"
  kc_call PUT "/users/$user_id/reset-password" "$payload"
  [[ "$HTTP_CODE" == "204" ]] || fail "Set Keycloak test password" "HTTP $HTTP_CODE: ${HTTP_BODY:0:500}"
}

kc_create_bootstrap_admin() {
  local payload role mapping
  payload="$(jq -nc     --arg username "$BOOTSTRAP_ADMIN_USERNAME"     --arg email "$BOOTSTRAP_ADMIN_USERNAME@example.com"     '{username:$username,email:$email,firstName:"QA",lastName:"Administrator",enabled:true,emailVerified:true,requiredActions:[]}')"
  kc_call POST /users "$payload"
  expect_status 201 "Create isolated Keycloak test administrator"
  BOOTSTRAP_ADMIN_ID="$(kc_find_user_id "$BOOTSTRAP_ADMIN_USERNAME")"
  kc_call GET /roles/admin
  [[ "$HTTP_CODE" == "200" ]] || fail "Read Keycloak admin role" "HTTP $HTTP_CODE"
  role="$HTTP_BODY"
  mapping="$(jq -cn --argjson role "$role" '[$role]')"
  kc_call POST "/users/$BOOTSTRAP_ADMIN_ID/role-mappings/realm" "$mapping"
  [[ "$HTTP_CODE" == "204" ]] || fail "Assign test administrator role" "HTTP $HTTP_CODE"
  kc_set_password "$BOOTSTRAP_ADMIN_ID" "$BOOTSTRAP_ADMIN_PASSWORD" false
}

safe_api_delete() {
  local path="$1"
  [[ -n "$APP_ADMIN_TOKEN" ]] || return 0
  curl --silent --max-time 20 --output /dev/null     --request DELETE --header "Authorization: Bearer $APP_ADMIN_TOKEN"     "$API_BASE$path" || true
}

cleanup_internal_rows() {
  local usernames="$AGENT1_USERNAME,$AGENT2_USERNAME"
  local request_ids="$PASSWORD_REQUEST_ID"
  compose exec -T     -e "QA_AGENT_USERNAMES=$usernames"     -e "QA_PASSWORD_REQUEST_IDS=$request_ids"     backend python -c '
import os
from sqlalchemy import delete, select
from app.core.database import SessionLocal
from app.models import Agent, AssignmentState, PasswordResetRequest

usernames = {item for item in os.environ.get("QA_AGENT_USERNAMES", "").split(",") if item}
request_ids = {item for item in os.environ.get("QA_PASSWORD_REQUEST_IDS", "").split(",") if item}
with SessionLocal() as db:
    agents = list(db.execute(select(Agent).where(Agent.username.in_(usernames))).scalars()) if usernames else []
    agent_ids = {agent.id for agent in agents}
    state = db.get(AssignmentState, 1)
    if state and state.last_agent_id in agent_ids:
        state.last_agent_id = None
    if usernames:
        db.execute(delete(Agent).where(Agent.username.in_(usernames)))
    if request_ids:
        db.execute(delete(PasswordResetRequest).where(PasswordResetRequest.id.in_(request_ids)))
    db.commit()
' >/dev/null 2>&1 || true
}

cleanup() {
  local status=$?
  trap - ERR
  set +e
  CLEANING_UP=true
  printf '\n==> Cleanup\n'

  [[ -n "$LEAD1_ID" ]] && safe_api_delete "/leads/$LEAD1_ID"
  [[ -n "$LEAD2_ID" ]] && safe_api_delete "/leads/$LEAD2_ID"

  if [[ "$SETTINGS_CHANGED" == true && -n "$ORIGINAL_SETTINGS" && -n "$APP_ADMIN_TOKEN" ]]; then
    local restore_payload
    restore_payload="$(jq -c '{organization_name,default_language,currency_code,timezone,consent_text_en,consent_text_fr,scoring_config}' <<<"$ORIGINAL_SETTINGS" 2>/dev/null)"
    curl --silent --max-time 20 --output /dev/null       --request PATCH --header "Authorization: Bearer $APP_ADMIN_TOKEN"       --header 'Content-Type: application/json' --data "$restore_payload"       "$API_BASE/settings" || true
  fi

  [[ -n "$LANDING_COPY_ID" ]] && safe_api_delete "/landing-pages/$LANDING_COPY_ID"
  [[ -n "$LANDING_ID" ]] && safe_api_delete "/landing-pages/$LANDING_ID"
  [[ -n "$PRODUCT_ID" ]] && safe_api_delete "/products/$PRODUCT_ID"

  if [[ -n "$MEDIA_FILENAME" && "$MEDIA_FILENAME" =~ ^[a-f0-9]{32}\.(png|jpg|gif|webp)$ ]]; then
    compose exec -T backend rm -f -- "/data/uploads/$MEDIA_FILENAME" >/dev/null 2>&1 || true
  fi

  if [[ -n "$KC_ADMIN_TOKEN" ]]; then
    for user_id in "$AGENT1_ID" "$AGENT2_ID" "$MANAGER_ID"; do
      [[ -n "$user_id" ]] || continue
      curl --silent --max-time 20 --output /dev/null --request DELETE         --header "Authorization: Bearer $KC_ADMIN_TOKEN"         "$AUTH_BASE/admin/realms/$KEYCLOAK_REALM/users/$user_id" || true
    done
    if [[ -n "$APP_ADMIN_TOKEN" ]]; then
      curl --silent --max-time 20 --output /dev/null --request POST         --header "Authorization: Bearer $APP_ADMIN_TOKEN"         "$API_BASE/agents/sync" || true
    fi
    cleanup_internal_rows
    if [[ -n "$BOOTSTRAP_ADMIN_ID" ]]; then
      curl --silent --max-time 20 --output /dev/null --request DELETE         --header "Authorization: Bearer $KC_ADMIN_TOKEN"         "$AUTH_BASE/admin/realms/$KEYCLOAK_REALM/users/$BOOTSTRAP_ADMIN_ID" || true
    fi
  fi

  rm -f -- "$BODY_FILE" "$PNG_FILE"
  if ((status == 0)); then
    printf '  [PASS] Test artifacts removed\n'
    printf '\nPlatform suite passed with %d verified assertions.\n' "$PASS_COUNT"
  else
    printf '  [INFO] Cleanup completed after failure in: %s\n' "$CURRENT_CHECK" >&2
  fi
  exit "$status"
}

on_error() {
  local status=$?
  local line="$1"
  [[ "$CLEANING_UP" == true ]] && return "$status"
  printf '\nPlatform suite failed in "%s" at line %s (exit %s).\n' "$CURRENT_CHECK" "$line" "$status" >&2
  return "$status"
}

trap 'on_error $LINENO' ERR
trap cleanup EXIT

if [[ "$RUN_LOCAL_QA" == true ]]; then
  section "Source validation"
  "$ROOT_DIR/scripts/validate-source.sh"
  pass "Source integrity, syntax, environment references, and secret scan"

  section "Backend and frontend automated QA"
  "$ROOT_DIR/scripts/test.sh"
  pass "Backend tests, coverage, Ruff, frontend tests, ESLint, and production build"
fi

if [[ "$START_STACK" == true ]]; then
  section "Build and start application stack"
  compose up -d --build
  pass "Application stack started"
fi

section "Service health, frontend, and security headers"
HEADERS="$(curl --fail --silent --show-error --head --max-time 20 "${PUBLIC_URL%/}/healthz")"
grep -qi '^X-Content-Type-Options: nosniff' <<<"$HEADERS"
grep -qi '^Content-Security-Policy:' <<<"$HEADERS"
pass "Frontend responds with security headers"
api_call GET /health/live
expect_status 200 "Backend liveness"
assert_json "$HTTP_BODY" '.status == "ok"' "Backend reports live"
api_call GET /health/ready
expect_status 200 "Backend readiness"
assert_json "$HTTP_BODY" '.status == "ok" and .checks.database == "ok" and .checks.redis == "ok"' "Database and Redis are ready"
http_call GET "$AUTH_BASE/realms/$KEYCLOAK_REALM/.well-known/openid-configuration"
expect_status 200 "Keycloak discovery"
assert_json "$HTTP_BODY" '.issuer and .token_endpoint and .authorization_endpoint' "OIDC discovery contract"
for route in / /login /account /users /products /campaigns; do
  http_call GET "${PUBLIC_URL%/}$route"
  expect_status 200 "Frontend route $route"
  grep -q '<title>Tawjeeh CRM</title>' <<<"$HTTP_BODY"
done
pass "SPA routes return the Tawjeeh application shell"
api_call GET /leads
expect_status "401,403" "Private API rejects anonymous access"

section "Isolated identity bootstrap"
KC_ADMIN_TOKEN="$(get_token master admin-cli "$KEYCLOAK_ADMIN" "$KEYCLOAK_ADMIN_PASSWORD")"
[[ -n "$KC_ADMIN_TOKEN" ]]
pass "Keycloak administrator authentication"
kc_create_bootstrap_admin
APP_ADMIN_TOKEN="$(get_token "$KEYCLOAK_REALM" "$KEYCLOAK_CLIENT_ID" "$BOOTSTRAP_ADMIN_USERNAME" "$BOOTSTRAP_ADMIN_PASSWORD" openid)"
[[ -n "$APP_ADMIN_TOKEN" ]]
pass "Isolated CRM administrator authentication"
api_call GET /users/me "$APP_ADMIN_TOKEN"
expect_status 200 "Administrator self profile"
assert_json "$HTTP_BODY" '.roles | index("admin")' "Administrator role claim"

section "CRM user lifecycle and role policies"
api_call GET /users/roles "$APP_ADMIN_TOKEN"
expect_status 200 "List application roles"
assert_json "$HTTP_BODY" 'map(.name) | sort == ["admin","manager","sales_agent"]' "All application roles are available"

# Create users explicitly so their IDs remain available to the cleanup trap.
payload="$(jq -nc --arg username "$MANAGER_USERNAME" --arg email "$MANAGER_USERNAME@example.com"   --arg password "$MANAGER_PASSWORD"   '{username:$username,email:$email,first_name:"QA",last_name:"Manager",role:"manager",initial_password:$password}')"
api_call POST /users "$APP_ADMIN_TOKEN" "$payload"
expect_status 201 "Create manager through CRM user management"
MANAGER_ID="$(jq -er '.id' <<<"$HTTP_BODY")"
assert_json "$HTTP_BODY" '.roles == ["manager"] and (.required_actions | index("UPDATE_PASSWORD"))' "Manager role and first-login action"

payload="$(jq -nc --arg username "$AGENT1_USERNAME" --arg email "$AGENT1_USERNAME@example.com"   --arg password "$AGENT1_PASSWORD"   '{username:$username,email:$email,first_name:"QA",last_name:"Advisor One",role:"sales_agent",initial_password:$password}')"
api_call POST /users "$APP_ADMIN_TOKEN" "$payload"
expect_status 201 "Create first sales advisor through CRM user management"
AGENT1_ID="$(jq -er '.id' <<<"$HTTP_BODY")"
assert_json "$HTTP_BODY" '.roles == ["sales_agent"]' "First advisor role assignment"

payload="$(jq -nc --arg username "$AGENT2_USERNAME" --arg email "$AGENT2_USERNAME@example.com"   --arg password "$AGENT2_PASSWORD"   '{username:$username,email:$email,first_name:"QA",last_name:"Advisor Two",role:"sales_agent",initial_password:$password}')"
api_call POST /users "$APP_ADMIN_TOKEN" "$payload"
expect_status 201 "Create second sales advisor through CRM user management"
AGENT2_ID="$(jq -er '.id' <<<"$HTTP_BODY")"

api_call GET /users "$APP_ADMIN_TOKEN"
expect_status 200 "List managed users"
jq -e --arg m "$MANAGER_ID" --arg a1 "$AGENT1_ID" --arg a2 "$AGENT2_ID"   'map(.id) | index($m) and index($a1) and index($a2)' >/dev/null <<<"$HTTP_BODY"
pass "Created users appear in the directory"

payload="$(jq -nc '{first_name:"QA Updated",role:"manager",enabled:true}')"
api_call PATCH "/users/$MANAGER_ID" "$APP_ADMIN_TOKEN" "$payload"
expect_status 200 "Update manager account"
assert_json "$HTTP_BODY" '.first_name == "QA Updated" and .enabled == true' "Manager update persisted"

payload="$(jq -nc '{enabled:false}')"
api_call PATCH "/users/$AGENT2_ID" "$APP_ADMIN_TOKEN" "$payload"
expect_status 200 "Disable sales advisor"
assert_json "$HTTP_BODY" '.enabled == false' "Advisor disabled"
payload="$(jq -nc '{enabled:true}')"
api_call PATCH "/users/$AGENT2_ID" "$APP_ADMIN_TOKEN" "$payload"
expect_status 200 "Re-enable sales advisor"

payload="$(jq -nc --arg password "$AGENT2_PASSWORD" '{temporary_password:$password}')"
api_call POST "/users/$AGENT2_ID/reset-password" "$APP_ADMIN_TOKEN" "$payload"
expect_status 200 "Administrator resets a user password"
assert_json "$HTTP_BODY" '.required_actions | index("UPDATE_PASSWORD")' "Password reset requires first-login change"

kc_set_password "$MANAGER_ID" "$MANAGER_PASSWORD" false
kc_set_password "$AGENT1_ID" "$AGENT1_PASSWORD" false
kc_set_password "$AGENT2_ID" "$AGENT2_PASSWORD" false
MANAGER_TOKEN="$(get_token "$KEYCLOAK_REALM" "$KEYCLOAK_CLIENT_ID" "$MANAGER_USERNAME" "$MANAGER_PASSWORD" openid)"
AGENT1_TOKEN="$(get_token "$KEYCLOAK_REALM" "$KEYCLOAK_CLIENT_ID" "$AGENT1_USERNAME" "$AGENT1_PASSWORD" openid)"
AGENT2_TOKEN="$(get_token "$KEYCLOAK_REALM" "$KEYCLOAK_CLIENT_ID" "$AGENT2_USERNAME" "$AGENT2_PASSWORD" openid)"
pass "Manager and sales advisor authentication"

api_call GET /users "$MANAGER_TOKEN"
expect_status 403 "Manager cannot administer users"
api_call GET /users "$AGENT1_TOKEN"
expect_status 403 "Sales advisor cannot administer users"

section "Self-service profile and password"
api_call GET /users/me "$AGENT1_TOKEN"
expect_status 200 "Sales advisor reads own profile"
jq -e --arg id "$AGENT1_ID" '.id == $id and (.roles | index("sales_agent"))' >/dev/null <<<"$HTTP_BODY"
pass "Sales advisor profile matches authenticated identity"
payload="$(jq -nc --arg email "$AGENT1_USERNAME.updated@example.org"   '{email:$email,first_name:"QA",last_name:"Advisor Updated"}')"
api_call PATCH /users/me "$AGENT1_TOKEN" "$payload"
expect_status 200 "Sales advisor updates own profile"
assert_json "$HTTP_BODY" '.last_name == "Advisor Updated" and (.roles | index("sales_agent"))' "Profile change preserves role"
payload="$(jq -nc --arg current "IncorrectCurrent9" --arg new "$AGENT1_NEW_PASSWORD"   '{current_password:$current,new_password:$new}')"
api_call POST /users/me/password "$AGENT1_TOKEN" "$payload"
expect_status 400 "Wrong current password is rejected"
payload="$(jq -nc --arg current "$AGENT1_PASSWORD" --arg new "$AGENT1_NEW_PASSWORD"   '{current_password:$current,new_password:$new}')"
api_call POST /users/me/password "$AGENT1_TOKEN" "$payload"
expect_status 200 "Sales advisor changes own password"
AGENT1_TOKEN="$(get_token "$KEYCLOAK_REALM" "$KEYCLOAK_CLIENT_ID" "$AGENT1_USERNAME" "$AGENT1_NEW_PASSWORD" openid)"
pass "Sales advisor signs in with changed password"

section "Password assistance workflow"
payload="$(jq -nc --arg username "$AGENT2_USERNAME" '{username:$username}')"
api_call POST /public/password-help "" "$payload"
expect_status 202 "Known user requests password assistance"
assert_json "$HTTP_BODY" '.message | contains("administrator")' "Password help response is non-sensitive"
payload="$(jq -nc --arg username "unknown_$RUN_KEY" '{username:$username}')"
api_call POST /public/password-help "" "$payload"
expect_status 202 "Unknown user receives the same password-help response"
api_call GET '/password-reset-requests?status=pending' "$APP_ADMIN_TOKEN"
expect_status 200 "Administrator lists password requests"
PASSWORD_REQUEST_ID="$(jq -er --arg username "$AGENT2_USERNAME" '.[] | select(.username == $username) | .id' <<<"$HTTP_BODY")"
api_call GET '/password-reset-requests?status=pending' "$MANAGER_TOKEN"
expect_status 403 "Manager cannot view password requests"
api_call PATCH "/password-reset-requests/$PASSWORD_REQUEST_ID" "$APP_ADMIN_TOKEN" '{"status":"dismissed"}'
expect_status 200 "Administrator resolves password request"
assert_json "$HTTP_BODY" '.status == "dismissed"' "Password request resolution persisted"

section "Advisor synchronization and administration"
api_call POST /agents/sync "$APP_ADMIN_TOKEN"
expect_status 200 "Administrator synchronizes advisors"
jq -e --arg a1 "$AGENT1_USERNAME" --arg a2 "$AGENT2_USERNAME"   'map(.username) | index($a1) and index($a2)' >/dev/null <<<"$HTTP_BODY"
pass "Keycloak sales roles synchronize into CRM advisors"
AGENT1_ROW_ID="$(jq -er --arg username "$AGENT1_USERNAME" '.[] | select(.username == $username) | .id' <<<"$HTTP_BODY")"
api_call GET /agents "$MANAGER_TOKEN"
expect_status 200 "Manager lists advisors"
api_call GET /agents "$AGENT1_TOKEN"
expect_status 403 "Sales advisor cannot list the team"
payload='{"display_name":"QA Advisor One","active":false}'
api_call PATCH "/agents/$AGENT1_ROW_ID" "$APP_ADMIN_TOKEN" "$payload"
expect_status 200 "Administrator deactivates advisor"
assert_json "$HTTP_BODY" '.active == false' "Advisor deactivation persisted"
api_call PATCH "/agents/$AGENT1_ROW_ID" "$MANAGER_TOKEN" '{"active":true}'
expect_status 403 "Manager cannot change advisor activation"
api_call PATCH "/agents/$AGENT1_ROW_ID" "$APP_ADMIN_TOKEN" '{"active":true}'
expect_status 200 "Administrator reactivates advisor"

section "Application settings and public metadata"
api_call GET /settings "$APP_ADMIN_TOKEN"
expect_status 200 "Administrator reads application settings"
ORIGINAL_SETTINGS="$HTTP_BODY"
payload="$(jq -nc --arg name "Tawjeeh QA $RUN_KEY" '{organization_name:$name,currency_code:"MAD"}')"
api_call PATCH /settings "$APP_ADMIN_TOKEN" "$payload"
expect_status 200 "Administrator updates application settings"
SETTINGS_CHANGED=true
jq -e --arg name "Tawjeeh QA $RUN_KEY" '.organization_name == $name and .currency_code == "MAD"' >/dev/null <<<"$HTTP_BODY"
pass "Settings update persisted"
api_call GET /metadata
expect_status 200 "Public metadata is available"
jq -e --arg name "Tawjeeh QA $RUN_KEY" '.organization_name == $name and (.lead_statuses | length > 0)' >/dev/null <<<"$HTTP_BODY"
pass "Public metadata reflects settings"
api_call GET /settings "$MANAGER_TOKEN"
expect_status 403 "Manager cannot read administrator settings"
restore_payload="$(jq -c '{organization_name,default_language,currency_code,timezone,consent_text_en,consent_text_fr,scoring_config}' <<<"$ORIGINAL_SETTINGS")"
api_call PATCH /settings "$APP_ADMIN_TOKEN" "$restore_payload"
expect_status 200 "Original settings restored"
SETTINGS_CHANGED=false

section "Media validation and managed upload"
printf '%s' 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=' | base64 --decode >"$PNG_FILE"
HTTP_CODE="$(curl --silent --show-error --max-time 30 --output "$BODY_FILE" --write-out '%{http_code}'   --request POST --header "Authorization: Bearer $MANAGER_TOKEN"   --form "file=@$PNG_FILE;type=image/png" "$API_BASE/media/upload")"
HTTP_BODY="$(<"$BODY_FILE")"
expect_status 201 "Manager uploads a valid image"
MEDIA_FILENAME="$(jq -er '.filename' <<<"$HTTP_BODY")"
MEDIA_URL="$(jq -er '.url' <<<"$HTTP_BODY")"
[[ "$MEDIA_FILENAME" =~ ^[a-f0-9]{32}\.png$ ]]
pass "Uploaded media receives a managed filename"
curl --fail --silent --show-error --max-time 20 --output /dev/null "${PUBLIC_URL%/}$MEDIA_URL"
pass "Uploaded media is publicly retrievable"
HTTP_CODE="$(curl --silent --show-error --max-time 30 --output "$BODY_FILE" --write-out '%{http_code}'   --request POST --header "Authorization: Bearer $AGENT1_TOKEN"   --form "file=@$PNG_FILE;type=image/png" "$API_BASE/media/upload")"
HTTP_BODY="$(<"$BODY_FILE")"
expect_status 403 "Sales advisor cannot upload media"
printf 'not-a-png' >"$PNG_FILE"
HTTP_CODE="$(curl --silent --show-error --max-time 30 --output "$BODY_FILE" --write-out '%{http_code}'   --request POST --header "Authorization: Bearer $MANAGER_TOKEN"   --form "file=@$PNG_FILE;type=image/png" "$API_BASE/media/upload")"
HTTP_BODY="$(<"$BODY_FILE")"
expect_status 415 "MIME-signature mismatch is rejected"

section "Product catalog CRUD and permissions"
payload="$(jq -nc --arg name "QA Service $RUN_KEY" --arg image "$MEDIA_URL"   '{name:$name,category:"Quality assurance",description:"Temporary comprehensive test service",price:150,active:true,image_url:$image}')"
api_call POST /products "$MANAGER_TOKEN" "$payload"
expect_status 201 "Manager creates product"
PRODUCT_ID="$(jq -er '.id' <<<"$HTTP_BODY")"
api_call GET '/products?active=true' "$AGENT1_TOKEN"
expect_status 200 "Sales advisor lists active products"
jq -e --arg id "$PRODUCT_ID" 'map(.id) | index($id)' >/dev/null <<<"$HTTP_BODY"
pass "Created product appears in active catalog"
api_call PUT "/products/$PRODUCT_ID" "$MANAGER_TOKEN" '{"price":175,"active":false}'
expect_status 200 "Manager updates product"
assert_json "$HTTP_BODY" '.price == "175.00" and .active == false' "Product update persisted"
api_call POST /products "$AGENT1_TOKEN" "$payload"
expect_status 403 "Sales advisor cannot create products"
api_call DELETE "/products/$PRODUCT_ID" "$MANAGER_TOKEN"
expect_status 403 "Manager cannot delete products"
api_call PUT "/products/$PRODUCT_ID" "$MANAGER_TOKEN" '{"active":true}'
expect_status 200 "Manager reactivates product"

section "Campaign and public landing-page lifecycle"
payload="$(jq -nc --arg name "QA Campaign $RUN_KEY" --arg slug "qa-$RUN_SLUG" --arg image "$MEDIA_URL"   '{name:$name,slug:$slug,title:"QA guidance assessment",subtitle:"Temporary platform validation",active:true,published:true,form_config:{version:1,steps:["profile","goals"]},sections:[{image_url:$image,alt_text:"QA image",position:0}]}')"
api_call POST /landing-pages "$MANAGER_TOKEN" "$payload"
expect_status 201 "Manager creates published campaign"
LANDING_ID="$(jq -er '.id' <<<"$HTTP_BODY")"
CAMPAIGN_SLUG="$(jq -er '.slug' <<<"$HTTP_BODY")"
assert_json "$HTTP_BODY" '.sections | length == 1' "Campaign image section persisted"
api_call GET /landing-pages "$AGENT1_TOKEN"
expect_status 200 "Sales advisor lists campaigns"
api_call GET "/landing-pages/$LANDING_ID" "$MANAGER_TOKEN"
expect_status 200 "Manager reads campaign"
payload="$(jq -nc '{subtitle:"Updated QA campaign",form_config:{version:2,steps:["profile","language","goals"]}}')"
api_call PUT "/landing-pages/$LANDING_ID" "$MANAGER_TOKEN" "$payload"
expect_status 200 "Manager updates campaign"
assert_json "$HTTP_BODY" '.subtitle == "Updated QA campaign" and .form_config.version == 2' "Campaign update persisted"
api_call POST "/landing-pages/$LANDING_ID/duplicate" "$MANAGER_TOKEN"
expect_status 201 "Manager duplicates campaign"
LANDING_COPY_ID="$(jq -er '.id' <<<"$HTTP_BODY")"
assert_json "$HTTP_BODY" '.published == false and .active == false' "Campaign copy starts as draft"
api_call GET "/public/landing-pages/$CAMPAIGN_SLUG"
expect_status 200 "Published campaign is publicly available"
api_call POST /landing-pages "$AGENT1_TOKEN" "$payload"
expect_status 403 "Sales advisor cannot create campaigns"
api_call DELETE "/landing-pages/$LANDING_ID" "$MANAGER_TOKEN"
expect_status 403 "Manager cannot delete campaigns"

section "Public application validation and lead acquisition"
invalid_payload="$(jq -nc '{first_name:"QA",last_name:"Invalid",phone:"+212600000001",email:"invalid@example.com",consent_given:false}')"
api_call POST "/public/landing-pages/$CAMPAIGN_SLUG/submit" "" "$invalid_payload"
expect_status 422 "Application without consent is rejected"

lead_payload() {
  local sequence="$1"
  jq -nc     --arg email "qa.lead.$sequence.$RUN_KEY@example.com"     --arg phone "+21260000$sequence"     '{first_name:"QA",last_name:"Lead",phone:$phone,email:$email,city:"Casablanca",program:"Master Cybersecurity",academic_score:16,budget:12000,financing_capacity:"Good",financing_source:"Family",french_level:"B2",english_level:"B1",certificates:["TCF"],languages:["Arabic","French"],motivation:"I am ready to begin applications during this admission cycle.",study_objectives:"Complete an international masters degree.",open_answers:{intent:"Contact me soon"},consent_given:true}'
}

api_call POST "/public/landing-pages/$CAMPAIGN_SLUG/submit" "" "$(lead_payload 001)"
expect_status 201 "First public application creates a lead"
LEAD1_ID="$(jq -er '.id' <<<"$HTTP_BODY")"
assert_json "$HTTP_BODY" '.score >= 0 and .score <= 100 and .status == "Nouveau"' "First lead scoring contract"
api_call POST "/public/landing-pages/$CAMPAIGN_SLUG/submit" "" "$(lead_payload 002)"
expect_status 201 "Second public application creates a lead"
LEAD2_ID="$(jq -er '.id' <<<"$HTTP_BODY")"

section "Lead search, assignment, isolation, history, and notes"
payload="$(jq -nc --arg username "$AGENT1_USERNAME" '{assigned_agent_username:$username,status:"À contacter"}')"
api_call PATCH "/leads/$LEAD1_ID" "$MANAGER_TOKEN" "$payload"
expect_status 200 "Manager assigns first lead"
jq -e --arg username "$AGENT1_USERNAME" '.assigned_agent_username == $username and .status == "À contacter"' >/dev/null <<<"$HTTP_BODY"
pass "Manager assignment persisted"
payload="$(jq -nc --arg username "$AGENT2_USERNAME" '{assigned_agent_username:$username}')"
api_call PATCH "/leads/$LEAD2_ID" "$APP_ADMIN_TOKEN" "$payload"
expect_status 200 "Administrator assigns second lead"
api_call GET "/leads?search=qa.lead.001.$RUN_KEY&sort_by=score&sort_order=desc" "$MANAGER_TOKEN"
expect_status 200 "Manager searches and sorts leads"
jq -e --arg id "$LEAD1_ID" '.items | map(.id) | index($id)' >/dev/null <<<"$HTTP_BODY"
pass "Lead search returns the expected record"
api_call GET /leads "$AGENT1_TOKEN"
expect_status 200 "Sales advisor lists assigned leads"
jq -e --arg own "$LEAD1_ID" --arg other "$LEAD2_ID"   '(.items | map(.id) | index($own)) and ((.items | map(.id) | index($other)) == null)' >/dev/null <<<"$HTTP_BODY"
pass "Sales advisor sees only assigned leads"
api_call GET "/leads/$LEAD2_ID" "$AGENT1_TOKEN"
expect_status 403 "Sales advisor cannot open another advisor's lead"
payload="$(jq -nc --arg username "$AGENT2_USERNAME" '{assigned_agent_username:$username}')"
api_call PATCH "/leads/$LEAD1_ID" "$AGENT1_TOKEN" "$payload"
expect_status 403 "Sales advisor cannot reassign a lead"
api_call PATCH "/leads/$LEAD1_ID" "$AGENT1_TOKEN" '{"status":"Contacté","academic_score":17}'
expect_status 200 "Sales advisor updates assigned lead"
assert_json "$HTTP_BODY" '.status == "Contacté" and (.history | length > 0)' "Lead history records changes"
api_call POST "/leads/$LEAD1_ID/notes" "$AGENT1_TOKEN" '{"content":"Comprehensive platform-test follow-up note"}'
expect_status 201 "Sales advisor adds lead note"
assert_json "$HTTP_BODY" '.author_username | startswith("qa_agent1_")' "Lead note records its author"
api_call POST "/leads/$LEAD1_ID/recalculate" "$AGENT1_TOKEN"
expect_status 200 "Sales advisor recalculates lead score"
assert_json "$HTTP_BODY" '.score >= 0 and .score <= 100' "Recalculated score is valid"
api_call POST "/leads/$LEAD1_ID/recommend" "$AGENT1_TOKEN"
expect_status 202 "Sales advisor queues recommendations"
assert_json "$HTTP_BODY" '.job_id and .message == "Recommendation queued"' "Recommendation job contract"

section "Sales lifecycle and purchase status"
payload="$(jq -nc --arg product "$PRODUCT_ID" '{product_id:$product,amount:175,status:"pending"}')"
api_call POST "/leads/$LEAD1_ID/purchases" "$AGENT1_TOKEN" "$payload"
expect_status 201 "Sales advisor registers pending purchase"
PURCHASE_ID="$(jq -er '.id' <<<"$HTTP_BODY")"
api_call PATCH "/leads/$LEAD1_ID/purchases/$PURCHASE_ID" "$AGENT1_TOKEN" '{"amount":180,"status":"paid"}'
expect_status 200 "Sales advisor marks purchase paid"
assert_json "$HTTP_BODY" '.status == "paid" and .amount == "180.00"' "Purchase update persisted"
api_call GET "/leads/$LEAD1_ID" "$AGENT1_TOKEN"
expect_status 200 "Sales advisor reads converted lead"
assert_json "$HTTP_BODY" '.status == "Client" and (.purchases | length == 1)' "Paid purchase converts lead to client"

section "Dashboard, system information, and role boundaries"
api_call GET /dashboard/summary "$MANAGER_TOKEN"
expect_status 200 "Manager reads dashboard"
assert_json "$HTTP_BODY" 'has("total_leads") and has("conversion_rate") and (.total_leads >= 2)' "Dashboard aggregation contract"
api_call GET /dashboard/summary "$AGENT1_TOKEN"
expect_status 403 "Sales advisor cannot read management dashboard"
api_call GET /system/info "$APP_ADMIN_TOKEN"
expect_status 200 "Administrator reads system information"
assert_json "$HTTP_BODY" '.application and .ai.model and .authentication.realm' "System information contract"
api_call GET /system/info "$MANAGER_TOKEN"
expect_status 403 "Manager cannot read administrator system information"

section "Deletion policies and explicit CRUD cleanup"
api_call DELETE "/leads/$LEAD2_ID" "$MANAGER_TOKEN"
expect_status 204 "Manager deletes a lead"
api_call GET "/leads/$LEAD2_ID" "$MANAGER_TOKEN"
expect_status 404 "Deleted lead is absent"
api_call DELETE "/leads/$LEAD1_ID" "$APP_ADMIN_TOKEN"
expect_status 204 "Administrator deletes converted lead"
api_call DELETE "/landing-pages/$LANDING_COPY_ID" "$APP_ADMIN_TOKEN"
expect_status 204 "Administrator deletes campaign copy"
api_call DELETE "/landing-pages/$LANDING_ID" "$APP_ADMIN_TOKEN"
expect_status 204 "Administrator deletes campaign"
api_call DELETE "/products/$PRODUCT_ID" "$APP_ADMIN_TOKEN"
expect_status 204 "Administrator deletes unreferenced product after lead cleanup"

section "Final readiness"
api_call GET /health/ready
expect_status 200 "Platform remains ready after complete workflow"
assert_json "$HTTP_BODY" '.status == "ok"' "Final readiness status"
