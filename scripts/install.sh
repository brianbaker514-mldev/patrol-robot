#!/usr/bin/env bash
# RESEARCHER SIDE, no internet needed. The same command on the Raspberry Pi and in the laptop VM:
#   sudo bash install.sh            (from inside the bundle folder; safe to run again)
# Pi (arm64):     packages, project, device names, clock, network address, automatic start.
# Laptop (amd64): packages with desktop/RViz/Gazebo, project, upstream sources, clock, network address.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run: sudo bash install.sh"; exit 1; }
SRC=$(cd "$(dirname "$0")" && pwd)
WHO=${SUDO_USER:-}
[ -n "$WHO" ] && [ "$WHO" != root ] || { echo "run with sudo from your normal user, not as root"; exit 1; }
HOME_DIR=$(getent passwd "$WHO" | cut -d: -f6)
ARCH=$(dpkg --print-architecture)
. /etc/os-release
[ "$VERSION_ID" = 24.04 ] || { echo "Ubuntu 24.04 needed, found $VERSION_ID"; exit 1; }
[ -f "$SRC/apt/$ARCH/Packages" ] || { echo "no $ARCH packages in $SRC/apt"; exit 1; }
WS=$HOME_DIR/patrol_ws
CFG="src/patrol_robot_bringup/config/robot.yaml src/patrol_robot_description/config/robot_dimensions.yaml"
# REPLACE-WITH-REAL check: proposed addresses for the isolated network; also in deploy/chrony_*.conf
if [ "$ARCH" = arm64 ]; then ROLE=pi NEED=7 IP=192.168.10.20; else ROLE=laptop NEED=12 IP=192.168.10.10; fi
FREE=$(df --output=avail -BG / | tail -1 | tr -dc 0-9)
[ "$FREE" -ge "${PATROL_NEED_GB:-$NEED}" ] || { echo "only $FREE GB free, $NEED GB needed"; exit 1; }
SYSTEMD=; [ ! -d /run/systemd/system ] || SYSTEMD=1
trap 'echo "INSTALL FAILED at line $LINENO. Nothing was started. Fix the cause and run it again."' ERR

echo "1/6 checking files ($ROLE)"; (cd "$SRC" && sha256sum --quiet -c SHA256SUMS)

echo "2/6 installing packages"
[ -z "$SYSTEMD" ] || systemctl stop patrol 2>/dev/null || true
rm -rf /opt/patrol_offline; mkdir -p /opt/patrol_offline
cp -r "$SRC/apt/$ARCH/." /opt/patrol_offline/
echo "deb [trusted=yes] file:/opt/patrol_offline ./" > /etc/apt/patrol_offline.list
APT=(apt-get -y -o Dir::Etc::sourcelist=/etc/apt/patrol_offline.list -o Dir::Etc::sourceparts=-
     -o APT::Get::List-Cleanup=0 -o DPkg::Lock::Timeout=600 -o Dpkg::Options::=--force-confold)
FILES=("$SRC/patrol_ws/scripts/packages.txt")
[ $ROLE = pi ] || FILES+=("$SRC/patrol_ws/scripts/packages_vm.txt")
mapfile -t LIST < <(grep -hv -e '^#' -e '^$' "${FILES[@]}")
DEBIAN_FRONTEND=noninteractive dpkg --force-confold --configure -a      # finish an interrupted earlier run
"${APT[@]}" update
DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a "${APT[@]}" install "${LIST[@]}"
usermod -aG dialout "$WHO"

echo "3/6 copying the project"
OLD=
if [ -e "$WS" ]; then OLD=$WS.old.$(date +%s); mv "$WS" "$OLD"; fi
cp -r "$SRC/patrol_ws" "$WS"
chmod +x "$WS"/scripts/*.sh "$WS"/deploy/*.sh
if [ -n "$OLD" ]; then                        # keep measured and calibrated values
  for f in $CFG; do
    if [ -f "$OLD/$f" ] && ! cmp -s "$OLD/$f" "$WS/$f"; then
      mv "$WS/$f" "$WS/$f.new"; cp "$OLD/$f" "$WS/$f"; echo "  kept your $f (new default: $f.new)"
    fi
  done
fi
if [ $ROLE = laptop ] && [ -d "$SRC/upstream" ]; then cp -r "$SRC/upstream" "$WS/upstream"; fi
chown -R "$WHO:" "$WS"
grep -qs patrol_ws/deploy/env.sh "$HOME_DIR/.bashrc" || echo "source ~/patrol_ws/deploy/env.sh" >> "$HOME_DIR/.bashrc"

echo "4/6 building and testing (10-30 min on a Pi 4)"
if [ "${PATROL_SKIP_BUILD:-0}" = 0 ]; then
  # shellcheck disable=SC2016
  sudo -iu "$WHO" bash -c 'set -e; source /opt/ros/jazzy/setup.bash; cd ~/patrol_ws
    MAKEFLAGS=-j2 colcon build --symlink-install --executor sequential
    source install/setup.bash; python3 -m pytest -q src --ignore=src/third_party'
fi

echo "5/6 clock, network, device names"
[ -e /etc/chrony/chrony.conf.before_patrol ] || cp /etc/chrony/chrony.conf /etc/chrony/chrony.conf.before_patrol
cp "$WS/deploy/chrony_$ROLE.conf" /etc/chrony/chrony.conf
# Adds the fixed address next to the existing settings, from the next restart on: SSH is not cut off.
NIC=$(for d in /sys/class/net/e*; do [ ! -e "$d" ] || basename "$d"; done | head -1)
if [ -n "$NIC" ]; then
  mkdir -p /etc/netplan
  (umask 077; printf 'network:\n  version: 2\n  ethernets:\n    %s:\n      optional: true\n      addresses: [%s/24]\n' \
    "$NIC" "$IP" > /etc/netplan/90-patrol.yaml)
else
  echo "  no wired network adapter found: set $IP/24 by hand"
fi
if [ $ROLE = pi ]; then
  if [ ! -e /etc/udev/rules.d/99-patrol.rules ]; then
    mkdir -p /etc/udev/rules.d
    cp "$WS/src/patrol_robot_bringup/udev/99-patrol.rules" /etc/udev/rules.d/
  fi
fi
[ -z "$SYSTEMD" ] || { udevadm control --reload; udevadm trigger; systemctl restart chrony; }

echo "6/6 automatic start"
if [ $ROLE = pi ]; then
  sed "s/^User=.*/User=$WHO/" "$WS/deploy/patrol.service" > /etc/systemd/system/patrol.service
  if [ -n "$SYSTEMD" ]; then systemctl daemon-reload; systemctl enable --now patrol
  else echo "  no systemd here: service file written, not started"; fi
  echo "The software starts at every boot, but the robot does not move until an operator enables it."
fi
echo "DONE ($ROLE). Restart now: sudo reboot"
