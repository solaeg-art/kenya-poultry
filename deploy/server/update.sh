#!/usr/bin/env bash
# Update the hosted test copy to the newest version of the branch it was
# cloned from: fetch it, rebuild the app, update the database, restart.
# Run as root from the repository folder: bash deploy/server/update.sh
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
compose() { docker compose --project-directory "$HERE" "$@"; }
[ -e .env ] || { echo "Not set up yet: run bash deploy/server/setup.sh first."; exit 1; }

if [ "${SKIP_PULL:-}" != "1" ]; then
  git -C "$HERE/../.." pull --ff-only
fi
# The host's log settings (ADR-005); safe to repeat. SKIP_HOST=1 skips them.
[ "${SKIP_HOST:-}" = "1" ] || bash "$HERE/host/apply-host.sh" settings
[ "${SKIP_BUILD:-}" = "1" ] || compose build web
compose up -d --wait db
compose run --rm -T -e NAKURU_PROCESS=owner web python manage.py migrate --noinput
compose up -d web worker caddy
[ "${SKIP_HOST:-}" = "1" ] || bash "$HERE/host/apply-host.sh" cleanup
echo "Updated."
