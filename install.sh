#!/usr/bin/env bash
# INSTALLS EVERYTHING, WITHOUT INTERNET. The same command on the laptop VM and on the Raspberry Pi:
#
#     bash install.sh          (asks for your password; safe to run again at any time)
#
# HOW IT WORKS (why nothing on your system can conflict with it)
#   ROS 2 Jazzy exists only for Ubuntu 24.04. So this script puts a small private Ubuntu 24.04 into ONE folder,
#   /opt/patrol/ubuntu, and installs ROS there from the package files in offline/apt. Your own system can be Ubuntu 22.04,
#   Ubuntu 24.04, Raspberry Pi OS 64-bit or Debian; its packages are not touched. The command "patrol" opens a terminal in
#   that folder: your home folder, screen, USB devices and network are the real ones, only the programs come from there.
#   (Technically a chroot with private mounts. Docker was not used: it would have to be installed first, and it needs
#   extra settings for devices, screen and network.)
#
# WHAT IT CHANGES ON YOUR SYSTEM (sudo bash /opt/patrol/uninstall removes all of it, your own files stay)
#   /opt/patrol, /usr/local/bin/patrol, ~/patrol_ws (the project), ~/patrol_config.ini (settings), group "dialout" (USB
#   serial ports), one clock service, one additional network address; on the Pi also the automatic start.
#
# OPTIONS, written in front of the command, for example:   PATROL_ROLE=laptop bash install.sh
#   PATROL_ROLE=laptop|pi    default: ARM processor = pi, Intel/AMD = laptop.
#                            laptop: with RViz, no automatic start.   pi: no RViz, robot software starts at boot.
#   PATROL_IP=192.168.10.X   fixed address for the cable to the robot. Default: laptop .10, Pi .20. "none" = change nothing.
#                            Another network than 192.168.10.*: change deploy/chrony_pi.conf and chrony_laptop.conf too.
#   PATROL_NEED_GB=N         free space that is demanded. Default: laptop 9, pi 7.
set -euo pipefail

# --- become root, but remember who called -----------------------------------------------------------------------------
SRC=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)          # the extracted folder, wherever it is
if [ "$(id -u)" != 0 ]; then
  # Started with a double click ("Run as a Program"): keep the window open at the end, so that messages can be read.
  if [[ $(ps -o comm= -p "$PPID" 2>/dev/null) == gnome-terminal* ]]; then trap 'read -rp "Press Enter to close this window. "' EXIT; fi
  echo "The installation needs administrator rights."
  sudo env PATROL_ROLE="${PATROL_ROLE:-}" PATROL_IP="${PATROL_IP:-}" PATROL_NEED_GB="${PATROL_NEED_GB:-}" bash "$SRC/install.sh"
  exit
fi
WHO=${SUDO_USER:-}
[ -n "$WHO" ] && [ "$WHO" != root ] || { echo "Start it from your normal user, not as root:  bash install.sh"; exit 1; }
trap 'echo; echo "INSTALLATION FAILED (install.sh line $LINENO). Read the message above, fix the cause, run it again."' ERR
mkdir -p /opt/patrol
exec > >(tee /opt/patrol/install.log) 2>&1                    # everything on the screen is also in this file
. /etc/os-release

# --- which computer is this? -------------------------------------------------------------------------------------------
case $(uname -m) in
  x86_64) ARCH=amd64;;
  aarch64) ARCH=arm64;;
  armv7l|armv6l)
    echo "This Raspberry Pi OS runs in 32-bit mode; ROS 2 needs 64-bit. On a Pi 3, 4 or 5: add the line"
    echo "    arm_64bit=1"
    echo "to /boot/firmware/config.txt (older systems: /boot/config.txt), restart, and run this again."; exit 1;;
  *) echo "unsupported processor: $(uname -m)"; exit 1;;
esac
if [ "$(dpkg --print-architecture 2>/dev/null)" = armhf ]; then
  echo "note: 64-bit kernel with a 32-bit system. That works: ROS brings its own 64-bit programs."
fi
ROLE=${PATROL_ROLE:-$([ $ARCH = arm64 ] && echo pi || echo laptop)}
case $ROLE in
  pi) NEED=7 IP=${PATROL_IP:-192.168.10.20};;
  laptop) NEED=9 IP=${PATROL_IP:-192.168.10.10};;
  *) echo "PATROL_ROLE must be laptop or pi"; exit 1;;
