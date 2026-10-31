#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"

ASSUME_YES=false

usage() {
  cat <<'USAGE'
Usage: ./scripts/demo-data.sh [--yes]

Creates a persistent, realistic Tawjeeh CRM demonstration dataset after a
successful installation. Existing non-demo business data is preserved.

Options:
  --yes       Run without the interactive confirmation prompt.
  -h, --help  Show this help.

Authentication:
  The script first uses INITIAL_ADMIN_USERNAME and INITIAL_ADMIN_PASSWORD from
  .env. If those credentials have changed, it securely prompts for the current
  administrator password. For non-interactive automation, set
  TAWJEEH_ADMIN_USERNAME and TAWJEEH_ADMIN_PASSWORD in the process environment.

The loader owns only records identified with demo_* usernames, [Demo] names,
demo-* campaign slugs, and demo.*@example.org applicant emails. It is safe to
rerun: those records are updated instead of duplicated. Demo staff passwords
are reset to new temporary values on every run and printed once at completion.
USAGE
}

while (($#)); do
  case "$1" in
    --yes) ASSUME_YES=true ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1" ;;
  esac
  shift
done

require_env_file
require_command curl
require_command jq
require_command openssl

API_BASE="${PUBLIC_URL%/}/api/v1"
AUTH_BASE="${PUBLIC_URL%/}/auth"
BODY_FILE="$(mktemp)"
HTTP_CODE=""
HTTP_BODY=""
ADMIN_TOKEN=""
CREATED=0
UPDATED=0

declare -A PRODUCT_IDS=()
declare -A CAMPAIGN_IDS=()
declare -A LEAD_IDS=()

cleanup() {
  rm -f -- "$BODY_FILE"
}
trap cleanup EXIT

section() {
  printf '\n==> %s\n' "$1"
}

info() {
  printf '  [INFO] %s\n' "$1"
}

ok() {
  printf '  [OK] %s\n' "$1"
}

warn() {
  printf '  [WARN] %s\n' "$1" >&2
}

http_call() {
  local method="$1"
  local url="$2"
  local token="${3:-}"
  local data="${4-__NO_BODY__}"
  local -a args=(
    --silent --show-error --max-time 45
    --output "$BODY_FILE" --write-out '%{http_code}'
    --request "$method"
    --header 'Accept: application/json'
  )
  [[ -n "$token" ]] && args+=(--header "Authorization: Bearer $token")
  if [[ "$data" != "__NO_BODY__" ]]; then
    args+=(--header 'Content-Type: application/json' --data "$data")
  fi
  if ! HTTP_CODE="$(curl "${args[@]}" "$url")"; then
    die "Could not reach $url"
  fi
  HTTP_BODY="$(<"$BODY_FILE")"
}

api_call() {
  local method="$1"
  local path="$2"
  local token="${3:-}"
  local data="${4-__NO_BODY__}"
  http_call "$method" "$API_BASE$path" "$token" "$data"
}

require_status() {
  local expected="$1"
  local label="$2"
  case ",$expected," in
    *",$HTTP_CODE,"*) ;;
    *) die "$label failed: expected HTTP {${expected//,/ or }}, received $HTTP_CODE; response: ${HTTP_BODY:0:800}" ;;
  esac
}

try_admin_token() {
  local username="$1"
  local password="$2"
  local -a args=(
    --silent --show-error --max-time 30
    --output "$BODY_FILE" --write-out '%{http_code}'
    --request POST
    --header 'Content-Type: application/x-www-form-urlencoded'
    --data-urlencode "client_id=$KEYCLOAK_CLIENT_ID"
    --data-urlencode "username=$username"
    --data-urlencode "password=$password"
    --data-urlencode 'grant_type=password'
    --data-urlencode 'scope=openid'
  )
  if ! HTTP_CODE="$(curl "${args[@]}" "$AUTH_BASE/realms/$KEYCLOAK_REALM/protocol/openid-connect/token")"; then
    return 1
  fi
  HTTP_BODY="$(<"$BODY_FILE")"
  [[ "$HTTP_CODE" == "200" ]] || return 1
  ADMIN_TOKEN="$(jq -r '.access_token // empty' <<<"$HTTP_BODY")"
  [[ -n "$ADMIN_TOKEN" ]]
}

