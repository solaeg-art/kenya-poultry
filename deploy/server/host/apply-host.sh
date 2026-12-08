#!/usr/bin/env bash
# The host-level log settings of ADR-005 / CON-006, safe to run any number of
# times. setup.sh runs "settings" on a new copy; on a copy that is already
# set up, run the whole thing as root from the repository folder:
#
#     bash deploy/server/host/apply-host.sh
#
#   settings   install the journal limit, the daily timer, the text-log
#              rotation, the status folder; switch firewall logging off
#   cleanup    the one-time clean-up of what is already over the limit:
#              the journal, the address-bearing text logs, exited containers
#   (no word)  settings, then recreate the four services with the journald
#              log driver (compose.yaml), then cleanup
#
# It touches nothing outside those stores: no database, volume or backup.
# Test hook: NAKURU_HOST_ROOT puts every host path under a folder.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
SERVER="$(cd "$HERE/.." && pwd)"
R="${NAKURU_HOST_ROOT:-}"
LIB="$R/usr/local/lib/nakuru"
STATE="$R/var/lib/nakuru-host-state"
STATUS_DIR="$R/var/lib/nakuru-logs"
MODE="${1:-all}"
case "$MODE" in settings|cleanup|all) ;; *) echo "Use: apply-host.sh [settings|cleanup]"; exit 1 ;; esac
if [ -z "$R" ] && [ "$(id -u)" -ne 0 ]; then echo "Run this as root."; exit 1; fi
say() { printf '\n== %s\n' "$*"; }
compose() { docker compose --project-directory "$SERVER" "$@"; }

settings() {
  say "Installing the log settings (journal 5 days, daily timer, daily text-log rotation)"
  mkdir -p "$STATE" "$STATUS_DIR"
  chmod 755 "$STATUS_DIR"
  install -D -m 644 "$HERE/nakuru-logs.conf" "$R/etc/systemd/journald.conf.d/nakuru-logs.conf"
  install -D -m 755 "$HERE/log-age.sh" "$LIB/log-age.sh"
  install -D -m 755 "$HERE/clean_logs.py" "$LIB/clean_logs.py"
  install -D -m 644 "$HERE/nakuru-log-age.service" "$R/etc/systemd/system/nakuru-log-age.service"
  install -D -m 644 "$HERE/nakuru-log-age.timer" "$R/etc/systemd/system/nakuru-log-age.timer"

  # Each text log may be named in only one logrotate file. Point the other
  # files' entries for our four logs at a name that never exists (their own
  # copy is kept in the state folder for the reverse step).
  install -d -m 755 "$R/etc/logrotate.d" "$STATE/logrotate-original"
  # Files that name a log with other words on the line, several logs on a
  # line, quotes or line breaks are all handled; a wildcard that would still
  # match one of the four stops the step with a message, changing nothing.
  local others=()
  local f
  for f in "$R"/etc/logrotate.conf "$R"/etc/logrotate.d/*; do
    [ -f "$f" ] || continue
    [ "$(basename "$f")" = "nakuru-logs" ] && continue
    others+=("$f")
  done
  if [ "${#others[@]}" -gt 0 ]; then
    python3 "$HERE/clean_logs.py" unlist "${others[@]}" "$STATE/logrotate-original" || {
      echo "Stopped: another logrotate file names one of syslog, kern.log, ufw.log or messages in a way this step cannot rewrite. Tell the planning team lead which file (not its contents)."
      exit 1
    }
  fi
  install -D -m 644 "$HERE/nakuru-logs.logrotate" "$R/etc/logrotate.d/nakuru-logs"
  # The su line names the group that owns /var/log on Ubuntu. Left out when the
  # host has no getent or no syslog group, since logrotate would reject the file.
  if ! getent group syslog >/dev/null 2>&1; then
    stripped="$(mktemp)"
    sed '/^[[:space:]]*su root syslog[[:space:]]*$/d' "$HERE/nakuru-logs.logrotate" > "$stripped"
    install -D -m 644 "$stripped" "$R/etc/logrotate.d/nakuru-logs"
    rm -f "$stripped"
  fi

  # Firewall logging off; remember the earlier setting once, for the reverse step.
  if command -v ufw >/dev/null 2>&1; then
    if [ ! -e "$STATE/ufw-logging-before" ]; then
      ufw status verbose 2>/dev/null | sed -n 's/^Logging: *//p' | head -n 1 > "$STATE/ufw-logging-before" || true
    fi
    ufw logging off >/dev/null
  fi

  systemctl daemon-reload
  systemctl enable --now nakuru-log-age.timer >/dev/null 2>&1
  systemctl restart systemd-journald
  echo "Log settings installed."
}

recreate() {
  say "Recreating the four services with the journald log driver"
  ( cd "$SERVER" && compose up -d --wait db && compose up -d web worker caddy )
}

cleanup() {
  say "Removing what the address-bearing logs kept beyond the limit"
  python3 "$LIB/clean_logs.py" --root "${R:-/}" clean
  NAKURU_STATUS_DIR="$STATUS_DIR" NAKURU_HOST_ROOT="$R" "$LIB/log-age.sh"
  echo "Clean-up done. Check it with: bash deploy/server/host/check-logs.sh"
}

case "$MODE" in
  settings) settings ;;
  cleanup) cleanup ;;
  all) settings; recreate; cleanup ;;
esac
