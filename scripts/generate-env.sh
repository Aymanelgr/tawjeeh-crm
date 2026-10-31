#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT_DIR/.env"
EXAMPLE_FILE="$ROOT_DIR/.env.example"
PUBLIC_URL_VALUE="${1:-}"

[[ -f "$EXAMPLE_FILE" ]] || { echo "Missing $EXAMPLE_FILE" >&2; exit 1; }

if [[ -z "$PUBLIC_URL_VALUE" ]]; then
  if [[ -f "$ENV_FILE" ]]; then
    PUBLIC_URL_VALUE="$(awk -F= '$1=="PUBLIC_URL" {print substr($0,index($0,"=")+1); exit}' "$ENV_FILE")"
  fi
  if [[ -z "$PUBLIC_URL_VALUE" ]]; then
    SERVER_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
    SERVER_IP="${SERVER_IP:-127.0.0.1}"
    PUBLIC_URL_VALUE="http://${SERVER_IP}:3000"
  fi
fi

python3 - "$EXAMPLE_FILE" "$ENV_FILE" "$PUBLIC_URL_VALUE" <<'PY'
from pathlib import Path
from urllib.parse import urlparse
import os
import secrets
import shutil
import sys
import time

example_path = Path(sys.argv[1])
env_path = Path(sys.argv[2])
public_url = sys.argv[3].rstrip("/")
parsed = urlparse(public_url)
if (
    parsed.scheme not in {"http", "https"}
    or not parsed.netloc
    or parsed.username
    or parsed.password
    or parsed.query
    or parsed.fragment
    or parsed.path not in {"", "/"}
):
    raise SystemExit(
        "PUBLIC_URL must be an origin such as http://192.168.1.50:3000, "
        "without credentials, a path, query string, or fragment"
    )

example_lines = example_path.read_text(encoding="utf-8").splitlines()
existing: dict[str, str] = {}
if env_path.exists():
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        if raw and not raw.lstrip().startswith("#") and "=" in raw:
            key, value = raw.split("=", 1)
            existing[key] = value
    backup = env_path.with_name(f".env.backup-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(env_path, backup)
    print(f"Backed up existing environment to {backup}")

output: list[str] = []
for line in example_lines:
    if not line or line.lstrip().startswith("#") or "=" not in line:
        output.append(line)
        continue
    key, default = line.split("=", 1)
    if key == "PUBLIC_URL":
        value = public_url
    elif key in {"AI_ENABLED", "LM_STUDIO_BASE_URL", "AI_MODEL"} and os.environ.get(key, "").strip():
        value = os.environ[key].strip()
    elif key in existing and existing[key] and existing[key] != "CHANGE_ME":
        value = existing[key]
    elif default == "CHANGE_ME":
        value = secrets.token_urlsafe(24 if "PASSWORD" in key else 48)
    else:
        value = default
    if "\n" in value or "\r" in value:
        raise SystemExit(f"Invalid newline in value for {key}")
    output.append(f"{key}={value}")

env_path.write_text("\n".join(output) + "\n", encoding="utf-8")
PY
chmod 600 "$ENV_FILE"
echo "Environment ready: $ENV_FILE (PUBLIC_URL=$PUBLIC_URL_VALUE)"
