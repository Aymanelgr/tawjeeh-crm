#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
AI_MODEL="${AI_MODEL:-llama-3.2-3b-instruct}"

SUDO=""
if [[ $EUID -ne 0 ]]; then
  command -v sudo >/dev/null || { echo "sudo is required" >&2; exit 1; }
  SUDO="sudo"
  TARGET_USER="$USER"
else
  TARGET_USER="${SUDO_USER:-}"
  [[ -n "$TARGET_USER" && "$TARGET_USER" != "root" ]] || {
    echo "Run this script as a regular user with sudo, not from a direct root shell." >&2
    exit 1
  }
fi

TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
[[ -n "$TARGET_HOME" ]] || { echo "Cannot determine home for $TARGET_USER" >&2; exit 1; }

AVAILABLE_GB="$(df -Pk "$TARGET_HOME" | awk 'NR==2 {print int($4/1024/1024)}')"
MEM_GB="$(awk '/MemTotal/ {print int($2/1024/1024)}' /proc/meminfo)"
if (( AVAILABLE_GB < 25 )); then
  echo "[WARN] At least 25 GB of free disk space is recommended for the local model (${AVAILABLE_GB} GB available)." >&2
fi
if (( MEM_GB < 16 )); then
  echo "[WARN] At least 16 GB of system memory is recommended for the local model (${MEM_GB} GB detected); AI may be slow." >&2
fi

$SUDO env DEBIAN_FRONTEND=noninteractive apt-get update
$SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y curl socat

run_as_user() {
  if [[ $EUID -eq 0 ]]; then
    runuser -u "$TARGET_USER" -- env HOME="$TARGET_HOME" bash -lc "$1"
  else
    bash -lc "$1"
  fi
}

if [[ ! -x "$TARGET_HOME/.lmstudio/bin/lms" ]]; then
  echo "Installing LM Studio llmster for $TARGET_USER"
  run_as_user 'curl -fsSL https://lmstudio.ai/install.sh | bash'
fi

LMS="$TARGET_HOME/.lmstudio/bin/lms"
run_as_user "'$LMS' daemon up"
run_as_user "'$LMS' get $AI_MODEL"
run_as_user "'$LMS' load $AI_MODEL --yes"
run_as_user "'$LMS' server stop" || true
run_as_user "'$LMS' daemon down" || true

$SUDO tee /etc/systemd/system/lmstudio.service >/dev/null <<UNIT
[Unit]
Description=LM Studio llmster serving ${AI_MODEL} on localhost
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
User=${TARGET_USER}
Environment=HOME=${TARGET_HOME}
ExecStartPre=${LMS} daemon up
ExecStartPre=${LMS} load $AI_MODEL --yes
ExecStart=${LMS} server start --port 1234 --bind 127.0.0.1
ExecStop=${LMS} server stop
ExecStopPost=${LMS} daemon down

[Install]
WantedBy=multi-user.target
UNIT

if docker info >/dev/null 2>&1; then
  DOCKER=(docker)
else
  DOCKER=($SUDO docker)
fi
DOCKER_GATEWAY="$("${DOCKER[@]}" network inspect bridge --format '{{(index .IPAM.Config 0).Gateway}}')"
[[ -n "$DOCKER_GATEWAY" ]] || { echo "Could not determine the Docker bridge gateway" >&2; exit 1; }

$SUDO tee /etc/systemd/system/lmstudio-docker-proxy.service >/dev/null <<UNIT
[Unit]
Description=Docker-only proxy to the localhost LM Studio API
After=lmstudio.service docker.service
Requires=lmstudio.service docker.service

[Service]
Type=simple
ExecStart=/usr/bin/socat TCP-LISTEN:1235,bind=${DOCKER_GATEWAY},fork,reuseaddr TCP:127.0.0.1:1234
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

$SUDO systemctl daemon-reload
$SUDO systemctl enable --now lmstudio.service lmstudio-docker-proxy.service

for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:1234/v1/models | grep -Fq "$AI_MODEL"; then
    if ss -H -ltn "sport = :1235" | grep -q "$DOCKER_GATEWAY"; then
      echo "LM Studio and $AI_MODEL are ready. API exposure is limited to localhost and Docker gateway $DOCKER_GATEWAY."
      exit 0
    fi
  fi
  sleep 5
done

echo "LM Studio started, but readiness could not be confirmed." >&2
$SUDO journalctl -u lmstudio.service -u lmstudio-docker-proxy.service --no-pager -n 100 || true
exit 1
