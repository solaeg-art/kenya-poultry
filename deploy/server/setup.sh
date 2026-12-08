#!/usr/bin/env bash
# One-time setup of a hosted test copy on one rented Ubuntu server
# (a DigitalOcean Droplet, a Hostinger VPS or similar). Made-up data only
# (ADR-003). Run as root from the repository folder:
#
#     bash deploy/server/setup.sh
#
# It asks for the web address, komy's made-up test number and a test-phones
# password, creates every other password and key itself (random, on this
# server only), then starts the database, the website, the worker and the
# HTTPS front door. Nothing secret is printed, except komy's authenticator
# link, once. See docs/runbooks/hosted-staging.md.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
compose() { docker compose --project-directory "$HERE" "$@"; }
say() { printf '\n== %s\n' "$*"; }

if [ -e .env ] || [ -e app.env ]; then
  echo "This server is already set up (deploy/server/.env exists). To update it, run: bash deploy/server/update.sh"
  exit 1
fi
if [ "$(id -u)" -ne 0 ] && [ "${SKIP_SYSTEM:-}" != "1" ]; then
  echo "Run this as root (on a Droplet, the console logs you in as root)."
  exit 1
fi

# ---------------------------------------------------------------- questions
DOMAIN="${DOMAIN:-}"
while ! [[ "$DOMAIN" =~ ^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$ ]]; do
  [ -n "$DOMAIN" ] && echo "That is not a web address like test.example.org. Try again."
  read -rp "Web address for the test copy (for example test.example.org): " DOMAIN
  DOMAIN="$(printf '%s' "$DOMAIN" | tr 'A-Z' 'a-z' | tr -d ' ')"
done
KOMY_PHONE="${KOMY_PHONE:-}"
while ! [[ "$KOMY_PHONE" =~ ^\+254[17][0-9]{8}$ ]]; do
  [ -n "$KOMY_PHONE" ] && echo "Use a made-up Kenyan number in the form +2547XXXXXXXX."
  read -rp "komy's made-up test phone number (for example +254799200000): " KOMY_PHONE
done
TEST_PHONES_PASSWORD="${TEST_PHONES_PASSWORD:-}"
while [ "${#TEST_PHONES_PASSWORD}" -lt 16 ] || [[ "$TEST_PHONES_PASSWORD" =~ [[:space:]\'\"\$\\\`#] ]]; do
  [ -n "$TEST_PHONES_PASSWORD" ] && echo "Use at least 16 characters, with no spaces and none of: ' \" \$ \\ \` #"
  read -rsp "Choose a test-phones password (at least 16 characters): " TEST_PHONES_PASSWORD; echo
  read -rsp "Type it again: " again; echo
  [ "$TEST_PHONES_PASSWORD" = "$again" ] || { echo "The two did not match."; TEST_PHONES_PASSWORD=""; }
done

# ---------------------------------------------------------------- the server
if [ "${SKIP_SYSTEM:-}" != "1" ]; then
  say "Installing Docker, the firewall and automatic security updates (if missing)"
  export DEBIAN_FRONTEND=noninteractive
  if ! docker compose version >/dev/null 2>&1; then
    apt-get update -q && apt-get install -yq docker.io docker-compose-v2
  fi
  apt-get install -yq ufw unattended-upgrades qrencode >/dev/null
  ufw allow OpenSSH >/dev/null && ufw allow 80/tcp >/dev/null && ufw allow 443/tcp >/dev/null
  ufw --force enable >/dev/null
  say "Setting the log limits (journal 5 days, firewall logging off, daily text-log rotation)"
  bash "$HERE/host/apply-host.sh" settings
  if [ "$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)" -lt 2000 ] && ! swapon --show | grep -q .; then
    say "Adding 2 GB of swap (this server has less than 2 GB of memory)"
    fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
  fi
fi

# ---------------------------------------------------------------- secrets
say "Creating passwords and keys (stored only on this server)"
rand() { openssl rand -hex "${1:-32}"; }
umask 077
POSTGRES_PASSWORD="$(rand)"; OWNER_PW="$(rand)"; WEB_PW="$(rand)"; WORKER_PW="$(rand)"
LEDGER_OWNER_PW="$(rand)"; LEDGER_APP_PW="$(rand)"
cat > .env <<EOF
# Written by setup.sh. Secret: never copy this file anywhere.
SITE_ADDRESS=${SITE_ADDRESS_OVERRIDE:-$DOMAIN}
POSTGRES_PASSWORD=$POSTGRES_PASSWORD
NAKURU_DB_OWNER_PASSWORD=$OWNER_PW
NAKURU_DB_WEB_PASSWORD=$WEB_PW
NAKURU_DB_WORKER_PASSWORD=$WORKER_PW
NAKURU_LEDGER_OWNER_PASSWORD=$LEDGER_OWNER_PW
NAKURU_LEDGER_APP_PASSWORD=$LEDGER_APP_PW
EOF
cat > app.env <<EOF
# Written by setup.sh. Secret: never copy this file anywhere.
DJANGO_SETTINGS_MODULE=config.settings.hosted_staging
NAKURU_ALLOWED_HOSTS=$DOMAIN
NAKURU_SECRET_KEY=$(rand 40)
NAKURU_TEST_PHONES_PASSWORD=$TEST_PHONES_PASSWORD
NAKURU_PHONE_LOOKUP_KEY=$(rand)
NAKURU_SMS_WEBHOOK_TOKEN=$(rand)
NAKURU_UPTIME_TOKEN=$(rand)
NAKURU_DB_HOST=db
NAKURU_DB_PORT=5432
NAKURU_DB_NAME=nakuru
NAKURU_DB_OWNER_USER=nakuru_owner
NAKURU_DB_OWNER_PASSWORD=$OWNER_PW
NAKURU_DB_WEB_USER=nakuru_web
NAKURU_DB_WEB_PASSWORD=$WEB_PW
NAKURU_DB_WORKER_USER=nakuru_worker
NAKURU_DB_WORKER_PASSWORD=$WORKER_PW
NAKURU_LEDGER_OWNER_USER=nakuru_ledger_owner
NAKURU_LEDGER_OWNER_PASSWORD=$LEDGER_OWNER_PW
NAKURU_LEDGER_APP_USER=nakuru_ledger_app
NAKURU_LEDGER_APP_PASSWORD=$LEDGER_APP_PW
NAKURU_ENV_FILE=/nonexistent
EOF
umask 022

# ---------------------------------------------------------------- start
say "Building the app and starting the database (a few minutes the first time)"
[ "${SKIP_BUILD:-}" = "1" ] || compose build web
compose up -d --wait db

say "Preparing the database"
owner() { compose run --rm -T -e NAKURU_PROCESS=owner web python manage.py "$@"; }
owner migrate --noinput
owner ledger_install
owner createcachetable
LINK="$(owner create_komy --phone "$KOMY_PHONE" | grep '^otpauth://')"

say "Starting the website, the worker and the HTTPS front door"
compose up -d web worker caddy

say "komy's authenticator: add this to the authenticator app on komy's phone NOW. It is shown only once."
echo "$LINK"
if command -v qrencode >/dev/null; then qrencode -t ANSIUTF8 "$LINK"; fi

cat <<EOF

Done. Next:
  1. Make sure your domain's A record points at this server's IP address.
  2. Open https://$DOMAIN/signin/ and enter komy's test number.
  3. Read the code at https://$DOMAIN/test-phones/ (the test-phones password).
  4. komy also needs the authenticator code from the app.
To update later: bash deploy/server/update.sh
EOF