esac

# --- checks before anything is changed ----------------------------------------------------------------------------------
for c in unshare chroot mount tar sha256sum systemctl; do command -v $c >/dev/null || { echo "command not found: $c"; exit 1; }; done
if [ ! -f "$SRC/offline/SHA256SUMS" ] || [ ! -f "$SRC/offline/apt/$ARCH/Packages" ]; then
  echo "The folder offline/ is missing or incomplete in $SRC."
  echo "Extract the WHOLE zip file first. Do not start install.sh from inside the archive window."; exit 1
fi
FREE=$(df --output=avail -BG /opt | tail -1 | tr -dc 0-9)
if [ ! -e /opt/patrol/installed ] && [ "$FREE" -lt "${PATROL_NEED_GB:-$NEED}" ]; then
  echo "Only $FREE GB free on the disk with /opt; ${PATROL_NEED_GB:-$NEED} GB are needed."; exit 1
fi
SYSTEMD=; [ ! -d /run/systemd/system ] || SYSTEMD=1           # empty in a plain test container: no services are started
echo "$PRETTY_NAME stays as it is. ROS goes into /opt/patrol (role: $ROLE, processor: $ARCH)."

echo; echo "== 1/5 checking the files (finds incomplete copies)"
(cd "$SRC/offline" && grep -E "  \./(apt/($ARCH|all)|base/[^/]*-$ARCH|prebuilt/$ARCH)" SHA256SUMS | sha256sum --quiet -c -) \
  || { echo "Files are damaged or missing: copy and extract the zip file again."; exit 1; }

echo; echo "== 2/5 private Ubuntu 24.04"
[ -z "$SYSTEMD" ] || systemctl stop patrol patrol-clock 2>/dev/null || true
R=/opt/patrol/ubuntu
if [ ! -e "$R/etc/patrol_base_ok" ]; then
  # Never delete the folder while it is mounted somewhere: /home could be visible inside it.
  if grep -q " /opt/patrol/" /proc/self/mounts; then echo "/opt/patrol is in use: restart the computer first"; exit 1; fi
  rm -rf --one-file-system "$R"; mkdir -p "$R"
  tar --numeric-owner --exclude='dev/*' -xzf "$SRC/offline/base/ubuntu-24.04-$ARCH.tar.gz" -C "$R"
  printf '#!/bin/sh\nexit 101\n' > "$R/usr/sbin/policy-rc.d"; chmod 755 "$R/usr/sbin/policy-rc.d"   # packages may start no services
  echo patrol > "$R/etc/debian_chroot"                         # makes the prompt show (patrol)
  chroot "$R" userdel ubuntu 2>/dev/null || true               # the image's own user has the same number as yours
  touch "$R/etc/patrol_base_ok"
fi
install -m 755 "$SRC/deploy/enter.sh" /opt/patrol/enter
install -m 755 "$SRC/deploy/uninstall.sh" /opt/patrol/uninstall
mkdir -p /usr/local/bin; install -m 755 "$SRC/deploy/patrol_command.sh" /usr/local/bin/patrol
# The same user with the same number inside, so that files in the home folder belong to you on both sides.
IFS=: read -r _ _ XUID XGID _ XHOME _ < <(getent passwd "$WHO")
if ! chroot "$R" id "$WHO" >/dev/null 2>&1; then
  chroot "$R" getent group "$XGID" >/dev/null || chroot "$R" groupadd -g "$XGID" "$(id -gn "$WHO")"
  chroot "$R" useradd -M -d "$XHOME" -s /bin/bash -u "$XUID" -g "$XGID" "$WHO"
fi

echo; echo "== 3/5 ROS 2 and the project (the longest step: about 5 minutes on a laptop, 15-30 on a Pi)"
PATROL_BUNDLE=$SRC PATROL_ROLE=$ROLE /opt/patrol/enter --root bash /bundle/scripts/install_inside.sh

