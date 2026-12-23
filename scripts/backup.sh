#!/usr/bin/env bash
set -euo pipefail

# Dumps the "postgres" service's database to a timestamped, gzipped file
# and deletes backups older than RETENTION_DAYS. Meant to run via cron on
# the VPS host (not inside any container).

cd "$(dirname "$0")/.."

BACKUP_DIR="./backups"
RETENTION_DAYS=7
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

mkdir -p "$BACKUP_DIR"

set -a
source .env
set +a

docker compose exec -T postgres pg_dump -U "$DB_USER" "$DB_NAME" \
    | gzip > "$BACKUP_DIR/${DB_NAME}_${TIMESTAMP}.sql.gz"

find "$BACKUP_DIR" -name "*.sql.gz" -mtime "+$RETENTION_DAYS" -delete
