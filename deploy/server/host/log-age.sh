#!/usr/bin/env bash
# The daily run (ADR-005, CON-006), started by nakuru-log-age.timer:
#   1. rotate the journal (so quiet copies close their active file),
#   2. vacuum journal entries older than 5 days,
#   3. delete rotated text-log copies that hold lines over 5 days old,
#   4. write the status file: the age of the oldest remaining journal entry
#      and the time of this run. The app's daily job reads it.
# Prints no log line. Test hooks: NAKURU_STATUS_DIR, NAKURU_NOW_EPOCH,
# NAKURU_HOST_ROOT.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
STATUS_DIR="${NAKURU_STATUS_DIR:-/var/lib/nakuru-logs}"
NOW="${NAKURU_NOW_EPOCH:-$(date +%s)}"

journalctl --rotate
journalctl --vacuum-time=5d >/dev/null

NAKURU_NOW="$(date -u -d "@$NOW" +%Y-%m-%dT%H:%M:%S+00:00)" \
  python3 "$HERE/clean_logs.py" --root "${NAKURU_HOST_ROOT:-/}" trim >/dev/null

first="$( { journalctl -q --no-pager -o short-unix | head -n 1; } 2>/dev/null || true)"
first="${first%%.*}"
first="${first%% *}"
age=0
if [[ "$first" =~ ^[0-9]+$ ]] && [ "$first" -le "$NOW" ]; then age=$((NOW - first)); fi

mkdir -p "$STATUS_DIR"
tmp="$(mktemp "$STATUS_DIR/.status.XXXXXX")"
printf 'oldest_entry_age_seconds=%s\nrun_at=%s\n' "$age" "$(date -u -d "@$NOW" +%Y-%m-%dT%H:%M:%SZ)" > "$tmp"
chmod 644 "$tmp"
mv "$tmp" "$STATUS_DIR/status"
