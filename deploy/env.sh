# Loads ROS and this project. The command "patrol" and the automatic start do this for you.
if [ ! -f /opt/ros/jazzy/setup.bash ]; then return 0 2>/dev/null || exit 0; fi       # not inside /opt/patrol: nothing to load
source /opt/ros/jazzy/setup.bash
[ -f ~/patrol_ws/install/setup.bash ] && source ~/patrol_ws/install/setup.bash
# The network layer ("DDS"). Must be the same on all computers. Alternative: rmw_fastrtps_cpp (the ROS default).
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
# Computers with the same number (0-101) see each other. A second robot in the same network: give it and its laptop another.
export ROS_DOMAIN_ID=42
# Laptop alone, without robot, and problems with the network: ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST keeps ROS inside it.