random_password() {
  printf 'Dm1!%s' "$(openssl rand -hex 10)"
}

upsert_user() {
  local username="$1"
  local email="$2"
  local first_name="$3"
  local last_name="$4"
  local role="$5"
  local password="$6"
  local user_id payload

  api_call GET /users "$ADMIN_TOKEN"
  require_status 200 "List users"
  user_id="$(jq -r --arg username "$username" '.[] | select(.username == $username) | .id' <<<"$HTTP_BODY" | head -n 1)"
  if [[ -z "$user_id" ]]; then
    payload="$(jq -nc \
      --arg username "$username" --arg email "$email" --arg first_name "$first_name" \
      --arg last_name "$last_name" --arg role "$role" --arg password "$password" \
      '{username:$username,email:$email,first_name:$first_name,last_name:$last_name,role:$role,initial_password:$password}')"
    api_call POST /users "$ADMIN_TOKEN" "$payload"
    require_status 201 "Create demo user $username"
    user_id="$(jq -er '.id' <<<"$HTTP_BODY")"
    CREATED=$((CREATED + 1))
    ok "Created @$username as $role"
  else
    payload="$(jq -nc \
      --arg email "$email" --arg first_name "$first_name" --arg last_name "$last_name" --arg role "$role" \
      '{email:$email,first_name:$first_name,last_name:$last_name,role:$role,enabled:true}')"
    api_call PATCH "/users/$user_id" "$ADMIN_TOKEN" "$payload"
    require_status 200 "Update demo user $username"
    payload="$(jq -nc --arg password "$password" '{temporary_password:$password}')"
    api_call POST "/users/$user_id/reset-password" "$ADMIN_TOKEN" "$payload"
    require_status 200 "Reset demo user password for $username"
    UPDATED=$((UPDATED + 1))
    ok "Updated @$username and issued a new temporary password"
  fi
}

upsert_product() {
  local key="$1"
  local name="$2"
  local category="$3"
  local description="$4"
  local price="$5"
  local product_id payload

  api_call GET /products "$ADMIN_TOKEN"
  require_status 200 "List products"
  product_id="$(jq -r --arg name "$name" '.[] | select(.name == $name) | .id' <<<"$HTTP_BODY" | head -n 1)"
  payload="$(jq -nc \
    --arg name "$name" --arg category "$category" --arg description "$description" --argjson price "$price" \
    '{name:$name,category:$category,description:$description,price:$price,active:true,image_url:null}')"
  if [[ -z "$product_id" ]]; then
    api_call POST /products "$ADMIN_TOKEN" "$payload"
    require_status 201 "Create demo product $name"
    product_id="$(jq -er '.id' <<<"$HTTP_BODY")"
    CREATED=$((CREATED + 1))
    ok "Created product: $name"
  else
    api_call PUT "/products/$product_id" "$ADMIN_TOKEN" "$payload"
    require_status 200 "Update demo product $name"
    UPDATED=$((UPDATED + 1))
    ok "Updated product: $name"
  fi
  PRODUCT_IDS["$key"]="$product_id"
}

upsert_campaign() {
  local key="$1"
  local name="$2"
  local slug="$3"
  local title="$4"
  local subtitle="$5"
  local published="$6"
  local form_config="$7"
  local campaign_id payload

  api_call GET /landing-pages "$ADMIN_TOKEN"
  require_status 200 "List campaigns"
  campaign_id="$(jq -r --arg slug "$slug" '.[] | select(.slug == $slug) | .id' <<<"$HTTP_BODY" | head -n 1)"
  payload="$(jq -nc \
    --arg name "$name" --arg slug "$slug" --arg title "$title" --arg subtitle "$subtitle" \
    --argjson published "$published" --argjson form_config "$form_config" \
    '{name:$name,slug:$slug,title:$title,subtitle:$subtitle,active:true,published:$published,form_config:$form_config,sections:[]}')"
  if [[ -z "$campaign_id" ]]; then
    api_call POST /landing-pages "$ADMIN_TOKEN" "$payload"
    require_status 201 "Create demo campaign $name"
    campaign_id="$(jq -er '.id' <<<"$HTTP_BODY")"
    CREATED=$((CREATED + 1))
    ok "Created campaign: $name"
  else
    api_call PUT "/landing-pages/$campaign_id" "$ADMIN_TOKEN" "$payload"
    require_status 200 "Update demo campaign $name"
    UPDATED=$((UPDATED + 1))
    ok "Updated campaign: $name"
  fi
  CAMPAIGN_IDS["$key"]="$campaign_id"
}

