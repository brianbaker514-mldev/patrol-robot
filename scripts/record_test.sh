#!/usr/bin/env bash
# Records everything the developer needs from one test:  ./scripts/record_test.sh straight_1m
set -euo pipefail
D=~/patrol_reports/$(date +%Y%m%d_%H%M%S)_${1:?name of the test}
mkdir -p "$D"
cp ~/patrol_ws/src/patrol_robot_bringup/config/robot.yaml ~/patrol_ws/src/patrol_robot_description/config/robot_dimensions.yaml "$D"/
[ ! -f ~/patrol_config.ini ] || cp ~/patrol_config.ini "$D"/
{ uname -a; free -m; cat /proc/device-tree/model 2>/dev/null; echo; vcgencmd get_throttled 2>/dev/null || true; } > "$D/system.txt"
echo "recording to $D - press Ctrl+C when the test is finished"
(while true; do date +%s; cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null; top -b -n1 | head -20; sleep 5; done) > "$D/load.txt" &
T=$!; trap 'kill $T' EXIT
ros2 bag record -o "$D/bag" /scan_raw /scan /imu/data /odom /odom/health /tf /tf_static /cmd_vel \
  /cmd_vel_safe /stm/status /patrol/status /map /plan /amcl_pose
