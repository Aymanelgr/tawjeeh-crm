#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=scripts/lib/docker-daemon.sh
source "$ROOT_DIR/scripts/lib/docker-daemon.sh"

ensure_docker_daemon
docker info
echo "Docker daemon is ready."
