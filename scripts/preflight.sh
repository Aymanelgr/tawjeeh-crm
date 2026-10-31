#!/usr/bin/env bash
set -Eeuo pipefail
WITH_AI=0
SKIP_PORTS=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-ai) WITH_AI=1 ;;
    --skip-ports) SKIP_PORTS=1 ;;
    *) echo "Usage: $0 [--with-ai] [--skip-ports]" >&2; exit 2 ;;
  esac
  shift
done

failures=0
warnings=0
ok() { printf '[OK] %s\n' "$*"; }
warn() { printf '[WARN] %s\n' "$*" >&2; warnings=$((warnings + 1)); }
fail() { printf '[FAIL] %s\n' "$*" >&2; failures=$((failures + 1)); }

if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
  [[ "${ID:-}" == "ubuntu" ]] && ok "Operating system: ${PRETTY_NAME}" || fail "Ubuntu is required; detected ${PRETTY_NAME:-unknown}"
else
  fail "/etc/os-release is unavailable"
fi

ARCH="$(uname -m)"
case "$ARCH" in
  x86_64|aarch64|arm64) ok "Architecture: $ARCH" ;;
  *) warn "Architecture $ARCH has not been validated for this deployment" ;;
esac

CPU="$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 1)"
(( CPU >= 4 )) && ok "CPU cores: $CPU" || warn "Only $CPU CPU cores detected; 4 or more are recommended"

MEM_GB="$(awk '/MemTotal/ {print int($2/1024/1024)}' /proc/meminfo)"
if (( WITH_AI )); then
  (( MEM_GB >= 16 )) && ok "Memory: ${MEM_GB} GB for local AI" || warn "Local AI recommends at least 16 GB memory (${MEM_GB} GB detected); AI may be slow"
else
  (( MEM_GB >= 8 )) && ok "Memory: ${MEM_GB} GB" || warn "${MEM_GB} GB detected; 8 GB is recommended for the full CRM stack"
fi

DISK_GB="$(df -Pk . | awk 'NR==2 {print int($4/1024/1024)}')"
REQUIRED_DISK=15
(( WITH_AI )) && REQUIRED_DISK=40
(( DISK_GB >= REQUIRED_DISK )) && ok "Free disk: ${DISK_GB} GB" || warn "At least ${REQUIRED_DISK} GB free disk is recommended (${DISK_GB} GB available)"

if (( SKIP_PORTS )); then
  warn "Port availability checks skipped for an existing installation"
else
  PORTS=(3000)
  (( WITH_AI )) && PORTS+=(1234 1235)
  for port in "${PORTS[@]}"; do
    if command -v ss >/dev/null && ss -H -ltn "sport = :$port" 2>/dev/null | grep -q .; then
      fail "TCP port $port is already in use"
    else
      ok "TCP port $port is available"
    fi
  done
fi

for host in download.docker.com quay.io registry-1.docker.io; do
  if getent ahosts "$host" >/dev/null 2>&1; then
    ok "DNS resolution: $host"
  else
    warn "Cannot resolve $host; installation may fail if the server has no Internet/DNS access"
  fi
done

if (( failures > 0 )); then
  echo "Preflight failed with $failures blocking issue(s) and $warnings warning(s)." >&2
  exit 1
fi
echo "Preflight passed with $warnings warning(s)."
