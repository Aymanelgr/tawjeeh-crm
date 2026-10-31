#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"
require_env_file
OUT="${1:-diagnostic-$(date +%Y%m%d-%H%M%S).txt}"
{
  echo "Tawjeeh diagnostic report - $(date -Is)"
  echo; echo "== Host =="; uname -a; df -h; free -h || true
  echo; echo "== Docker =="; docker_cmd version; compose version
  echo; echo "== Services =="; compose ps
  echo; echo "== Readiness =="; curl -sS "${PUBLIC_URL}/api/v1/health/ready" || true
  echo; echo "== LM Studio =="; curl -sS --max-time 5 http://127.0.0.1:1234/v1/models || true
  echo; echo "== Recent logs =="; compose logs --tail=150 backend worker keycloak frontend
} > "$OUT" 2>&1
echo "Diagnostic written to $OUT"
