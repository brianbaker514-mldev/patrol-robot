#!/usr/bin/env bash
# Installed as /opt/patrol/enter on Ubuntu 22 and Raspberry Pi OS. Runs a command in the private Ubuntu 24.04 folder.
#   enter USER [COMMAND...]      as USER, with ROS loaded; without COMMAND: a terminal
#   enter --root COMMAND...      as root (clock service, installation)
# All mounts are private to this command and disappear with it. The home folder, devices and network are the real ones.
set -euo pipefail
R=/opt/patrol/ubuntu
[ "$(id -u)" = 0 ] || { echo "use the command: patrol"; exit 1; }
if [ "${PATROL_NS:-}" != 1 ]; then PATROL_NS=1 exec unshare -m --propagation private "$0" "$@"; fi
unset PATROL_NS
mount --bind "$R" "$R"
for d in dev proc sys tmp; do mount --rbind "/$d" "$R/$d"; done
if [ -z "${PATROL_BUNDLE:-}" ]; then mount --rbind /run "$R/run"
else mkdir -p "$R/bundle"; mount --bind "$PATROL_BUNDLE" "$R/bundle"; fi       # installation: hide the host's systemd
touch "$R/etc/hosts"; mount --bind /etc/hosts "$R/etc/hosts"
bind_home() { mkdir -p "$R$1"; mount --bind "$1" "$R$1"; }
P=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
if [ "$1" = --root ]; then
  shift
  [ -z "${SUDO_USER:-}" ] || bind_home "$(getent passwd "$SUDO_USER" | cut -d: -f6)"
  exec chroot "$R" /usr/bin/env -i PATH=$P HOME=/root TERM="${TERM:-dumb}" LANG=C.UTF-8 SUDO_USER="${SUDO_USER:-}" \
    PATROL_INSIDE="${PATROL_BUNDLE:+1}" PATROL_ROLE="${PATROL_ROLE:-}" "$@"
fi
U=$1; shift
H=$(getent passwd "$U" | cut -d: -f6); bind_home "$H"
G=$(id -G "$U" | tr ' ' ,),$(getent group dialout | cut -d: -f3)
KEEP=()
for v in DISPLAY XAUTHORITY XDG_RUNTIME_DIR LIBGL_ALWAYS_SOFTWARE; do [ -z "${!v:-}" ] || KEEP+=("$v=${!v}"); done
[ $# -gt 0 ] || set -- bash -i
# shellcheck disable=SC2016
exec chroot --userspec="$(id -u "$U"):$(id -g "$U")" --groups="$G" "$R" /usr/bin/env -i PATH=$P HOME="$H" USER="$U" \
  LOGNAME="$U" SHELL=/bin/bash TERM="${TERM:-dumb}" LANG=C.UTF-8 "${KEEP[@]}" \
  bash -c 'cd "$1" 2>/dev/null || cd; shift; source ~/patrol_ws/deploy/env.sh; exec "$@"' _ "$PWD" "$@"
