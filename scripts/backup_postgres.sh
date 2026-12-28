#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ -z "${PORCH_DATABASE_URL:-}" ]]; then
  echo "Set PORCH_DATABASE_URL to the PostgreSQL SQLAlchemy URL" >&2
  exit 1
fi
command -v pg_dump >/dev/null 2>&1 || { echo "pg_dump is required" >&2; exit 1; }
# pg_dump accepts postgresql://, not SQLAlchemy's postgresql+psycopg:// scheme.
database_url="$(printf '%s' "$PORCH_DATABASE_URL" | sed 's#^postgresql+psycopg://#postgresql://#')"
case "$database_url" in
  postgresql://*) ;;
  *) echo "PORCH_DATABASE_URL must use a PostgreSQL URL" >&2; exit 1 ;;
esac
mkdir -p backups
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
output="backups/porch-${stamp}.dump"
pg_dump --format=custom --no-owner --no-acl --file="$output" "$database_url"
chmod 600 "$output"
printf '%s\n' "$output"
