#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

failures=0
ok() { printf '[OK] %s\n' "$*"; }
fail() { printf '[FAIL] %s\n' "$*" >&2; failures=$((failures + 1)); }

required=(
  VERSION README.md LICENSE docker-compose.yml .env.example Makefile
  backend/Dockerfile backend/requirements.txt backend/requirements-dev.txt backend/alembic.ini
  backend/app/models/__init__.py
  frontend/Dockerfile frontend/package.json frontend/nginx.conf
  infra/postgres/init-multiple-databases.sh infra/keycloak/configure.py
  scripts/backup.sh scripts/compose.sh scripts/demo-data.sh scripts/diagnose.sh scripts/generate-env.sh
  scripts/install-lmstudio.sh scripts/install.sh scripts/logs.sh scripts/platform-test.sh scripts/preflight.sh
  scripts/repair-docker.sh scripts/restore.sh scripts/smoke-test.sh scripts/status.sh scripts/test.sh
  scripts/uninstall.sh scripts/update.sh scripts/validate-source.sh scripts/wait-for.sh
  scripts/lib/common.sh scripts/lib/docker-daemon.sh frontend/docker-entrypoint.d/40-runtime-config.sh
)
for path in "${required[@]}"; do
  [[ -e "$path" ]] && ok "Required path: $path" || fail "Missing required path: $path"
done

if find scripts infra -type f -name '*.sh' -print0 | xargs -0 -r -n1 bash -n; then
  ok "Shell syntax"
else
  fail "Shell syntax errors detected"
fi

if python3 -m compileall -q backend/app backend/alembic backend/tests infra/keycloak; then
  ok "Python syntax"
else
  fail "Python syntax errors detected"
fi

if python3 - <<'PY'
from pathlib import Path
import json, re, sys
version = Path('VERSION').read_text().strip()
if not re.fullmatch(r'\d+\.\d+\.\d+', version):
    raise SystemExit(f'Invalid semantic version: {version!r}')
package = json.loads(Path('frontend/package.json').read_text())
if package.get('version') != version:
    raise SystemExit(f'frontend version {package.get("version")} != VERSION {version}')
main = Path('backend/app/main.py').read_text()
if f'APP_VERSION = "{version}"' not in main:
    raise SystemExit('FastAPI APP_VERSION does not match VERSION')
compose = Path('docker-compose.yml').read_text()
env_keys = {
    line.split('=',1)[0] for line in Path('.env.example').read_text().splitlines()
    if line and not line.startswith('#') and '=' in line
}
refs = set(re.findall(r'\$\{([A-Z][A-Z0-9_]*)(?::-[^}]*)?\}', compose))
missing = sorted(refs - env_keys)
if missing:
    raise SystemExit(f'Compose variables missing from .env.example: {missing}')
for path in Path('frontend/src').rglob('*'):
    if path.suffix in {'.js','.jsx'}:
        text=path.read_text(encoding='utf-8')
        if '\x00' in text:
            raise SystemExit(f'NUL byte in {path}')
print(f'Validated version {version}, package JSON, and {len(refs)} Compose variables')
PY
then
  ok "Version, JSON, and environment consistency"
else
  fail "Source consistency validation"
fi

if grep -RInE --exclude='.env.example' --exclude='SOURCE_MANIFEST.sha256' --exclude-dir='.git' --exclude-dir='.ruff_cache' --exclude-dir='node_modules' \
  '(BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16})' . >/tmp/tawjeeh-secret-scan.txt 2>/dev/null; then
  cat /tmp/tawjeeh-secret-scan.txt >&2
  fail "Possible committed secret detected"
else
  ok "Basic committed-secret scan"
fi
rm -f /tmp/tawjeeh-secret-scan.txt

for script in scripts/*.sh infra/postgres/*.sh frontend/docker-entrypoint.d/*.sh; do
  if [[ ! -x "$script" ]]; then
    chmod +x "$script" 2>/dev/null && ok "Fixed permissions: $script" || true
  fi
  [[ -x "$script" ]] || fail "Script is not executable: $script"
done

if (( failures > 0 )); then
  echo "Source validation failed with $failures issue(s)." >&2
  exit 1
fi
echo "Source validation passed."
