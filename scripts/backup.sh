#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"
require_env_file
STAMP="$(date +%Y%m%d-%H%M%S)"
DEST="${1:-$ROOT_DIR/backups/$STAMP}"
mkdir -p "$DEST"

echo "Backing up CRM database"
compose exec -T postgres pg_dump -U "$POSTGRES_ADMIN_USER" -Fc "$CRM_DB_NAME" > "$DEST/crm.dump"
echo "Backing up Keycloak database"
compose exec -T postgres pg_dump -U "$POSTGRES_ADMIN_USER" -Fc "$KEYCLOAK_DB_NAME" > "$DEST/keycloak.dump"
echo "Backing up uploaded media"
compose run --rm --no-deps backend tar -C /data/uploads -czf - . > "$DEST/uploads.tar.gz"
cp .env "$DEST/env.snapshot"
(cd "$DEST" && sha256sum crm.dump keycloak.dump uploads.tar.gz env.snapshot > SHA256SUMS)
chmod -R go-rwx "$DEST"
echo "Backup completed: $DEST"
