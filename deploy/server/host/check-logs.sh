#!/usr/bin/env bash
# The one-command check (ADR-005): prints how old the oldest log entry is,
# when the daily run last ran, the log driver of each container, the
# firewall logging state and the last 10 runs of the daily log-age job, in
# plain words. Prints no secret, no address and no log line. Run on the
# server from the repository folder:
#
#     bash deploy/server/host/check-logs.sh
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SERVER="$(cd "$HERE/.." && pwd)"
STATUS_FILE="${NAKURU_STATUS_DIR:-/var/lib/nakuru-logs}/status"
NOW="${NAKURU_NOW_EPOCH:-$(date +%s)}"
human() { local s=$1; [ "$s" -lt 0 ] && s=0; echo "$((s / 86400)) days $((s % 86400 / 3600)) hours"; }

first="$( { journalctl -q --no-pager -o short-unix | head -n 1; } 2>/dev/null || true)"
first="${first%%.*}"; first="${first%% *}"
if [[ "$first" =~ ^[0-9]+$ ]] && [ "$first" -le "$NOW" ]; then
  echo "Journal: the oldest entry is $(human $((NOW - first))) old."
else
  echo "Journal: no entries found."
fi
NAKURU_NOW="$(date -u -d "@$NOW" +%Y-%m-%dT%H:%M:%S+00:00)" python3 "$HERE/clean_logs.py" report

if [ -r "$STATUS_FILE" ]; then
  run_at="$(sed -n 's/^run_at=//p' "$STATUS_FILE" | head -n 1)"
  run_epoch="$(date -u -d "$run_at" +%s 2>/dev/null || true)"
  if [[ "$run_epoch" =~ ^[0-9]+$ ]]; then
    echo "Daily run: last ran $(human $((NOW - run_epoch))) ago."
  else
    echo "Daily run: the status file cannot be read."
  fi
else
  echo "Daily run: no status file yet (the daily run has not happened)."
fi

echo "Log driver of each container:"
for svc in db web worker caddy; do
  id="$(cd "$SERVER" && docker compose --project-directory "$SERVER" ps -q "$svc" 2>/dev/null | head -n 1)"
  if [ -n "$id" ]; then
    echo "  $svc: $(docker inspect -f '{{.HostConfig.LogConfig.Type}}' "$id" 2>/dev/null)"
  else
    echo "  $svc: not running"
  fi
done

fw="$(ufw status verbose 2>/dev/null | sed -n 's/^Logging: *//p' | head -n 1)"
echo "Firewall logging: ${fw:-unknown}"

echo "Last 10 runs of the daily log-age job:"
( cd "$SERVER" && docker compose --project-directory "$SERVER" exec -T worker python manage.py shell \
    -c "from apps.content.logage import recent_runs_text; print(recent_runs_text())" 2>/dev/null ) \
  || echo "  (could not read the job's records: is the worker running, and was the app rebuilt by update.sh?)"