echo; echo "== 4/5 clock, network, device names"
usermod -aG dialout "$WHO"                                     # access to USB serial ports
if [ -n "$SYSTEMD" ]; then
  # Laptop and Pi must agree on the time to about 0.01 s, or ROS rejects the robot's data as too old. The Pi is the clock.
  OTHER=; for s in chrony chronyd ntp ntpsec; do ! systemctl is-active -q $s || OTHER=$s; done
  if [ -n "$OTHER" ]; then
    echo "  the clock service $OTHER is already running and was kept: set it up by hand from deploy/chrony_$ROLE.conf"
  else
    if systemctl is-enabled -q systemd-timesyncd 2>/dev/null; then
      touch /opt/patrol/restart_timesyncd; systemctl disable --now systemd-timesyncd     # two clock services would fight
    fi
    cat > /etc/systemd/system/patrol-clock.service <<X
[Unit]
Description=Patrol robot clock (chrony)
[Service]
ExecStart=/opt/patrol/enter --root /usr/sbin/chronyd -d -f /etc/chrony/chrony.conf
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
X
    systemctl daemon-reload; systemctl enable -q patrol-clock; systemctl restart patrol-clock
  fi
fi
# First real wired adapter (e...: eth0, ens33, enp3s0). More than one: PATROL_IP=none and set the address by hand.
NIC=$(for d in /sys/class/net/e*; do [ ! -e "$d/device" ] || basename "$d"; done | head -1)
if [ "$IP" = none ]; then echo "  network settings not changed"
elif [ -z "$NIC" ]; then echo "  no wired network adapter found: set $IP/24 by hand"
elif [ -n "$SYSTEMD" ] && systemctl is-active -q NetworkManager && ! LC_ALL=C nmcli -g GENERAL.STATE device show "$NIC" | grep -q unmanaged; then
  # A profile of its own: the robot address AND an automatic (DHCP) address if the network offers one, so a VMware
  # "host-only" or NAT network keeps working. Existing profiles are kept. It becomes active at the next restart.
  nmcli -t -f NAME connection show | grep -qx patrol-robot || nmcli connection add type ethernet con-name patrol-robot \
    ifname "$NIC" autoconnect yes connection.autoconnect-priority 50 ipv4.method auto ipv4.addresses "$IP/24" \
    ipv4.dhcp-timeout 2147483647 ipv6.method link-local >/dev/null
elif [ -n "$SYSTEMD" ]; then                                   # systems without NetworkManager
  cat > /etc/systemd/system/patrol-net.service <<X
[Unit]
Description=Patrol robot network address
[Service]
ExecStart=/bin/sh -c 'while :; do ip address replace $IP/24 dev $NIC; sleep 5; done'
Restart=always
[Install]
WantedBy=multi-user.target
X
  systemctl daemon-reload; systemctl enable -q patrol-net
fi
if [ "$ROLE" = pi ] && [ ! -e /etc/udev/rules.d/99-patrol.rules ]; then
  mkdir -p /etc/udev/rules.d; cp "$SRC/src/patrol_robot_bringup/udev/99-patrol.rules" /etc/udev/rules.d/
  [ -z "$SYSTEMD" ] || { udevadm control --reload && udevadm trigger; } || echo "  the device names become active at the next restart"
fi

echo; echo "== 5/5 automatic start"
if [ "$ROLE" = pi ]; then
  sed "s|^ExecStart=.*|ExecStart=/opt/patrol/enter $WHO $XHOME/patrol_ws/deploy/start_robot.sh|" \
    "$SRC/deploy/patrol.service" > /etc/systemd/system/patrol.service
  if [ -n "$SYSTEMD" ]; then
    systemctl daemon-reload; systemctl enable patrol; systemctl restart patrol; sleep 5
    # Missing sensors do not end the service (the drivers try again), so "not active" is a real problem.
    systemctl is-active -q patrol || { journalctl -u patrol -n 15 --no-pager; echo "  WARNING: the robot software did not start, see above"; }
  fi
  echo "The software starts at every boot, but the robot does not move until an operator enables it."
else
  echo "none on the laptop"
fi
touch /opt/patrol/installed
echo
echo "DONE ($ROLE, on $PRETTY_NAME). Restart the computer once, so that the network address becomes active."
[ "$ROLE" = pi ] || echo "Try it now, without a robot:   bash $XHOME/patrol_ws/run.sh"
echo "A terminal with all ROS commands:   patrol"
