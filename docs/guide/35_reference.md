# Reference

## Launch arguments

`ros2 launch patrol_robot_bringup robot.launch.py name:=value …`

| Name | Values, **default** | Meaning |
|---|---|---|
| `mode` | **sensors**, mapping, navigation | Only drivers / make a map / drive with a map |
| `map` | file | Needed for `mode:=navigation`. Complete path |
| `sim` | true, **false** | Simulator instead of the real devices |
| `stm` | **true**, false | false = the port of the motor board is not opened |
| `bridge` | **patrol_stm_bridge/bridge_node** | package/program of the bridge |
| `odometry` | **laser**, wheels | Source of `/odom` |
| `start_at_origin` | true, **false** | The robot stands at (0, 0) of the map |
| `rviz` | true, **false** | Open RViz too |
| `drive` | true, **false** | Simulator with mapping: drives by itself |
| `robot_config` | file | Another file instead of `robot.yaml` |
| `sim_params` | `"{name: value}"` | Parameters of the simulator, chapter 15 |

`ros2 launch patrol_robot_bringup view.launch.py` opens only RViz.

## Programs

| Command `ros2 run …` | Purpose | Chapter |
|---|---|---|
| `patrol_stm_bridge check_config` | Check the settings file | 10 |
| `patrol_stm_bridge stm_test ask / forward / left / right / stop` | Bench test of the STM32 | 14 |
| `patrol_imu_cmp10a imu_configure` | IMU to 100 Hz, once | 13 |
| `patrol_robot_navigation patrol_route` | Drive or record a route | 19 |
| `patrol_robot_navigation import_old_map` | Convert an old bitmap map | 18 |
| `patrol_example_robot speed_bridge` | Bridge for the example board | 14 |
| `patrol_example_robot battery_watch` | Stops at low voltage | 28 |
| `patrol_example_robot visit` | Mission with a task at each point | 29 |
| `patrol_robot_simulation evaluate …` | Automatic tests | 15 |

## Topics

| Topic | Type | From → to | Rate |
|---|---|---|---|
| `/scan_raw` | `sensor_msgs/LaserScan` | LiDAR driver → laser_odometry | 10 |
| `/scan` | `sensor_msgs/LaserScan` | laser_odometry → AMCL, SLAM, costmaps, collision monitor, supervisor | 10 |
| `/imu/data` | `sensor_msgs/Imu` | IMU → laser_odometry or EKF | 100 |
| `/odom` | `nav_msgs/Odometry` | laser_odometry or EKF → Nav2, bridge, supervisor | 50 |
| `/odom/health` | `diagnostic_msgs/DiagnosticStatus` | laser_odometry → supervisor | 10 |
| `/wheel/odom` | `nav_msgs/Odometry` | speed_bridge → EKF | 20 |
| `/map` | `nav_msgs/OccupancyGrid` | map_server or SLAM → all | once, or every 3 s |
| `/initialpose` | `geometry_msgs/PoseWithCovarianceStamped` | RViz → AMCL | by hand |
| `/amcl_pose` | `geometry_msgs/PoseWithCovarianceStamped` | AMCL | while moving |
| `/goal_pose` | `geometry_msgs/PoseStamped` | any → bt_navigator | by hand |
| `/plan` | `nav_msgs/Path` | planner → RViz | 1 |
| `/cmd_vel_nav` | `geometry_msgs/TwistStamped` | controller → velocity_smoother | 20 |
| `/cmd_vel_smoothed` | `geometry_msgs/TwistStamped` | velocity_smoother → collision_monitor | 20 |
| `/cmd_vel` | `geometry_msgs/TwistStamped` | collision_monitor → supervisor | 20 |
| `/cmd_vel_safe` | `geometry_msgs/TwistStamped` | supervisor → bridge | 20 |
| `/patrol/mode` | `std_msgs/String` | supervisor → bridge, missions | 5 and at changes; stored |
| `/patrol/status` | `diagnostic_msgs/DiagnosticStatus` | supervisor → you | 5 |
| `/patrol/light` | `std_msgs/Bool` | you → STM32 bridge | by hand |
| `/stm/status` | `diagnostic_msgs/DiagnosticStatus` | bridge → supervisor, you | 10 |
| `/local_costmap/costmap`, `/global_costmap/costmap` | `nav_msgs/OccupancyGrid` | costmaps → RViz | 2, 1 |
| `/particle_cloud` | `nav2_msgs/ParticleCloud` | AMCL → RViz | while moving |
| `/sim/fault`, `/sim/obstacle`, `/sim/remote` | `String`, `Point`, `TwistStamped` | you → simulator | by hand |
| `/sim/ground_truth` | `nav_msgs/Odometry` | simulator → evaluate | |

