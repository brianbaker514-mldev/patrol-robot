#!/usr/bin/env bash
# Runs INSIDE a clean Ubuntu 24.04 container (started by make_offline_bundle.sh), never on a real PC.
#   LIST="package names" download_debs.sh OUTPUT_FOLDER
# Every package needed by LIST ends up in OUTPUT_FOLDER, including those the container already has:
# a Pi image may hold older versions, and "-dev" packages need exactly matching ones.
set -euo pipefail
OUT=${1:?output folder}
: "${LIST:?package names}"
export DEBIAN_FRONTEND=noninteractive
rm -f /etc/apt/apt.conf.d/docker-clean          # it deletes every downloaded package
cat > /etc/apt/apt.conf.d/99patrol <<CONF
Dir::Cache::archives "$OUT";
APT::Keep-Downloaded-Packages "true";
APT::Get::Always-Include-Phased-Updates "true";
APT::Sandbox::User "root";
Acquire::Retries "3";
CONF
mkdir -p "$OUT/partial"
apt-get update
apt-get -y dist-upgrade
apt-get -y install curl ca-certificates
if [ "${WITH_ROS:-1}" = 1 ]; then
  V=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F tag_name | cut -d'"' -f4)
  curl -fsSL -o /tmp/ros.deb "https://github.com/ros-infrastructure/ros-apt-source/releases/download/$V/ros2-apt-source_$V.noble_all.deb"
  dpkg -i /tmp/ros.deb
  apt-get update
fi
# shellcheck disable=SC2046,SC2086
apt-get -y --download-only --reinstall install $(dpkg-query -W -f='${Package}\n' | grep -v '^ros2-apt-source$')
# shellcheck disable=SC2086
apt-get -y --download-only install $LIST
apt-get -y install apt-utils                    # index tool; goes last so it cannot hide anything
rm -rf "$OUT/partial" "$OUT/lock"
cd "$OUT"
apt-ftparchive packages . > Packages
gzip -9kf Packages
awk '/^Package:/{p=$2} /^Version:/{print p, $2}' Packages | sort > versions.txt
echo "$(wc -l < versions.txt) packages in $OUT"