add_note_if_missing() {
  local lead_id="$1"
  local content="$2"
  local payload

  api_call GET "/leads/$lead_id" "$ADMIN_TOKEN"
  require_status 200 "Read demo lead before adding a note"
  if jq -e --arg content "$content" '.notes | any(.content == $content)' >/dev/null <<<"$HTTP_BODY"; then
    return
  fi
  payload="$(jq -nc --arg content "$content" '{content:$content}')"
  api_call POST "/leads/$lead_id/notes" "$ADMIN_TOKEN" "$payload"
  require_status 201 "Add note to demo lead"
  CREATED=$((CREATED + 1))
}

upsert_purchase() {
  local lead_id="$1"
  local product_key="$2"
  local amount="$3"
  local purchase_status="$4"
  local product_id purchase_id payload

  [[ -n "$product_key" ]] || return
  product_id="${PRODUCT_IDS[$product_key]:-}"
  [[ -n "$product_id" ]] || die "Unknown product key for demo purchase: $product_key"

  api_call GET "/leads/$lead_id" "$ADMIN_TOKEN"
  require_status 200 "Read demo lead before adding a sale"
  purchase_id="$(jq -r --arg product_id "$product_id" '.purchases[] | select(.product_id == $product_id) | .id' <<<"$HTTP_BODY" | head -n 1)"
  payload="$(jq -nc --arg product_id "$product_id" --argjson amount "$amount" --arg status "$purchase_status" \
    '{product_id:$product_id,amount:$amount,status:$status}')"
  if [[ -z "$purchase_id" ]]; then
    api_call POST "/leads/$lead_id/purchases" "$ADMIN_TOKEN" "$payload"
    require_status 201 "Create demo sale"
    CREATED=$((CREATED + 1))
  else
    payload="$(jq -nc --argjson amount "$amount" --arg status "$purchase_status" '{amount:$amount,status:$status}')"
    api_call PATCH "/leads/$lead_id/purchases/$purchase_id" "$ADMIN_TOKEN" "$payload"
    require_status 200 "Update demo sale"
    UPDATED=$((UPDATED + 1))
  fi
}

upsert_lead() {
  local spec="$1"
  local key email campaign_key campaign_slug advisor status lead_id submission patch_payload
  local note product_key purchase_amount purchase_status

  key="$(jq -r '.key' <<<"$spec")"
  email="$(jq -r '.email' <<<"$spec")"
  campaign_key="$(jq -r '.campaign' <<<"$spec")"
  campaign_slug="$(jq -r '.campaign_slug' <<<"$spec")"
  advisor="$(jq -r '.advisor' <<<"$spec")"
  status="$(jq -r '.status' <<<"$spec")"

  api_call GET "/leads?search=$email&page_size=100" "$ADMIN_TOKEN"
  require_status 200 "Search for demo lead $email"
  lead_id="$(jq -r --arg email "$email" '.items[] | select(.email == $email) | .id' <<<"$HTTP_BODY" | head -n 1)"

  submission="$(jq -c '{
    first_name,last_name,phone,email,city,program,academic_score,budget,
    financing_capacity,financing_source,french_level,english_level,
    certificates,languages,motivation,study_objectives,open_answers,
    consent_given:true
  }' <<<"$spec")"

  if [[ -z "$lead_id" ]]; then
    [[ -n "${CAMPAIGN_IDS[$campaign_key]:-}" ]] || die "Unknown campaign key for $email: $campaign_key"
    api_call POST "/public/landing-pages/$campaign_slug/submit" "" "$submission"
    require_status 201 "Submit demo applicant $email"
    lead_id="$(jq -er '.id' <<<"$HTTP_BODY")"
    CREATED=$((CREATED + 1))
    ok "Submitted applicant: $email"
  else
    info "Applicant already exists; refreshing demo profile: $email"
  fi

  patch_payload="$(jq -c --arg advisor "$advisor" --arg status "$status" '{
    first_name,last_name,phone,email,city,program,academic_score,budget,
    financing_capacity,financing_source,french_level,english_level,
    certificates,languages,motivation,study_objectives,open_answers,
    assigned_agent_username:$advisor,status:$status
  }' <<<"$spec")"
  api_call PATCH "/leads/$lead_id" "$ADMIN_TOKEN" "$patch_payload"
  require_status 200 "Update and assign demo lead $email"
  UPDATED=$((UPDATED + 1))
  LEAD_IDS["$key"]="$lead_id"

  while IFS= read -r note; do
    [[ -n "$note" ]] && add_note_if_missing "$lead_id" "$note"
  done < <(jq -r '.notes[]' <<<"$spec")

  product_key="$(jq -r '.purchase.product_key // empty' <<<"$spec")"
  purchase_amount="$(jq -r '.purchase.amount // empty' <<<"$spec")"
  purchase_status="$(jq -r '.purchase.status // empty' <<<"$spec")"
  if [[ -n "$product_key" ]]; then
    upsert_purchase "$lead_id" "$product_key" "$purchase_amount" "$purchase_status"
  fi
}

