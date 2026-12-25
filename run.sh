#!/usr/bin/env bash
# STARTS THE SOFTWARE. Installs it first if that has not been done.
#
#   bash run.sh            laptop: simulator with a simulated robot + RViz.    Pi: the robot software
#   bash run.sh map        laptop: simulator, the robot drives by itself through the building and makes a map
#   bash run.sh view       laptop: only RViz, to watch and command the REAL robot over the cable
#   bash run.sh check      shows the settings in ~/patrol_config.ini and an example of the STM32 messages
#
# Stop with Ctrl+C (in the simulator, closing the RViz window is enough). All of this is also possible with single ROS commands: docs/4_ROS_USAGE.md
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
[ -e /opt/patrol/installed ] || bash "$HERE/install.sh"
WHAT=${1:-start}
if [ "$WHAT" = start ] && [ -e /etc/systemd/system/patrol.service ]; then
  sudo systemctl restart patrol; echo "started; messages follow (Ctrl+C stops only this display)"; exec journalctl -u patrol -f -n 20
fi
case $WHAT in
  # rviz:=true opens RViz together with the robot software; start_at_origin:=true: the simulated start position is known
  start) CMD='ros2 launch patrol_robot_bringup robot.launch.py sim:=true rviz:=true mode:=navigation start_at_origin:=true
              map:=$(ros2 pkg prefix --share patrol_robot_navigation)/maps/sim_map.yaml'
         echo "In RViz: click \"Nav2 Goal\", then a point on the map. Before that, in a second terminal:"
         echo "    patrol ros2 service call /patrol/enable_auto std_srvs/srv/Trigger";;
  map)   CMD='ros2 launch patrol_robot_bringup robot.launch.py sim:=true rviz:=true mode:=mapping drive:=true';;
  view)  CMD='ros2 launch patrol_robot_bringup view.launch.py';;
  check) CMD='ros2 run patrol_stm_bridge check_config';;
  *) sed -n '2,10s/^# \{0,1\}//p' "$0"; exit 1;;
esac
exec patrol bash -c "$(echo "$CMD" | tr '\n' ' ')"
