#!/usr/bin/env bash
set -Eeuo pipefail
URL="${1:?URL required}"
TIMEOUT="${2:-120}"
START="$(date +%s)"
until curl -fsS --max-time 5 "$URL" >/dev/null; do
  if (( $(date +%s) - START > TIMEOUT )); then
    echo "Timeout waiting for $URL" >&2
    exit 1
  fi
  echo "Waiting for $URL ..."
  sleep 3
done
echo "$URL is ready"
