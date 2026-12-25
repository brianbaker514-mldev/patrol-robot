#!/usr/bin/env bash
# Prints one checksum of the C++ source in PROJECT_FOLDER. install.sh uses the ready-made programs only if it matches.
set -euo pipefail
cd "${1:?usage: $0 PROJECT_FOLDER}/src"
find patrol_laser_odometry third_party/sllidar_ros2 -type f ! -name '*.pyc' -print0 | LC_ALL=C sort -z \
  | xargs -0 sha256sum | sha256sum | cut -d' ' -f1
