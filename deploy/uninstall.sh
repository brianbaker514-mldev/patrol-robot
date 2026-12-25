#!/usr/bin/env bash
# sudo bash /opt/patrol/uninstall     removes everything install.sh added to Ubuntu 22 or Raspberry Pi OS.
# Your files stay: ~/patrol_ws, ~/patrol_config.ini, ~/maps, ~/patrol_reports.
set -uo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
for s in patrol patrol-clock patrol-net; do systemctl disable --now $s 2>/dev/null; rm -f /etc/systemd/system/$s.service; done
systemctl daemon-reload 2>/dev/null
[ ! -e /opt/patrol/restart_timesyncd ] || systemctl enable --now systemd-timesyncd
! command -v nmcli >/dev/null || nmcli connection delete patrol-robot 2>/dev/null
rm -f /usr/local/bin/patrol
if grep -q " /opt/patrol/" /proc/self/mounts; then echo "still in use: restart the computer and run this again"; exit 1; fi
rm -rf --one-file-system /opt/patrol
echo "removed. The device names in /etc/udev/rules.d/99-patrol.rules were kept."
