#!/bin/bash
# Creates separate databases and users for Airflow and Metabase inside the
# single PostgreSQL container. Passwords come from environment variables
# and are never printed to logs.
set -euo pipefail

echo "Creating Airflow and Metabase roles and databases..."

psql -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  -v airflow_db="$AIRFLOW_DB_NAME" \
  -v airflow_user="$AIRFLOW_DB_USER" \
  -v airflow_pass="$AIRFLOW_DB_PASSWORD" \
  -v metabase_db="$METABASE_DB_NAME" \
  -v metabase_user="$METABASE_DB_USER" \
  -v metabase_pass="$METABASE_DB_PASSWORD" <<'EOSQL'
SELECT format('CREATE ROLE %I WITH LOGIN PASSWORD %L', :'airflow_user', :'airflow_pass')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'airflow_user')\gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'airflow_db', :'airflow_user')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'airflow_db')\gexec

SELECT format('CREATE ROLE %I WITH LOGIN PASSWORD %L', :'metabase_user', :'metabase_pass')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'metabase_user')\gexec

SELECT format('CREATE DATABASE %I OWNER %I', :'metabase_db', :'metabase_user')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'metabase_db')\gexec
EOSQL

echo "Airflow and Metabase databases are ready."
