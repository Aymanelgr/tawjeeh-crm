#!/usr/bin/env bash
set -Eeuo pipefail

create_database_and_user() {
  local database="$1"
  local username="$2"
  local password="$3"

  echo "Creating PostgreSQL role '${username}' and database '${database}' when absent"
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    --set=username="$username" --set=password="$password" --set=database="$database" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'username', :'password')
WHERE NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = :'username')\gexec

SELECT format('CREATE DATABASE %I OWNER %I ENCODING ''UTF8''', :'database', :'username')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'database')\gexec

SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'database')\gexec
SELECT format('GRANT ALL PRIVILEGES ON DATABASE %I TO %I', :'database', :'username')\gexec
SQL
}

create_database_and_user "$CRM_DB_NAME" "$CRM_DB_USER" "$CRM_DB_PASSWORD"
create_database_and_user "$KEYCLOAK_DB_NAME" "$KEYCLOAK_DB_USER" "$KEYCLOAK_DB_PASSWORD"