if [[ "$ASSUME_YES" != true ]]; then
  if [[ ! -t 0 ]]; then
    die "Interactive confirmation is unavailable. Rerun with --yes after reviewing --help."
  fi
  printf '%s\n' "This will keep a clearly marked demonstration dataset in the current Tawjeeh installation."
  read -r -p 'Continue? [y/N] ' confirmation
  [[ "$confirmation" =~ ^[Yy]$ ]] || { echo "Cancelled."; exit 0; }
fi

section "Platform readiness"
http_call GET "${PUBLIC_URL%/}/api/v1/health/ready"
require_status 200 "Platform readiness check"
jq -e '.status == "ok" and .checks.database == "ok" and .checks.redis == "ok"' >/dev/null <<<"$HTTP_BODY" \
  || die "The platform is not ready: ${HTTP_BODY:0:800}"
ok "Database and Redis are ready"

section "Administrator authentication"
ADMIN_USERNAME="${TAWJEEH_ADMIN_USERNAME:-${INITIAL_ADMIN_USERNAME:-admin}}"
ADMIN_PASSWORD="${TAWJEEH_ADMIN_PASSWORD:-${INITIAL_ADMIN_PASSWORD:-}}"
if ! try_admin_token "$ADMIN_USERNAME" "$ADMIN_PASSWORD"; then
  if [[ ! -t 0 ]]; then
    die "Administrator authentication failed. Set TAWJEEH_ADMIN_USERNAME and TAWJEEH_ADMIN_PASSWORD for non-interactive use."
  fi
  warn "The configured initial administrator password was not accepted."
  read -r -p "Administrator username [$ADMIN_USERNAME]: " entered_username
  ADMIN_USERNAME="${entered_username:-$ADMIN_USERNAME}"
  read -r -s -p "Current password for $ADMIN_USERNAME: " ADMIN_PASSWORD
  printf '\n'
  try_admin_token "$ADMIN_USERNAME" "$ADMIN_PASSWORD" || die "Administrator authentication failed."
fi
api_call GET /users/me "$ADMIN_TOKEN"
require_status 200 "Read administrator profile"
jq -e '.roles | index("admin")' >/dev/null <<<"$HTTP_BODY" || die "The authenticated account is not a CRM administrator."
ok "Authenticated as @$ADMIN_USERNAME"

section "Demo staff accounts"
DEMO_MANAGER_PASSWORD="$(random_password)"
DEMO_AMINA_PASSWORD="$(random_password)"
DEMO_YOUSSEF_PASSWORD="$(random_password)"

upsert_user "demo_manager" "demo.manager@example.org" "Nadia" "Berrada" "manager" "$DEMO_MANAGER_PASSWORD"
upsert_user "demo_advisor_amina" "demo.amina@example.org" "Amina" "El Mansouri" "sales_agent" "$DEMO_AMINA_PASSWORD"
upsert_user "demo_advisor_youssef" "demo.youssef@example.org" "Youssef" "Benali" "sales_agent" "$DEMO_YOUSSEF_PASSWORD"

