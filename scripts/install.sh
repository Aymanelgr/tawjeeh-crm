#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
mkdir -p logs
INSTALL_LOG="logs/install-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$INSTALL_LOG") 2>&1

WITH_AI=0
PUBLIC_URL_ARG=""
LM_STUDIO_URL=""
SKIP_TESTS=0
NON_INTERACTIVE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-ai) WITH_AI=1; NON_INTERACTIVE=1 ;;
    --without-ai) WITH_AI=0; NON_INTERACTIVE=1 ;;
    --public-url) PUBLIC_URL_ARG="${2:?Missing value for --public-url}"; NON_INTERACTIVE=1; shift ;;
    --lm-studio-url) LM_STUDIO_URL="${2:?Missing value for --lm-studio-url}"; shift ;;
    --skip-tests) SKIP_TESTS=1 ;;
    -h|--help)
      cat <<USAGE
Tawjeeh CRM — installer

Usage: $0 [options]

Interactive mode (default):
  Prompts for server URL, AI enablement, and LM Studio URL.

Options (non-interactive / CI):
  --public-url URL     Public application URL (e.g. http://192.168.1.50:3000)
  --with-ai            Enable AI recommendations (installs LM Studio)
  --without-ai         Disable AI recommendations
  --lm-studio-url URL  LM Studio OpenAI API base (default: http://host.docker.internal:1234/v1)
  --skip-tests         Skip QA before deploy (not recommended)

Examples:
  $0
  $0 --public-url http://192.168.1.50:3000 --with-ai
USAGE
      exit 0
      ;;
    http://*|https://*)
      PUBLIC_URL_ARG="$1"
      NON_INTERACTIVE=1
      ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

prompt_default() {
  local label="$1" default="$2" value=""
  read -r -p "${label} [${default}]: " value
  if [[ -z "$value" ]]; then
    echo "$default"
  else
    echo "$value"
  fi
}

if [[ $NON_INTERACTIVE -eq 0 ]]; then
  echo
  echo "=== Tawjeeh CRM — Installation ==="
  echo
  DEFAULT_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
  DEFAULT_IP="${DEFAULT_IP:-127.0.0.1}"
  PUBLIC_URL_ARG="$(prompt_default "Public server URL (Ubuntu IP + port 3000)" "http://${DEFAULT_IP}:3000")"
  AI_ANSWER="$(prompt_default "Enable AI recommendations? (y/n)" "n")"
  if [[ "$AI_ANSWER" =~ ^[Yy] ]]; then
    WITH_AI=1
    LM_STUDIO_URL="$(prompt_default "LM Studio OpenAI API URL" "http://host.docker.internal:1234/v1")"
  else
    WITH_AI=0
  fi
  echo
fi

if [[ -z "$PUBLIC_URL_ARG" ]]; then
  DEFAULT_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
  DEFAULT_IP="${DEFAULT_IP:-127.0.0.1}"
  PUBLIC_URL_ARG="http://${DEFAULT_IP}:3000"
fi

if [[ $WITH_AI -eq 0 && -z "$LM_STUDIO_URL" ]]; then
  export AI_ENABLED=false
else
  export AI_ENABLED=true
  export LM_STUDIO_BASE_URL="${LM_STUDIO_URL:-http://host.docker.internal:1234/v1}"
fi

on_error() {
  code=$?
  echo
  echo "Installation failed with exit code $code."
  echo "Log: $ROOT_DIR/$INSTALL_LOG"
  if command -v docker >/dev/null 2>&1; then
    (docker compose ps 2>/dev/null || sudo docker compose ps 2>/dev/null || true)
    (docker compose logs --tail=80 backend worker keycloak postgres redis frontend 2>/dev/null \
      || sudo docker compose logs --tail=80 backend worker keycloak postgres redis frontend 2>/dev/null \
      || true)
  fi
  exit "$code"
}
trap on_error ERR

echo "Tawjeeh installation started at $(date -Is)"
echo "Public URL: ${PUBLIC_URL_ARG}"
echo "AI enabled: ${AI_ENABLED:-true}"

if [[ "$(uname -s)" != "Linux" || ! -r /etc/os-release ]]; then
  echo "This installer targets an Ubuntu Linux server." >&2
  exit 1
fi
# shellcheck disable=SC1091
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" ]]; then
  echo "Unsupported operating system: ${PRETTY_NAME:-unknown}. Ubuntu is required." >&2
  exit 1
fi

SUDO=""
if [[ $EUID -ne 0 ]]; then
  command -v sudo >/dev/null || { echo "sudo is required" >&2; exit 1; }
  SUDO="sudo"
fi

install_base_packages() {
  if base_packages_ready; then
    echo "Base packages already installed; skipping apt"
    return 0
  fi
  $SUDO apt-get update
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y \
    ca-certificates curl gnupg jq openssl python3 git make unzip tar iproute2
}

install_docker() {
  echo "Installing Docker Engine from Docker's Ubuntu APT repository"
  $SUDO install -m 0755 -d /etc/apt/keyrings
  $SUDO curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  $SUDO chmod a+r /etc/apt/keyrings/docker.asc
  # shellcheck disable=SC1091
  . /etc/os-release
  CODENAME="${UBUNTU_CODENAME:-$VERSION_CODENAME}"
  ARCH="$(dpkg --print-architecture)"
  cat <<REPO | $SUDO tee /etc/apt/sources.list.d/docker.sources >/dev/null
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${CODENAME}
Components: stable
Architectures: ${ARCH}
Signed-By: /etc/apt/keyrings/docker.asc
REPO
  $SUDO apt-get update
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y \
    docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  $SUDO systemctl enable docker.socket docker.service
  ensure_docker_daemon
  if [[ $EUID -ne 0 ]]; then
    $SUDO usermod -aG docker "$USER" || true
  fi
}

ensure_script_permissions() {
  local script
  for script in scripts/*.sh infra/postgres/*.sh frontend/docker-entrypoint.d/*.sh; do
    [[ -f "$script" && ! -x "$script" ]] && chmod +x "$script" 2>/dev/null || true
  done
}

base_packages_ready() {
  local pkg
  for pkg in ca-certificates curl gnupg jq openssl python3 git make unzip tar iproute2; do
    dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q 'install ok installed' || return 1
  done
}

# shellcheck source=scripts/lib/docker-daemon.sh
source "$ROOT_DIR/scripts/lib/docker-daemon.sh"

install_base_packages
ensure_script_permissions
./scripts/validate-source.sh

PREFLIGHT_ARGS=()
[[ $WITH_AI -eq 1 ]] && PREFLIGHT_ARGS+=(--with-ai)
[[ -f .env ]] && PREFLIGHT_ARGS+=(--skip-ports)
./scripts/preflight.sh "${PREFLIGHT_ARGS[@]}"

if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  install_docker
else
  ensure_docker_daemon || true
fi

if docker info >/dev/null 2>&1; then
  DOCKER=(docker)
elif [[ -n "$SUDO" ]] && $SUDO docker info >/dev/null 2>&1; then
  DOCKER=($SUDO docker)
else
  echo "Docker daemon is unavailable. Try: ./scripts/repair-docker.sh" >&2
  exit 1
fi
compose() { "${DOCKER[@]}" compose "$@"; }

./scripts/generate-env.sh "$PUBLIC_URL_ARG"

# Persist installer AI choices in .env, then load that file for Compose interpolation.
# Compose prefers the current shell environment over .env; sourcing the stale example
# URL first would keep containers on host.docker.internal even after the file is updated.
if [[ "${AI_ENABLED:-true}" == "false" ]]; then
  sed -i 's/^AI_ENABLED=.*/AI_ENABLED=false/' .env
else
  sed -i 's/^AI_ENABLED=.*/AI_ENABLED=true/' .env
  if [[ -n "${LM_STUDIO_BASE_URL:-}" ]]; then
    sed -i "s|^LM_STUDIO_BASE_URL=.*|LM_STUDIO_BASE_URL=${LM_STUDIO_BASE_URL}|" .env
  fi
  sed -i 's|^AI_MODEL=.*|AI_MODEL=llama-3.2-3b-instruct|' .env
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

mkdir -p backups logs

compose config --quiet

if [[ $SKIP_TESTS -eq 0 ]]; then
  echo "Running pre-deployment QA"
  compose build backend-test
  compose run --rm --no-deps backend-test sh -ec \
    'ruff check app tests && python -m compileall -q app alembic tests && pytest -q --cov=app --cov-branch --cov-fail-under=80'
  "${DOCKER[@]}" run --rm \
    -v "$ROOT_DIR/frontend:/app" -v tawjeeh_frontend_node_modules:/app/node_modules \
    -w /app node:22-alpine sh -ec \
    'npm install --no-audit --no-fund && npm run lint && npm test && npm run build'
fi

compose pull postgres redis keycloak
compose up -d --build --remove-orphans

./scripts/wait-for.sh "${PUBLIC_URL}/healthz" 300
./scripts/wait-for.sh "${PUBLIC_URL}/api/v1/health/ready" 300

# LM Studio local installation is optional - skip if using remote LM Studio
# To install LM Studio locally, run: ./scripts/install-lmstudio.sh
if [[ $WITH_AI -eq 1 ]]; then
  echo "AI is enabled. Using LM Studio at: ${LM_STUDIO_BASE_URL}"
  echo "Note: Local LM Studio installation skipped. Run ./scripts/install-lmstudio.sh manually if needed."
  compose up -d --no-deps --force-recreate backend worker
fi

./scripts/smoke-test.sh
./scripts/status.sh
trap - ERR

cat <<SUMMARY

Tawjeeh CRM is ready.
Application:       ${PUBLIC_URL}
Guide in-app:      Help guide button in the sidebar
API documentation: ${PUBLIC_URL}/api/docs
Keycloak admin:    ${PUBLIC_URL}/auth/admin/

Credentials:       ${ROOT_DIR}/.env (mode 0600; never commit it)
Installation log:  ${ROOT_DIR}/${INSTALL_LOG}
Full reset:        ./scripts/uninstall.sh
SUMMARY
