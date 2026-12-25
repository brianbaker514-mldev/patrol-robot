#!/usr/bin/env bash
# Started by patrol.service at boot. Chooses what is safe to run:
#   no ~/maps/site.yaml        -> sensors and odometry only
#   ~/maps/site.yaml exists    -> navigation (still INHIBITED until an operator enables AUTO)
#   no ~/.patrol_stm32_ok      -> nothing at all is sent to the STM32 (guide steps 4-5 not passed yet)
if pgrep -f 'python[0-9.]* .*main_\.py' >/dev/null; then
  echo "the old program main_.py is running and uses the same LiDAR and STM32: stop it first"; exit 1
fi
source ~/patrol_ws/deploy/env.sh
ARGS=(mode:=sensors)
[ ! -f ~/maps/site.yaml ] || ARGS=(mode:=navigation "map:=$HOME/maps/site.yaml")
[ -f ~/.patrol_stm32_ok ] && ARGS+=(stm:=true) || ARGS+=(stm:=false)
echo "starting: ${ARGS[*]}"
exec ros2 launch patrol_robot_bringup robot.launch.py "${ARGS[@]}"