api_call POST /agents/sync "$ADMIN_TOKEN" '{}'
require_status 200 "Synchronize demo advisors"
jq -e 'any(.username == "demo_advisor_amina" and .active == true) and any(.username == "demo_advisor_youssef" and .active == true)' \
  >/dev/null <<<"$HTTP_BODY" || die "Demo sales advisors were not synchronized as active advisors."
ok "Demo advisors are available for lead assignment"

section "Realistic service catalog"
upsert_product "orientation" "[Demo] Essential Orientation Consultation" "Orientation" \
  "A structured academic and career orientation session with a written action plan and suitable destination shortlist." 1500
upsert_product "france_application" "[Demo] France University Application" "Admissions France" \
  "End-to-end support for French university selection, Campus France preparation, document review, and application follow-up." 6800
upsert_product "canada_application" "[Demo] Canada Graduate Application" "Admissions Canada" \
  "Graduate-program selection, application strategy, statement review, and submission support for Canadian institutions." 8200
upsert_product "visa" "[Demo] Visa Preparation Package" "International mobility" \
  "Document checklist, financial-evidence review, interview preparation, and visa application readiness support." 3200
upsert_product "french_b2" "[Demo] French B2 Preparation" "Language preparation" \
  "Personalized French B2 preparation plan with level assessment, practice resources, and examination guidance." 2400
upsert_product "scholarship" "[Demo] Scholarship Application Review" "Funding" \
  "Scholarship search strategy plus professional review of the motivation letter, CV, and supporting documents." 1900

section "Published and draft campaigns"
FRANCE_FORM="$(jq -nc '{
  version:1,
  enabled_sections:["personal","academic","financial","languages","motivation"],
  content:{
    eyebrow:"2026 ADMISSIONS",
    cta_label:"Assess my study plan",
    form_title:"Tell us about your France study project",
    form_subtitle:"Complete the assessment so an advisor can prepare the next steps.",
    success_message:"Thank you. Your profile has been received and an advisor will review it shortly.",
    features:[
      {title:"Program matching",body:"Build a shortlist aligned with your academic profile and goals."},
      {title:"Application planning",body:"Understand documents, deadlines, and Campus France milestones."},
      {title:"Personal follow-up",body:"Continue with an assigned Tawjeeh sales advisor."}
    ]
  }
}')"
CANADA_FORM="$(jq -nc '{
  version:1,
  enabled_sections:["personal","academic","financial","languages","motivation"],
  content:{
    eyebrow:"CANADA GRADUATE PATHWAY",
    cta_label:"Check my eligibility",
    form_title:"Create your Canadian graduate-study profile",
    form_subtitle:"Share your academic, language, and financing information for an initial assessment.",
    success_message:"Your Canada pathway request has been recorded. Our team will contact you after review.",
    features:[
      {title:"Graduate options",body:"Compare programs that fit your background and career direction."},
      {title:"Budget readiness",body:"Connect tuition and living-cost expectations with your available budget."},
      {title:"Application quality",body:"Prepare a clear, complete, and competitive application."}
    ]
  }
}')"
SCHOLARSHIP_FORM="$(jq -nc '{
  version:1,
  enabled_sections:["personal","academic","financial","languages","motivation"],
  content:{
    eyebrow:"PREPARATION WORKSHOP",
    cta_label:"Prepare my profile",
    form_title:"Get ready for scholarship applications",
    form_subtitle:"This draft demonstrates a campaign that is still being prepared.",
    success_message:"Your scholarship-readiness request has been received.",
    features:[
      {title:"Opportunity search",body:"Identify funding options relevant to your destination and level."},
      {title:"Document review",body:"Improve your CV, essays, and motivation letter."},
      {title:"Deadline plan",body:"Organize applications into a realistic submission calendar."}
    ]
  }
}')"

upsert_campaign "france" "[Demo] Study in France 2026" "demo-study-france-2026" \
  "Build your study plan in France" \
  "Receive structured guidance for program selection, Campus France preparation, and your application timeline." \
  true "$FRANCE_FORM"
