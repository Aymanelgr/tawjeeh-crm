#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
BACKUP_DIR="${1:?Usage: restore.sh BACKUP_DIRECTORY}"
cd "$ROOT_DIR"
require_env_file

[[ -d "$BACKUP_DIR" ]] || { echo "Backup directory does not exist: $BACKUP_DIR" >&2; exit 1; }
[[ -f "$BACKUP_DIR/crm.dump" && -f "$BACKUP_DIR/keycloak.dump" ]] || {
  echo "Invalid backup directory: database dumps are missing" >&2
  exit 1
}
if [[ -f "$BACKUP_DIR/SHA256SUMS" ]]; then
  (cd "$BACKUP_DIR" && sha256sum --check SHA256SUMS)
else
  echo "Warning: SHA256SUMS is absent; archive integrity cannot be verified." >&2
fi

read -r -p "This replaces the CRM and Keycloak databases. Type RESTORE to continue: " confirmation
[[ "$confirmation" == "RESTORE" ]] || { echo "Restore cancelled"; exit 1; }

compose stop backend worker keycloak keycloak-config
cat "$BACKUP_DIR/crm.dump" | compose exec -T postgres \
  pg_restore -U "$POSTGRES_ADMIN_USER" -d "$CRM_DB_NAME" \
  --clean --if-exists --no-owner --role="$CRM_DB_USER"
cat "$BACKUP_DIR/keycloak.dump" | compose exec -T postgres \
  pg_restore -U "$POSTGRES_ADMIN_USER" -d "$KEYCLOAK_DB_NAME" \
  --clean --if-exists --no-owner --role="$KEYCLOAK_DB_USER"

if [[ -f "$BACKUP_DIR/uploads.tar.gz" ]]; then
  compose run --rm --no-deps -T backend sh -c 'rm -rf /data/uploads/*'
  cat "$BACKUP_DIR/uploads.tar.gz" | compose run --rm --no-deps -T backend tar -C /data/uploads -xzf -
fi

compose up -d
./scripts/wait-for.sh "${PUBLIC_URL}/api/v1/health/ready" 240
./scripts/smoke-test.sh
echo "Restore completed successfully"
