#!/usr/bin/env bash
# AUTHOR SIDE: internet + Docker on an Intel/AMD PC. Compiles the two C++ packages for the Pi, so that the Pi does not have
# to (10-30 min there). Result: offline/prebuilt/arm64. Needed after every change of C++ source; if it is forgotten,
# nothing breaks: install.sh sees another SOURCE_ID and compiles on the Pi.
#
# HOW: cross-compiling. The compiler runs on Intel, but takes headers and libraries from an ARM file system ("sysroot"),
# made from offline/base and offline/apt/arm64. So the library versions are exactly those that the Pi will get.
# The alternative, emulating a whole ARM computer with qemu, needs a system service (binfmt) and is about 10 x slower.
# At the end both programs are started once in a small emulator (qemu-user) to see that they load and run.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); OUT=$ROOT/offline/prebuilt
[ -f "$ROOT/offline/apt/arm64/Packages" ] || { echo "first: scripts/make_offline_bundle.sh apt"; exit 1; }
rm -rf "$OUT/arm64.new"; mkdir -p "$OUT/arm64.new"
docker run --rm --platform linux/amd64 -v "$ROOT/offline:/off:ro" -v "$ROOT/src:/src:ro" -v "$OUT/arm64.new:/out" \
  -e OWNER="$(id -u):$(id -g)" ubuntu:24.04 bash -c 'set -euo pipefail
  export DEBIAN_FRONTEND=noninteractive S=/sysroot
  apt-get -qq update; apt-get -qq -y install g++-aarch64-linux-gnu qemu-user-static >/dev/null 2>&1
  # The build tools (colcon, ament, message generators) run on Intel: from our own package folder.
  echo "deb [trusted=yes] file:/off/apt amd64/" > /etc/apt/p.list
  O="-o Dir::Etc::sourcelist=/etc/apt/p.list -o Dir::Etc::sourceparts=- -o APT::Install-Recommends=0 -o APT::Sandbox::User=root"
  apt-get $O update -qq
  apt-get $O -y --allow-downgrades install python3-colcon-common-extensions cmake make ros-jazzy-ros-base >/tmp/log 2>&1 || { tail /tmp/log; exit 1; }
  echo "unpacking the ARM file system"; mkdir $S; tar -xzf /off/base/ubuntu-24.04-arm64.tar.gz -C $S --exclude="dev/*"
  for d in /off/apt/arm64/*.deb /off/apt/all/*.deb; do dpkg-deb --fsys-tarfile "$d" | tar -x -C $S --keep-directory-symlink; done
  # ONLY = look for libraries/headers/packages only in the ARM file system, never in the Intel one. Programs: Intel.
  cat > /tc.cmake <<X
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)
set(CMAKE_SYSROOT $S)
set(CMAKE_FIND_ROOT_PATH $S)
set(CMAKE_C_COMPILER aarch64-linux-gnu-gcc)
set(CMAKE_CXX_COMPILER aarch64-linux-gnu-g++)
set(CMAKE_LIBRARY_ARCHITECTURE aarch64-linux-gnu)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
X
  # Some ROS packages name their libraries with the complete path /usr/lib/aarch64-linux-gnu/...
  [ -e /usr/lib/aarch64-linux-gnu ] || ln -s $S/usr/lib/aarch64-linux-gnu /usr/lib/aarch64-linux-gnu
  set +u; source /opt/ros/jazzy/setup.bash; set -u
  mkdir /ws; cp -r /src /ws/src; cd /ws
  # /PATROL_PREFIX is a placeholder; install_inside.sh replaces it with the real folder.
  colcon build --install-base /PATROL_PREFIX --packages-select patrol_laser_odometry sllidar_ros2 \
    --cmake-args -DCMAKE_TOOLCHAIN_FILE=/tc.cmake -DCMAKE_BUILD_TYPE=Release -DPython3_EXECUTABLE=/usr/bin/python3
  # The emulator has no multicast. This setting is for this test only.
  DDS="<CycloneDDS><Domain><General><AllowMulticast>false</AllowMulticast></General></Domain></CycloneDDS>"
  for f in patrol_laser_odometry/lib/patrol_laser_odometry/laser_odometry_node sllidar_ros2/lib/sllidar_ros2/sllidar_node; do
    # Is it ARM? Does it load and run? "timeout" ending it after 15 s (code 124) is the good result.
    od -An -tx1 -j18 -N1 /PATROL_PREFIX/$f | grep -q b7 || { echo "not an ARM program: $f"; exit 1; }
    R=0; AMENT_PREFIX_PATH=$S/opt/ros/jazzy timeout 15 qemu-aarch64-static -L $S -E LD_LIBRARY_PATH=/opt/ros/jazzy/lib:/opt/ros/jazzy/lib/aarch64-linux-gnu \
      -E RMW_IMPLEMENTATION=rmw_cyclonedds_cpp -E CYCLONEDDS_URI="$DDS" /PATROL_PREFIX/$f >/tmp/run 2>&1 || R=$?
    # The LiDAR program ends by itself (code 1 or 255) because there is no LiDAR here: it must have said so.
    if [ $R = 124 ] || grep -qiE "SDK Version|cannot bind|health info|operation time ?out" /tmp/run; then echo "$f: runs"
    else echo "$f: does not run (code $R)"; tail -5 /tmp/run; exit 1; fi
    if grep -iE "error while loading|undefined symbol|not installed" /tmp/run; then exit 1; fi
  done
  cp -r /PATROL_PREFIX/patrol_laser_odometry /PATROL_PREFIX/sllidar_ros2 /out/
  chown -R "$OWNER" /out'
"$ROOT/scripts/cpp_source_id.sh" "$ROOT" > "$OUT/arm64.new/SOURCE_ID"
rm -rf "$OUT/arm64"; mv "$OUT/arm64.new" "$OUT/arm64"
echo "compiled programs for the Pi: $OUT/arm64"
