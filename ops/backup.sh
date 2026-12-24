#!/bin/sh
# Use libpq settings (PGHOST, PGDATABASE, PGUSER and .pgpass) for the intended database.
set -eu
umask 077
: "${PGHOST:?Set PGHOST to the intended database host}"
: "${PGDATABASE:?Set PGDATABASE to the intended database name}"
: "${BACKUP_DIR:?Set BACKUP_DIR to a private backup folder}"
mkdir -p "$BACKUP_DIR"
archive="$BACKUP_DIR/recall-$(date -u +%Y%m%dT%H%M%SZ).dump"
pg_dump --no-owner --no-acl --format=custom --file="$archive.partial"
pg_restore --list "$archive.partial" >/dev/null
mv "$archive.partial" "$archive"
printf 'Completed %s\n' "$archive"
