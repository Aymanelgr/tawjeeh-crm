#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"
if [[ $# -gt 0 ]]; then compose logs -f --tail=200 "$@"; else compose logs -f --tail=100 backend worker frontend keycloak; fi
