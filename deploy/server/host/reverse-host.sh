#!/usr/bin/env bash
# Undo apply-host.sh settings (ADR-005 rollback): the daily timer and its
# scripts are removed, the journal goes back to the host's own limits, the
# text logs go back to the server's own rotation, and firewall logging goes
# back to its earlier setting. Deletes no log and no data. Run as root:
#
#     bash deploy/server/host/reverse-host.sh
#
# The containers' journald driver comes from compose.yaml: to undo it, deploy
# the earlier commit with deploy/server/update.sh.
set -euo pipefail

R="${NAKURU_HOST_ROOT:-}"
STATE="$R/var/lib/nakuru-host-state"
if [ -z "$R" ] && [ "$(id -u)" -ne 0 ]; then echo "Run this as root."; exit 1; fi

systemctl disable --now nakuru-log-age.timer >/dev/null 2>&1 || true
rm -f "$R/etc/systemd/system/nakuru-log-age.timer" "$R/etc/systemd/system/nakuru-log-age.service" \
      "$R/etc/systemd/journald.conf.d/nakuru-logs.conf" "$R/etc/logrotate.d/nakuru-logs"
rm -f "$R/usr/local/lib/nakuru/log-age.sh" "$R/usr/local/lib/nakuru/clean_logs.py"
rmdir "$R/usr/local/lib/nakuru" 2>/dev/null || true

if [ -d "$STATE/logrotate-original" ]; then
  for f in "$STATE"/logrotate-original/*; do
    [ -f "$f" ] || continue
    dest="$R/etc/logrotate.d/$(basename "$f")"
    [ "$(basename "$f")" = "logrotate.conf" ] && dest="$R/etc/logrotate.conf"
    cp -p "$f" "$dest"
  done
fi

if command -v ufw >/dev/null 2>&1 && [ -s "$STATE/ufw-logging-before" ]; then
  before="$(head -n 1 "$STATE/ufw-logging-before")"
  level="$(printf '%s' "$before" | sed -n 's/^on (\(.*\))$/\1/p')"
  case "$before" in
    off) ufw logging off >/dev/null ;;
    on*) ufw logging "${level:-low}" >/dev/null ;;
    *) echo "Could not tell what firewall logging was before; it stays off. To turn it on again: ufw logging low" ;;
  esac
else
  echo "No earlier firewall logging setting was saved; it stays as it is now."
fi

systemctl daemon-reload
systemctl restart systemd-journald
rm -rf "$STATE"
echo "Log settings reversed. The status folder /var/lib/nakuru-logs is left in place."
