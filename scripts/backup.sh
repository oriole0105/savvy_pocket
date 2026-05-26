#!/usr/bin/env bash
set -euo pipefail

DB_PATH="${SAVVY_DB_PATH:-$HOME/.hermes/savvy_pocket.db}"
BACKUP_DIR="${SAVVY_BACKUP_DIR:-$HOME/.hermes/backups}"
RETENTION_DAYS="${SAVVY_BACKUP_RETENTION_DAYS:-30}"

mkdir -p "$BACKUP_DIR"

stamp="$(date +%Y%m%d)"
sqlite3 "$DB_PATH" ".backup '$BACKUP_DIR/savvy_$stamp.db'"
find "$BACKUP_DIR" -name 'savvy_*.db' -mtime +"$RETENTION_DAYS" -delete
