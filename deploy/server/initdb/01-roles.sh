#!/bin/bash
# Runs once, when the database volume is first created: the same roles as on
# komy's PC and in the GitHub build (ADR-004, TB6), each with its own password
# from setup.sh. The web process gets the app role only; the worker may also
# take the retention role.
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v owner_pw="$NAKURU_DB_OWNER_PASSWORD" -v web_pw="$NAKURU_DB_WEB_PASSWORD" \
  -v worker_pw="$NAKURU_DB_WORKER_PASSWORD" -v ledger_owner_pw="$NAKURU_LEDGER_OWNER_PASSWORD" \
  -v ledger_app_pw="$NAKURU_LEDGER_APP_PASSWORD" <<'SQL'
CREATE ROLE nakuru_app NOLOGIN;
CREATE ROLE nakuru_retention NOLOGIN;
CREATE ROLE nakuru_owner LOGIN CREATEDB PASSWORD :'owner_pw' IN ROLE nakuru_app, nakuru_retention;
GRANT nakuru_app, nakuru_retention TO nakuru_owner;
CREATE ROLE nakuru_web LOGIN PASSWORD :'web_pw' IN ROLE nakuru_app;
CREATE ROLE nakuru_worker LOGIN PASSWORD :'worker_pw' IN ROLE nakuru_app, nakuru_retention;
CREATE ROLE nakuru_ledger_owner LOGIN CREATEDB PASSWORD :'ledger_owner_pw';
CREATE ROLE nakuru_ledger_app LOGIN PASSWORD :'ledger_app_pw';
GRANT nakuru_ledger_app TO nakuru_ledger_owner;
CREATE DATABASE nakuru OWNER nakuru_owner;
CREATE DATABASE nakuru_ledger OWNER nakuru_ledger_owner;
CREATE DATABASE nakuru_ledger_copy OWNER nakuru_ledger_owner;
SQL
