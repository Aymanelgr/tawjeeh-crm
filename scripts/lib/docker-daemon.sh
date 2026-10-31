#!/usr/bin/env bash
# Ensure Docker Engine is running (Docker CE uses socket activation).

ensure_docker_daemon() {
  local sudo_cmd=()
  if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
    command -v sudo >/dev/null || {
      echo "sudo is required to start Docker." >&2
      return 1
    }
    sudo_cmd=(sudo)
  fi

  docker_ready() {
    docker info >/dev/null 2>&1 \
      || { ((${#sudo_cmd[@]})) && "${sudo_cmd[@]}" docker info >/dev/null 2>&1; }
  }

  docker_ready && return 0

  echo "Recovering Docker daemon (socket activation)..."
  "${sudo_cmd[@]}" systemctl stop docker.service docker.socket 2>/dev/null || true
  "${sudo_cmd[@]}" systemctl reset-failed docker.service docker.socket 2>/dev/null || true
  "${sudo_cmd[@]}" systemctl start containerd.service
  "${sudo_cmd[@]}" systemctl start docker.socket
  "${sudo_cmd[@]}" systemctl start docker.service

  local attempt
  for attempt in $(seq 1 30); do
    docker_ready && return 0
    sleep 1
  done

  echo "Docker daemon did not become ready within 30 seconds." >&2
  echo "Check: sudo systemctl status docker.service docker.socket" >&2
  echo "       sudo journalctl -xeu docker.service --no-pager -n 50" >&2
  return 1
}
