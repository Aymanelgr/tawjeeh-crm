#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"

ENV_FILE="$ROOT_DIR/.env"
if [[ -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ENV_FILE"
  set +a
else
  ENV_FILE="$ROOT_DIR/.env.example"
fi

echo
echo "=== Tawjeeh CRM — Full reset / uninstall ==="
echo
echo "This will:"
echo "  • Stop and remove ALL Tawjeeh containers (any project name / version)"
echo "  • Remove Docker volumes (database, Redis, uploads — all CRM data)"
echo "  • Remove Docker images built for Tawjeeh"
echo "  • Optionally delete .env secrets and installation logs"
echo

read -r -p "Continue with full reset? [y/N]: " CONFIRM
if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
  echo "Cancelled."
  exit 0
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker not found — skipped container/image cleanup."
else
  if docker info >/dev/null 2>&1; then
    select_docker_command
  elif command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1; then
    DOCKER=(sudo docker)
  else
    echo "Docker daemon unavailable — skipped container/image cleanup."
    DOCKER=()
  fi
fi

if declare -p DOCKER >/dev/null 2>&1; then
  mapfile -t PROJECTS < <(
    {
      echo "${PROJECT_NAME:-tawjeeh-crm}"
      echo "tawjeeh-crm"
      echo "tawjeeh-mini-crm"
      docker_cmd ps -a --format '{{.Label "com.docker.compose.project"}}' 2>/dev/null \
        | grep -i tawjeeh || true
    } | awk 'NF && !seen[$0]++'
  )

  if docker_cmd compose version >/dev/null 2>&1 && [[ -f "$ROOT_DIR/docker-compose.yml" ]]; then
    for project in "${PROJECTS[@]}"; do
      echo "Stopping compose project: ${project}"
      docker_cmd compose --env-file "$ENV_FILE" -p "$project" -f "$ROOT_DIR/docker-compose.yml" \
        down -v --remove-orphans --rmi all 2>/dev/null \
        || docker_cmd compose --env-file "$ENV_FILE" -p "$project" -f "$ROOT_DIR/docker-compose.yml" \
        down -v --remove-orphans 2>/dev/null \
        || true
    done
  fi

  mapfile -t REMAINING < <(docker_cmd ps -aq --filter "name=tawjeeh" 2>/dev/null || true)
  if ((${#REMAINING[@]})); then
    echo "Force stopping ${#REMAINING[@]} remaining Tawjeeh container(s)..."
    docker_cmd stop "${REMAINING[@]}" 2>/dev/null || true
    docker_cmd rm -f "${REMAINING[@]}" 2>/dev/null || true
  fi

  mapfile -t VOLUMES < <(docker_cmd volume ls -q 2>/dev/null | grep -i tawjeeh || true)
  if ((${#VOLUMES[@]})); then
    echo "Removing ${#VOLUMES[@]} Tawjeeh volume(s)..."
    docker_cmd volume rm -f "${VOLUMES[@]}" 2>/dev/null || true
  fi

  mapfile -t NETWORKS < <(docker_cmd network ls -q --filter "name=tawjeeh" 2>/dev/null || true)
  if ((${#NETWORKS[@]})); then
    echo "Removing ${#NETWORKS[@]} Tawjeeh network(s)..."
    docker_cmd network rm "${NETWORKS[@]}" 2>/dev/null || true
  fi

  mapfile -t IMAGES < <(
    docker_cmd images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null \
      | grep -iE '^tawjeeh' || true
  )
  if ((${#IMAGES[@]})); then
    echo "Removing ${#IMAGES[@]} Tawjeeh image(s)..."
    docker_cmd rmi -f "${IMAGES[@]}" 2>/dev/null || true
  fi

  STILL_RUNNING="$(docker_cmd ps --filter "name=tawjeeh" --format '{{.Names}}' 2>/dev/null | wc -l | tr -d ' ')"
  if [[ "$STILL_RUNNING" != "0" ]]; then
    echo "WARNING: Some Tawjeeh containers are still running. Try: sudo ./scripts/uninstall.sh" >&2
    docker_cmd ps --filter "name=tawjeeh" 2>/dev/null || true
  else
    echo "All Tawjeeh containers removed."
  fi
fi

read -r -p "Delete .env and generated secrets? [y/N]: " DELETE_ENV
if [[ "$DELETE_ENV" =~ ^[Yy]$ ]]; then
  rm -f "$ROOT_DIR/.env"
  rm -f "$ROOT_DIR"/.env.backup-* 2>/dev/null || true
  echo "Removed .env"
fi

read -r -p "Delete logs and backups? [y/N]: " DELETE_LOGS
if [[ "$DELETE_LOGS" =~ ^[Yy]$ ]]; then
  rm -rf "$ROOT_DIR"/logs/* "$ROOT_DIR"/backups/* 2>/dev/null || true
  echo "Cleared logs/ and backups/"
fi

echo
echo "Full reset complete. Reinstall with: ./scripts/install.sh"
echo
