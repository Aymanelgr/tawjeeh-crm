#!/usr/bin/env bash
# Shared helpers for Tawjeeh operational scripts.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

die() {
  echo "ERROR: $*" >&2
  exit 1
}

require_command() {
  command -v "$1" >/dev/null 2>&1 || die "Required command not found: $1"
}

require_env_file() {
  [[ -f "$ROOT_DIR/.env" ]] || die ".env not found. Run ./scripts/install.sh first."
  set -a
  # shellcheck disable=SC1091
  source "$ROOT_DIR/.env"
  set +a
}

select_docker_command() {
  if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    DOCKER=(docker)
  elif command -v sudo >/dev/null 2>&1 && command -v docker >/dev/null 2>&1 \
    && sudo -n docker info >/dev/null 2>&1; then
    DOCKER=(sudo -n docker)
  elif [[ -t 0 ]] && command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1; then
    DOCKER=(sudo docker)
  else
    die "Docker is unavailable or this account cannot access the Docker daemon. Log in again after installation, or use a sudo-enabled account."
  fi
}

ensure_docker_selected() {
  declare -p DOCKER >/dev/null 2>&1 || select_docker_command
}

docker_cmd() {
  ensure_docker_selected
  "${DOCKER[@]}" "$@"
}

compose() {
  docker_cmd compose "$@"
}

project_version() {
  cat "$ROOT_DIR/VERSION"
}
