# Sourced from ~/.bashrc on the Pi and in the VM. The domain ID must be the same on both.
source /opt/ros/jazzy/setup.bash
[ -f ~/patrol_ws/install/setup.bash ] && source ~/patrol_ws/install/setup.bash
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export ROS_DOMAIN_ID=42
