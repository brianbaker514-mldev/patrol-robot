#!/usr/bin/env bash
# AUTHOR SIDE. Tests what the researcher does: ZIP -> extract -> install.sh, in a clean Ubuntu 22.04 WITHOUT network.
#   ./scripts/verify_zip.sh               ZIP made from the last commit, exactly the files GitHub would put into it
#   ./scripts/verify_zip.sh FILE.zip      a ZIP that was really downloaded from GitHub
#   KEEP=1 ./scripts/verify_zip.sh ...    keeps the container "patrol_verify" for more tests (docker exec -it patrol_verify bash)
# Not tested here: the real desktop, VMware, USB devices, the Pi.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d); trap '[ -n "${KEEP:-}" ] || docker rm -f patrol_verify >/dev/null 2>&1; rm -rf "$T"' EXIT
if [ -n "${1:-}" ]; then ZIP=$(realpath "$1")
else ZIP=$T/patrol-robot-main.zip; git -C "$ROOT" archive --format=zip --prefix=patrol-robot-main/ -o "$ZIP" HEAD; fi
du -h "$ZIP"
docker build -q -t patrol_jammy_host - <<'D' >/dev/null
FROM ubuntu:22.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y systemd systemd-sysv dbus sudo unzip network-manager systemd-timesyncd iproute2 procps \
    xvfb x11-apps      # an invisible screen, in place of the desktop
RUN useradd -m -s /bin/bash researcher && echo 'researcher ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/r \
 && systemctl mask systemd-binfmt.service proc-sys-fs-binfmt_misc.automount systemd-udevd.service systemd-udev-trigger.service \
    systemd-modules-load.service systemd-sysctl.service
CMD ["/sbin/init"]
D
# privileged: the installer mounts folders. The masked services would otherwise change settings of THIS computer.
docker run -d --name patrol_verify --network none --privileged -v "$ZIP:/home/researcher/Downloads/patrol.zip:ro" patrol_jammy_host >/dev/null
for i in $(seq 30); do docker exec patrol_verify systemctl is-system-running 2>/dev/null | grep -qE 'running|degraded' && break; sleep 1; done
docker exec patrol_verify chown researcher: /home/researcher/Downloads
RUN="docker exec -u researcher -w /home/researcher patrol_verify"
$RUN bash -c 'dpkg -l > before; cd Downloads; unzip -q patrol.zip; cd patrol-robot-main; bash install.sh'
$RUN bash -c 'dpkg -l | cmp - before && echo "PASS: packages of Ubuntu 22 unchanged"'
$RUN patrol ros2 run patrol_stm_bridge check_config
echo "PASS: install from ZIP on Ubuntu 22.04 without network"