upsert_campaign "canada" "[Demo] Canada Graduate Pathway" "demo-canada-graduate-pathway" \
  "Plan your graduate studies in Canada" \
  "Assess your profile, financing readiness, language level, and next application steps with an advisor." \
  true "$CANADA_FORM"
upsert_campaign "scholarship" "[Demo] Scholarship Readiness Clinic" "demo-scholarship-readiness" \
  "Prepare a stronger scholarship application" \
  "Review your profile, motivation letter, CV, and funding strategy before the next application cycle." \
  false "$SCHOLARSHIP_FORM"

section "Applicant journeys, assignments, notes, and sales"
DEMO_LEADS=(
  '{"key":"lina","campaign":"france","campaign_slug":"demo-study-france-2026","advisor":"demo_advisor_amina","status":"Qualifié","first_name":"Lina","last_name":"Amrani","phone":"+212 661 245 810","email":"demo.lina@example.org","city":"Rabat","program":"Bachelor in Computer Science","academic_score":17.5,"budget":18000,"financing_capacity":"Good","financing_source":"Family savings","french_level":"B2","english_level":"C1","certificates":["IELTS 7.0"],"languages":["Arabic","French","English"],"motivation":"I want to apply this year for a strong computer science program in France and build a career in artificial intelligence.","study_objectives":"Join a French university with an applied computer science curriculum, then continue toward a master in AI.","open_answers":{"intent":"I would like an advisor to contact me rapidly and start my application plan."},"notes":["Initial qualification call completed. Lina has prepared her transcripts and IELTS result.","Next step: compare three computer science programs and confirm the Campus France calendar."],"purchase":null}'
  '{"key":"omar","campaign":"france","campaign_slug":"demo-study-france-2026","advisor":"demo_advisor_youssef","status":"Contacté","first_name":"Omar","last_name":"Idrissi","phone":"+212 662 781 904","email":"demo.omar@example.org","city":"Casablanca","program":"Master in Business Analytics","academic_score":14.2,"budget":9000,"financing_capacity":"Medium","financing_source":"Family contribution and personal savings","french_level":"B1","english_level":"B2","certificates":[],"languages":["Arabic","French","English"],"motivation":"I want to strengthen my business background with data analytics and apply for the next admission cycle.","study_objectives":"Find an affordable business analytics master in France and improve my French before interviews.","open_answers":{"intent":"Please contact me after 18:00 to discuss the first steps."},"notes":["First call completed. Omar needs language preparation before the application interview.","Sent a checklist of academic documents to prepare."],"purchase":{"product_key":"french_b2","amount":2400,"status":"pending"}}'
  '{"key":"sara","campaign":"france","campaign_slug":"demo-study-france-2026","advisor":"demo_advisor_amina","status":"Client","first_name":"Sara","last_name":"Benjelloun","phone":"+212 663 410 725","email":"demo.sara@example.org","city":"Marrakech","program":"Master in International Management","academic_score":18.1,"budget":26000,"financing_capacity":"High","financing_source":"Parents","french_level":"C1","english_level":"C1","certificates":["TOEFL 103","DELF C1"],"languages":["Arabic","French","English"],"motivation":"I am ready to begin my application this year and need professional help selecting competitive international management programs.","study_objectives":"Secure admission to a French business school and prepare a complete Campus France application.","open_answers":{"intent":"I am ready to start immediately and schedule an application meeting."},"notes":["Profile review completed with the applicant and her parents.","Full application-support package accepted; document review meeting scheduled."],"purchase":{"product_key":"france_application","amount":6800,"status":"paid"}}'
  '{"key":"mehdi","campaign":"france","campaign_slug":"demo-study-france-2026","advisor":"demo_advisor_youssef","status":"À contacter","first_name":"Mehdi","last_name":"Alaoui","phone":"+212 664 902 163","email":"demo.mehdi@example.org","city":"Fes","program":"Bachelor in Mechanical Engineering","academic_score":11.8,"budget":5200,"financing_capacity":"Medium","financing_source":"Family","french_level":"B2","english_level":"A2","certificates":[],"languages":["Arabic","French"],"motivation":"I am exploring engineering study options and want to understand which pathway is realistic for my current grades.","study_objectives":"Compare foundation and bachelor options in France before deciding whether to apply.","open_answers":{"intent":"Contact me next week after my examinations."},"notes":["New applicant. Advisor should clarify academic prerequisites and the available annual budget."],"purchase":null}'
  '{"key":"nour","campaign":"canada","campaign_slug":"demo-canada-graduate-pathway","advisor":"demo_advisor_amina","status":"Qualifié","first_name":"Nour","last_name":"El Fassi","phone":"+212 665 338 492","email":"demo.nour@example.org","city":"Tangier","program":"Master in Cybersecurity","academic_score":16.8,"budget":24000,"financing_capacity":"Good","financing_source":"Family savings and scholarship","french_level":"B2","english_level":"C1","certificates":["IELTS 7.5","Cisco CCNA"],"languages":["Arabic","French","English"],"motivation":"I want to specialize in cybersecurity in Canada and apply for admission and scholarship opportunities this year.","study_objectives":"Select a practical cybersecurity graduate program with internship opportunities and a realistic funding plan.","open_answers":{"intent":"I want to begin the shortlist and scholarship review rapidly."},"notes":["Strong technical profile. Candidate has CCNA and relevant final-year project experience.","Next step: shortlist programs in Quebec and Ontario, then compare tuition requirements."],"purchase":{"product_key":"orientation","amount":1500,"status":"paid"}}'
  '{"key":"adam","campaign":"canada","campaign_slug":"demo-canada-graduate-pathway","advisor":"demo_advisor_youssef","status":"Opportunité","first_name":"Adam","last_name":"Tazi","phone":"+212 666 704 318","email":"demo.adam@example.org","city":"Casablanca","program":"Graduate Diploma in Supply Chain Management","academic_score":13.4,"budget":15000,"financing_capacity":"Good","financing_source":"Employer support and savings","french_level":"B2","english_level":"B2","certificates":["TOEIC 850"],"languages":["Arabic","French","English"],"motivation":"I have three years of logistics experience and want a Canadian graduate program that supports career progression.","study_objectives":"Apply to a practical supply chain program and prepare a credible professional study plan.","open_answers":{"intent":"Arrange a rendez-vous this week so I can start collecting documents."},"notes":["Candidate has relevant professional experience and employer support.","Application package proposal presented; waiting for confirmation."],"purchase":{"product_key":"canada_application","amount":8200,"status":"pending"}}'
  '{"key":"imane","campaign":"canada","campaign_slug":"demo-canada-graduate-pathway","advisor":"demo_advisor_amina","status":"Perdu","first_name":"Imane","last_name":"Haddad","phone":"+212 667 129 846","email":"demo.imane@example.org","city":"Agadir","program":"Master in Environmental Science","academic_score":15.1,"budget":7800,"financing_capacity":"Medium","financing_source":"Scholarship required","french_level":"C1","english_level":"B1","certificates":[],"languages":["Arabic","French","English"],"motivation":"I am interested in environmental programs but can only continue if I receive substantial scholarship funding.","study_objectives":"Identify Canadian environmental science programs and external scholarship options.","open_answers":{"intent":"Send funding information first; I cannot commit before confirming a scholarship."},"notes":["Applicant cannot proceed without full funding and has postponed the project.","Opportunity closed for now; retain context if the applicant returns next cycle."],"purchase":{"product_key":"scholarship","amount":1900,"status":"cancelled"}}'
  '{"key":"yasmine","campaign":"france","campaign_slug":"demo-study-france-2026","advisor":"demo_advisor_youssef","status":"Nouveau","first_name":"Yasmine","last_name":"Chraibi","phone":"+212 668 553 270","email":"demo.yasmine@example.org","city":"Oujda","program":"Bachelor in Graphic Design","academic_score":15.6,"budget":12000,"financing_capacity":"Good","financing_source":"Parents","french_level":"B2","english_level":"B1","certificates":["Portfolio available"],"languages":["Arabic","French"],"motivation":"I want to study graphic design in France and develop a professional portfolio for admission.","study_objectives":"Compare public and private design schools and understand portfolio and application requirements.","open_answers":{"intent":"Please contact me soon with an orientation appointment."},"notes":["Fresh campaign application intentionally left at New status for queue-triage practice."],"purchase":null}'
)

