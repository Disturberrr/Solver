#!/usr/bin/env bash
# Копия базы в deploy/backups, хранятся последние 14.
set -euo pipefail
cd "$(dirname "$0")"
umask 077
mkdir -p backups
file="backups/solver-$(date +%F-%H%M).sql.gz"
docker compose exec -T db pg_dump -U solver solver | gzip > "$file.part"
mv "$file.part" "$file"
ls -1t backups/solver-*.sql.gz | tail -n +15 | xargs -r rm --
echo "$file"
