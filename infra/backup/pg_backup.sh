#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
TIMESTAMP="$(date -u +%Y%m%d_%H%M%S)"
DB_HOST="${POSTGRES_HOST:-postgres}"
DB_PORT="${POSTGRES_PORT:-5432}"
DB_NAME="${POSTGRES_DB:-school_ai}"
DB_USER="${POSTGRES_USER:-school_ai}"

mkdir -p "${BACKUP_DIR}"
RAW_DUMP="${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.sql.gz"

echo "[$(date -u +%FT%TZ)] Starting PostgreSQL backup for ${DB_NAME}@${DB_HOST}..."
PGPASSWORD="${PGPASSWORD:-${POSTGRES_PASSWORD:-}}" pg_dump \
  -h "${DB_HOST}" \
  -p "${DB_PORT}" \
  -U "${DB_USER}" \
  -d "${DB_NAME}" \
  --no-owner \
  --no-acl | gzip -9 > "${RAW_DUMP}"

FINAL_FILE="${RAW_DUMP}"
if [ -n "${BACKUP_ENCRYPTION_KEY:-}" ]; then
  if command -v openssl >/dev/null 2>&1; then
    ENC_FILE="${RAW_DUMP}.enc"
    openssl enc -aes-256-cbc -pbkdf2 -salt -pass env:BACKUP_ENCRYPTION_KEY -in "${RAW_DUMP}" -out "${ENC_FILE}"
    rm -f "${RAW_DUMP}"
    FINAL_FILE="${ENC_FILE}"
    echo "[$(date -u +%FT%TZ)] Encrypted backup -> ${FINAL_FILE}"
  else
    echo "[WARN] BACKUP_ENCRYPTION_KEY set but openssl not installed; keeping gzip archive."
  fi
fi

# Upload to Cloudflare R2 if configured (supports rclone remote 'r2:' or aws CLI S3 endpoint)
if [ -n "${R2_BUCKET:-}" ] && [ -n "${R2_ENDPOINT:-}" ]; then
  if command -v aws >/dev/null 2>&1; then
    AWS_ACCESS_KEY_ID="${R2_ACCESS_KEY_ID:-}" \
    AWS_SECRET_ACCESS_KEY="${R2_SECRET_ACCESS_KEY:-}" \
    aws s3 cp "${FINAL_FILE}" "s3://${R2_BUCKET}/postgres/$(basename "${FINAL_FILE}")" --endpoint-url "${R2_ENDPOINT}"
    echo "[$(date -u +%FT%TZ)] Uploaded to Cloudflare R2 via awscli."
  elif command -v rclone >/dev/null 2>&1; then
    rclone copyto "${FINAL_FILE}" "r2:${R2_BUCKET}/postgres/$(basename "${FINAL_FILE}")"
    echo "[$(date -u +%FT%TZ)] Uploaded to Cloudflare R2 via rclone."
  else
    echo "[INFO] R2 configured; install awscli or rclone on host to sync ${FINAL_FILE} offsite."
  fi
fi

# Cleanup backups older than retention window
find "${BACKUP_DIR}" -type f -name "${DB_NAME}_*" -mtime "+${RETENTION_DAYS}" -delete
echo "[$(date -u +%FT%TZ)] Backup complete: ${FINAL_FILE}"