## Services and actions

| Name | Type | Purpose |
|---|---|---|
| `/patrol/enable_auto` | `std_srvs/srv/Trigger` | Allow autonomous driving |
| `/patrol/enable_manual` | `std_srvs/srv/Trigger` | Drive with the remote |
| `/patrol/stop` | `std_srvs/srv/Trigger` | Stop, and clear a fault |
| `/map_server/load_map` | `nav2_msgs/srv/LoadMap` | Another map while running |
| `/global_costmap/clear_entirely_global_costmap`, `/local_costmap/clear_entirely_local_costmap` | `nav2_msgs/srv/ClearEntireCostmap` | Forget old obstacles |
| `/navigate_to_pose` (action) | `nav2_msgs/action/NavigateToPose` | One goal |
| `/navigate_through_poses` (action) | `nav2_msgs/action/NavigateThroughPoses` | Several goals without stopping |
| `/follow_waypoints` (action) | `nav2_msgs/action/FollowWaypoints` | Several goals with a stop |

## Frames

`map → odom` from AMCL or SLAM Toolbox; `odom → base_link` from `laser_odometry` or the EKF; `base_link → laser`, `base_link → imu_link` from the robot model, fixed.

## Parameters of the own programs

Set them in `robot.yaml` below the node name. Those marked with * come from `~/patrol_config.ini`.

**/stm_bridge** (STM32)

| Name | Default | Unit |
|---|---|---|
| `port` * | /dev/SGUTTL | |
| `baud` * | 19200 | |
| `rate` * | 10.0 | per second |
| `max_lead` * | 0.5 | m |
| `max_turn` * | 0.6 | rad |
| `command_timeout` * | 0.25 | s |
| `hold_in_manual` * | true | |

**/stm_bridge** (speed_bridge): `port` *, `baud` *, `command_timeout` * and `wheel_separation` 0.25 m.

**/imu_cmp10a**: `port` *, `baud` *, `upside_down` *, `frame_id` imu_link.

**/laser_odometry**

| Name | Default | Meaning |
|---|---|---|
| `lidar_x`, `lidar_y`, `lidar_yaw` * | | From `[robot]` |
| `gyro_z_sign` * | 1.0 | |
| `beam_time_reversed` * | true | |
| `view_degrees` * | 360.0 | |
| `max_rate` | 50.0 | `/odom` messages per second at most |
| `output_beams` | 720 | Points in `/scan` |
| `range_min`, `range_max` | 0.15, 16.0 | m |
| `odom_frame`, `base_frame` | odom, base_link | |

**/patrol_supervisor**

| Name | Default | Meaning |
|---|---|---|
| `max_speed` * | 0.35 | m/s, hard limit |
| `max_yaw_rate` * | 1.2 | rad/s, hard limit |
| `scan_age` | 0.35 | s |
| `odom_age` | 0.25 | s |
| `cmd_age` | 0.30 | s |
| `localization_age` | 1.5 | s |
| `bridge_age` | 0.5 | s |
| `unexpected_speed`, `unexpected_yaw`, `unexpected_time` | 0.08, 0.25, 0.6 | "Somebody else drives" |
| `disagree_time` | 1.2 | s, "commanded but not moving" |
| `settle_time` | 0.8 | s after a stop |

**battery_watch**: `minimum` 21.0, `seconds` 5.0.

The parameters of Nav2 and SLAM Toolbox are explained in the files `nav2.yaml` and `slam.yaml`, printed in the appendix, and completely in the offline manuals.

## Files and folders

| Place | Content |
|---|---|
| `~/patrol_config.ini` | Settings of your robot |
| `~/maps/site.yaml`, `.pgm` | Map of the automatic start |
| `~/.patrol_stm32_ok` | Exists = the automatic start may use the motor board |
| `~/patrol_reports/` | Records |
| `~/patrol_ws/` | Project |
| `/opt/patrol/ubuntu/` | Private Ubuntu 24.04 with ROS |
| `/opt/patrol/install.log` | Text of the installation |
| `/opt/patrol/uninstall` | Removes the software |
| `/etc/systemd/system/patrol.service` | Automatic start (robot) |

## Fixed numbers

| | |
|---|---|
| `ROS_DOMAIN_ID` | 42 |
| Middleware | CycloneDDS |
| Robot, laptop | 192.168.10.20, 192.168.10.10 |
| ROS, Nav2, SLAM Toolbox | Jazzy, 1.3.14, 2.8.5 |
