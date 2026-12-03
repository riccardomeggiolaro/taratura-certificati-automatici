#!/bin/bash
# Eseguito da postgres:16 solo alla PRIMA inizializzazione del volume.
# Crea il ruolo applicativo a privilegi minimi; i privilegi sulle tabelle sono
# assegnati dalla migrazione Alembic 0002.
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '${DB_APP_USER}') THEN
    CREATE ROLE ${DB_APP_USER} LOGIN PASSWORD '${DB_APP_PASSWORD}';
  END IF;
END \$\$;
GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO ${DB_APP_USER};
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
ALTER DATABASE ${POSTGRES_DB} SET timezone TO 'Europe/Rome';
SQL
