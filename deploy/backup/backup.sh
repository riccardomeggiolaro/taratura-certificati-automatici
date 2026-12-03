#!/bin/sh
# Backup giornaliero: dump PostgreSQL (formato custom) + archivio allegati/PDF.
# Retention configurabile. Eseguito dal container "backup" (loop con sleep fino all'ora indicata).
set -eu
: "${BACKUP_HOUR:=2}" "${BACKUP_RETENTION_DAYS:=30}" "${BACKUP_DIR:=/backups}"

run_backup() {
  ts=$(date +%Y%m%d_%H%M%S)
  mkdir -p "$BACKUP_DIR/db" "$BACKUP_DIR/files"
  echo "[$(date -Iseconds)] backup database..."
  pg_dump -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" -Fc -Z 6 -f "$BACKUP_DIR/db/metrocal_$ts.dump.part"
  mv "$BACKUP_DIR/db/metrocal_$ts.dump.part" "$BACKUP_DIR/db/metrocal_$ts.dump"
  echo "[$(date -Iseconds)] backup allegati..."
  tar -czf "$BACKUP_DIR/files/storage_$ts.tar.gz" -C /data storage
  sha256sum "$BACKUP_DIR/db/metrocal_$ts.dump" "$BACKUP_DIR/files/storage_$ts.tar.gz" > "$BACKUP_DIR/SHA256_$ts.txt"
  find "$BACKUP_DIR" -type f -mtime +"$BACKUP_RETENTION_DAYS" -delete
  echo "[$(date -Iseconds)] backup completato: $ts"
}

if [ "${1:-}" = "now" ]; then run_backup; exit 0; fi

while true; do
  now=$(date +%s)
  next=$(date -d "today ${BACKUP_HOUR}:00" +%s)
  [ "$next" -le "$now" ] && next=$(date -d "tomorrow ${BACKUP_HOUR}:00" +%s)
  sleep $((next - now))
  run_backup || echo "[$(date -Iseconds)] BACKUP FALLITO" >&2
done
