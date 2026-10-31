#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"

SKIP_TESTS=0
case "${1:-}" in
  "") ;;
  --skip-tests) SKIP_TESTS=1 ;;
  -h|--help)
    echo "Usage: $0 [--skip-tests]"
    exit 0
    ;;
  *) die "Unknown option: $1" ;;
esac

require_env_file

mkdir -p logs
LOG_FILE="logs/update-$(date +%Y%m%d-%H%M%S).log"
exec > >(tee -a "$LOG_FILE") 2>&1

on_error() {
  code=$?
  echo "Update failed with exit code $code. Existing data backup remains available." >&2
  compose ps || true
  compose logs --tail=80 backend worker keycloak postgres redis frontend || true
  exit "$code"
}
trap on_error ERR

echo "Tawjeeh update started at $(date -Is)"
./scripts/validate-source.sh
if [[ $SKIP_TESTS -eq 0 ]]; then
  ./scripts/test.sh
fi
./scripts/backup.sh

if [[ -d .git ]]; then
  git status --short
  git pull --ff-only
  ./scripts/validate-source.sh
  if [[ $SKIP_TESTS -eq 0 ]]; then
    ./scripts/test.sh
  fi
else
  echo "Archive installation detected; deploying the current extracted source."
fi

compose config --quiet
compose pull postgres redis keycloak
compose build --pull backend frontend
compose up -d postgres redis keycloak
compose run --rm migrate
compose run --rm seed
compose run --rm keycloak-config
compose up -d --remove-orphans
./scripts/wait-for.sh "${PUBLIC_URL}/healthz" 240
./scripts/wait-for.sh "${PUBLIC_URL}/api/v1/health/ready" 240
./scripts/smoke-test.sh
./scripts/status.sh
trap - ERR
echo "Update completed. Log: $LOG_FILE"
