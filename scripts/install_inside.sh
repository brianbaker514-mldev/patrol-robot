#!/usr/bin/env bash
# Second half of install.sh. Runs as root INSIDE the private Ubuntu 24.04 (/opt/patrol/ubuntu); never start it by hand.
# /bundle is the extracted project folder. The home folder is the real one.
#   PATROL_ROLE=laptop|pi      set by install.sh
#   PATROL_SKIP_BUILD=1        author's tests only: install the packages, do not build
set -euo pipefail
[ "${PATROL_INSIDE:-}" = 1 ] || { echo "start install.sh in the main folder instead"; exit 1; }
SRC=/bundle WHO=$SUDO_USER ROLE=$PATROL_ROLE ARCH=$(dpkg --print-architecture)
HOME_DIR=$(getent passwd "$WHO" | cut -d: -f6)
WS=$HOME_DIR/patrol_ws
trap 'echo "stopped in install_inside.sh line $LINENO"' ERR

echo "-- packages"
# The folder offline/apt is a small package source. sources.list format: "deb file:FOLDER SUBFOLDER/". It is the ONLY
# source apt may use here (sourceparts=-), so it never tries the internet and never waits for it.
#   trusted=yes             no signature: the files were already checked against SHA256SUMS
#   Sandbox::User=root      apt's own user may not read files in your home folder
#   Install-Recommends=0    optional packages are not in the folder; this is what keeps the ZIP small
echo "deb [trusted=yes] file:$SRC/offline/apt $ARCH/" > /etc/apt/patrol_offline.list
APT=(apt-get -y -o Dir::Etc::sourcelist=/etc/apt/patrol_offline.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0
     -o APT::Sandbox::User=root -o APT::Install-Recommends=0 -o Dpkg::Options::=--force-confold)
FILES=("$SRC/scripts/packages.txt"); [ "$ROLE" = pi ] || FILES+=("$SRC/scripts/packages_vm.txt")
mapfile -t LIST < <(grep -hv -e '^#' -e '^$' "${FILES[@]}")
export DEBIAN_FRONTEND=noninteractive                       # no questions
dpkg --force-confold --configure -a                         # finish an earlier run that was interrupted
"${APT[@]}" update
"${APT[@]}" install "${LIST[@]}"
usermod -aG dialout "$WHO"

echo "-- project"
OLD=
if [ -e "$WS" ]; then OLD=$WS.old.$(date +%s); mv "$WS" "$OLD"; echo "  your previous project folder is now $OLD"; fi
mkdir "$WS"                                                  # everything except the package files
tar -C "$SRC" --exclude=./offline --exclude=./.git --exclude=./upstream --exclude=./build --exclude=./install --exclude=./log -c . \
  | tar -C "$WS" --no-same-owner -x
chmod +x "$WS"/*.sh "$WS"/scripts/*.sh "$WS"/deploy/*.sh
if [ -n "$OLD" ]; then                                       # keep values that were changed by hand
  for f in src/patrol_robot_bringup/config/robot.yaml src/patrol_robot_description/config/robot_dimensions.yaml; do
    if [ -f "$OLD/$f" ] && ! cmp -s "$OLD/$f" "$WS/$f"; then
      mv "$WS/$f" "$WS/$f.new"; cp "$OLD/$f" "$WS/$f"; echo "  kept your $f (new default: $f.new)"
    fi
  done
fi
chown -R "$WHO:" "$WS"
if [ -e "$HOME_DIR/patrol_config.ini" ]; then echo "  kept your ~/patrol_config.ini"
else install -o "$WHO" -g "$(id -gn "$WHO")" -m 644 "$WS/deploy/config.ini" "$HOME_DIR/patrol_config.ini"; fi

echo "-- building and testing the project"
if [ "${PATROL_SKIP_BUILD:-0}" = 0 ]; then
  # Two packages are C++. If ready-made programs for this processor exist, belong to exactly this source (SOURCE_ID) and
  # load on this computer (ldd), they are used. In every other case they are compiled here; the compiler is installed.
  PRE=$SRC/offline/prebuilt/$ARCH SKIP=
  if [ -f "$PRE/SOURCE_ID" ] && [ "$(cat "$PRE/SOURCE_ID")" = "$(bash "$WS/scripts/cpp_source_id.sh" "$WS")" ]; then
    mkdir -p "$WS/install"
    for p in patrol_laser_odometry sllidar_ros2; do
      cp -r "$PRE/$p" "$WS/install/"; chmod +x "$WS/install/$p/lib/$p"/*
      grep -rlIZ /PATROL_PREFIX "$WS/install/$p" | xargs -0 -r sed -i "s|/PATROL_PREFIX|$WS/install|g"     # real folder
    done
    chown -R "$WHO:" "$WS/install"
    # shellcheck disable=SC2016
    if sudo -Hu "$WHO" bash -c 'source /opt/ros/jazzy/setup.bash; cd ~/patrol_ws/install
        for f in patrol_laser_odometry/lib/*/laser_odometry_node sllidar_ros2/lib/*/sllidar_node; do
          R=$(ldd -r "$f" 2>&1) || exit 1; ! grep -E "not found|undefined symbol" <<< "$R" || exit 1
        done'; then
      SKIP="patrol_laser_odometry sllidar_ros2"; echo "  using the ready-made C++ programs"
    else rm -rf "$WS/install"; fi
  fi
  [ -n "$SKIP" ] || echo "  compiling two C++ packages (1-2 min on a laptop, 10-30 min on a Pi 4)"
  # --symlink-install: changes in Python, YAML and launch files work without building again.
  # -j2 and sequential: more at once can use up the memory of a small Pi.
  # CXXFLAGS=-w: no compiler warnings (the LiDAR driver has pages of harmless ones). Errors are still shown.
  # shellcheck disable=SC2016     (not "sudo -i": it removes the line breaks below)
  sudo -Hu "$WHO" SKIP="$SKIP" bash -c 'set -e; source /opt/ros/jazzy/setup.bash; cd ~/patrol_ws
    CXXFLAGS=-w MAKEFLAGS=-j2 colcon build --symlink-install --executor sequential ${SKIP:+--packages-skip $SKIP}
    source install/setup.bash; python3 -m pytest -q src --ignore=src/third_party'
fi
[ -e /etc/chrony/chrony.conf.before_patrol ] || cp /etc/chrony/chrony.conf /etc/chrony/chrony.conf.before_patrol
cp "$WS/deploy/chrony_$ROLE.conf" /etc/chrony/chrony.conf
"${APT[@]}" clean
