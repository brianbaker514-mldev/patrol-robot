#!/usr/bin/env bash
# AUTHOR SIDE. Runs the real install.sh in clean containers WITHOUT network: packages, build, unit tests.
#   ./scripts/verify_bundle.sh ~/PatrolRobot_Offline [amd64|arm64]     (arm64 is emulated and slow)
# It does not test booting, USB devices, the clock service or the network settings.
set -euo pipefail
B=$(realpath "${1:?usage: $0 BUNDLE_FOLDER [arch]}")
for ARCH in ${2:-amd64 arm64}; do
  docker run --rm --network none --platform linux/$ARCH -v "$B:/bundle:ro" ubuntu:24.04 bash -c \
    'useradd -m -s /bin/bash robot && SUDO_USER=robot bash /bundle/install.sh'
  echo "PASS: offline install on $ARCH"
done