for lead_spec in "${DEMO_LEADS[@]}"; do
  upsert_lead "$lead_spec"
done
ok "Eight realistic applicant journeys are available"

section "Recommendation jobs"
for lead_id in "${LEAD_IDS[@]}"; do
  api_call GET "/leads/$lead_id" "$ADMIN_TOKEN"
  require_status 200 "Read recommendation status"
  recommendation_count="$(jq -r '.recommendations | length' <<<"$HTTP_BODY")"
  recommendation_status="$(jq -r '.recommendation_status' <<<"$HTTP_BODY")"
  if [[ "$recommendation_count" == "0" && "$recommendation_status" != "pending" && "$recommendation_status" != "processing" ]]; then
    api_call POST "/leads/$lead_id/recommend" "$ADMIN_TOKEN" '{}'
    if [[ "$HTTP_CODE" != "202" ]]; then
      warn "Could not requeue recommendations for lead $lead_id (HTTP $HTTP_CODE)."
    fi
  fi
done

remaining=0
for _attempt in {1..15}; do
  remaining=0
  for lead_id in "${LEAD_IDS[@]}"; do
    api_call GET "/leads/$lead_id" "$ADMIN_TOKEN"
    require_status 200 "Poll demo recommendation"
    recommendation_count="$(jq -r '.recommendations | length' <<<"$HTTP_BODY")"
    recommendation_status="$(jq -r '.recommendation_status' <<<"$HTTP_BODY")"
    if [[ "$recommendation_count" == "0" && ( "$recommendation_status" == "pending" || "$recommendation_status" == "processing" ) ]]; then
      remaining=$((remaining + 1))
    fi
  done
  ((remaining == 0)) && break
  sleep 2
