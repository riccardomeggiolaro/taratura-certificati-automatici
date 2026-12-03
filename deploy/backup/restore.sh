#!/bin/sh
# Ripristino: docker compose run --rm backup /restore.sh /backups/db/metrocal_YYYYMMDD_HHMMSS.dump
# ATTENZIONE: sovrascrive il database corrente. Fermare api e scheduler prima di eseguirlo.
set -eu
[ -f "${1:-}" ] || { echo "Uso: restore.sh <file.dump>"; exit 1; }
pg_restore -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" --clean --if-exists --no-owner --exit-on-error "$1"
echo "Ripristino completato. Ripristinare anche l'archivio allegati corrispondente in /data/storage."
