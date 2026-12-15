#!/usr/bin/env bash
# Restore a database dump:  ./scripts/restore.sh backups/db-YYYYmmdd-HHMMSS.dump
# Media: rclone sync offsite:<bucket> r2:<bucket>
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a
DUMP=${1:?usage: restore.sh <dump file>}
docker compose stop web
docker compose exec -T db pg_restore -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists --no-owner < "${DUMP}"
docker compose start web