done
if ((remaining > 0)); then
  warn "$remaining recommendation job(s) are still running. They will appear in the CRM when the worker finishes."
else
  ok "Recommendation processing reached a stable state"
fi

section "Final verification"
api_call GET '/leads?search=demo.&page_size=100' "$ADMIN_TOKEN"
require_status 200 "List generated demo leads"
DEMO_LEAD_COUNT="$(jq '[.items[] | select(.email | startswith("demo.") and endswith("@example.org"))] | length' <<<"$HTTP_BODY")"
((DEMO_LEAD_COUNT >= 8)) || die "Expected at least 8 demo leads, found $DEMO_LEAD_COUNT."
api_call GET /dashboard/summary "$ADMIN_TOKEN"
require_status 200 "Read populated dashboard"
TOTAL_LEADS="$(jq -r '.total_leads' <<<"$HTTP_BODY")"
CONVERSION_RATE="$(jq -r '.conversion_rate' <<<"$HTTP_BODY")"
ok "Dashboard now contains $TOTAL_LEADS total lead(s) with a ${CONVERSION_RATE}% conversion rate"

printf '\n============================================================\n'
printf ' Tawjeeh demonstration dataset is ready\n'
printf '============================================================\n'
printf 'Created this run: %d record operation(s)\n' "$CREATED"
printf 'Updated this run: %d record operation(s)\n' "$UPDATED"
printf '\nPublished campaign pages:\n'
printf '  France: %s/p/demo-study-france-2026\n' "${PUBLIC_URL%/}"
printf '  Canada: %s/p/demo-canada-graduate-pathway\n' "${PUBLIC_URL%/}"
printf '\nTemporary staff credentials (current for this run):\n'
printf '  Manager       username: demo_manager          password: %s\n' "$DEMO_MANAGER_PASSWORD"
printf '  Sales advisor username: demo_advisor_amina    password: %s\n' "$DEMO_AMINA_PASSWORD"
printf '  Sales advisor username: demo_advisor_youssef  password: %s\n' "$DEMO_YOUSSEF_PASSWORD"
printf '\nEach demo user must choose a personal password at first sign-in.\n'
printf 'Save these temporary credentials securely now; they are not written to a file.\n'
printf 'Read USER_GUIDE.md, section 8, for the complete guided tour.\n'
