#!/usr/bin/env bash
# Database + media backup.
#   ./scripts/backup.sh            # pg_dump -> ./backups/, then rclone sync R2 -> remote
# Cron example (03:15 daily):
#   15 3 * * * cd /opt/wagtail && ./scripts/backup.sh >> /var/log/wagtail-backup.log 2>&1
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a

STAMP=$(date +%Y%m%d-%H%M%S)
KEEP_DAYS=${BACKUP_KEEP_DAYS:-14}
mkdir -p backups

echo "[$(date -Is)] pg_dump ${POSTGRES_DB}"
docker compose exec -T db pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --format=custom --no-owner \
  > "backups/db-${STAMP}.dump"
find backups -name 'db-*.dump' -mtime +"${KEEP_DAYS}" -delete

# Media: copy the R2 bucket to another location (other provider / other account).
# Requires an rclone config with remotes "r2" and "offsite" (see scripts/rclone.conf.example).
if command -v rclone >/dev/null 2>&1 && [ -n "${R2_BUCKET_NAME:-}" ]; then
  echo "[$(date -Is)] rclone sync r2:${R2_BUCKET_NAME} -> offsite:${BACKUP_MEDIA_TARGET:-wagtail-media-backup}"
  rclone sync "r2:${R2_BUCKET_NAME}" "offsite:${BACKUP_MEDIA_TARGET:-wagtail-media-backup}" \
    --fast-list --transfers 8 --checkers 16
fi
echo "[$(date -Is)] done"
