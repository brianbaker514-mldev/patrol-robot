# Using this project for another robot, sensor or task

The project is built in stations. Each station talks to the next one only through a ROS topic. To adapt it, replace one
station and keep its topics; the others do not notice.

```
LiDAR driver --/scan_raw--> laser_odometry --/odom, /scan, TF odom->base_link--> AMCL or SLAM, Nav2
IMU driver ---/imu/data--->        |                                                 |
                                   v                                             /cmd_vel
                          /odom/health --> patrol_supervisor <-----------------------+
                                                 | /cmd_vel_safe, /patrol/mode
                                                 v
                                             stm_bridge <--serial--> motor controller
```

## 1. What to change for what
| You have | Change | Where |
|---|---|---|
| The same robot type, other size | `[robot]` | `~/patrol_config.ini` |
| Another RPLIDAR | `model`, `port`, `lidar_*` | `~/patrol_config.ini` |
| A LiDAR of another make | Its ROS driver, publishing `sensor_msgs/LaserScan` on `/scan_raw` | `robot.launch.py`, node `sllidar_node` |
| Another IMU | A driver that publishes `sensor_msgs/Imu` on `/imu/data` | `robot.launch.py`, node `imu_cmp10a` |
| Another motor controller | A new bridge, section 2 | `patrol_stm_bridge` |
| Wheel encoders usable in ROS | Optional: `robot_localization` in place of `laser_odometry` | header of `laser_odometry_node.cpp` |
| A robot that moves sideways (omni) | Motion model, controller, y speeds, bridge | `nav2.yaml`, section 3 |
| A car-like robot | Planner, controller | `nav2.yaml`, section 3 |
| Another speed | All speeds and accelerations together, section 4 | |
| Another building | Only a new map and a new route | guide step 7 |
| Another IP network | `PATROL_IP=...`, `deploy/chrony_*.conf` | header of `install.sh` |
| A second robot in the same network | Another `ROS_DOMAIN_ID` (0-101) on robot and laptop | `deploy/env.sh` |
| Another task at the points (photo, door check) | Add it after "point reached" | `scripts/patrol_route` in `patrol_robot_navigation` |

## 2. Another motor controller
The bridge is the only program that knows the hardware. A complete, simulator-tested example for a board that accepts speeds
is the package `patrol_example_robot` (bridge, board program, simulator: `bridge:=patrol_example_robot/speed_bridge`). Rules:

| Rule | Why |
|---|---|
| Listen to `/cmd_vel_safe` (m/s, rad/s), never to `/cmd_vel` | Only this topic has passed the supervisor |
| Drive only while `/patrol/mode` is `AUTO` | Otherwise the remote and the Pi fight |
| No command for 0.25 s = stop | A crashed program must not leave the robot driving |
| Publish `/stm/status` with `connected` = 1 only while the controller **answers** | The supervisor stops the robot when it becomes 0 |
| Send "stop" at the start and at the end of the program | An old command may still be active |

**A controller that accepts speeds** (most ROS base boards) is simpler than this one: leave out the class `Lead`, and send in
`tick()` directly. For two driven wheels with the distance `b` between them:
```python
left, right = v - w * b / 2, v + w * b / 2        # m/s at the wheel; divide by the wheel radius for rad/s
```
**A controller that accepts target points** (like the STM32 here): keep `Lead`, change only `encode()` and `ReplyParser` in
`stm_protocol.py`. Change `messages()`, `answer()` and `firmware()` in the simulator (`sim_node.py`) too, then everything can
be tried without the robot. Write the byte examples of the manual into `test/test_stm_protocol.py`.

## 3. Another way of moving
| Robot | `robot_model_type` (amcl) | Planner | Controller | Also |
|---|---|---|---|---|
| Two driven wheels, tracks | Differential | Navfn | Regulated Pure Pursuit | as delivered |
| Mecanum / omni | Omni | Navfn | MPPI with `motion_model: Omni`, or DWB | y values in `velocity_smoother`; the bridge must send y |
| Car-like | Differential | SmacPlannerHybrid | Regulated Pure Pursuit, `use_rotate_to_heading: false` | `minimum_turning_radius`; no "spin" recovery |

## 4. Another speed
Change these together, then repeat guide step 8 with the box:
1. `max_speed` in `~/patrol_config.ini`; above 0.35 also the limit in `site_config.py` (`KEYS`).
2. `nav2.yaml`: `desired_linear_vel`, `max_velocity`, `max_accel`, `max_decel`.
3. Stopping distance: about `speed x 0.3 s + speed x speed / (2 x braking)`. `time_before_collision`, `max_lead` and the size of the local
   costmap must fit to it. Example: 1 m/s with 0.8 m/s2 braking needs 0.9 m.
4. Above about 0.7 m/s the LiDAR at 10 Hz becomes the limit: 7 cm between two scans.

## 5. Decisions and their alternatives
| Decision | Reason | Take the alternative when |
|---|---|---|
| ROS 2 Jazzy in a private folder (`/opt/patrol`) | Works on Ubuntu 22, 24 and Raspberry Pi OS without touching them | All computers run Ubuntu 24.04 and have internet: normal apt installation |
| Package files in Git | "Download ZIP" is the only way in; Git LFS files are missing in it | Internet exists: remove `offline/`, use apt |
| Odometry from LiDAR + gyro | The STM32's own position is overwritten by each message | Long empty corridors or halls without walls within 16 m: wheel encoders are needed |
| AMCL on a finished map | Low CPU, proven | The building changes all the time: SLAM Toolbox `mode: localization` |
| Regulated Pure Pursuit | Low CPU, keeps to the route | Many moving people and a stronger computer: MPPI |
| "Stop" = target at the present position | The STM32 has no stop command | The STM32 program gets one: send it in `Bridge.hold()` |
| Own small simulator, not Gazebo | No graphics card, tests the real serial bytes, small | 3D sensors, stairs, slopes: Gazebo |
| CycloneDDS (`RMW_IMPLEMENTATION` in `env.sh`) | Stable on one cable without internet | Mixing with robots that use Fast DDS: `rmw_fastrtps_cpp` on all |

## 6. Changing code on a computer without internet
Python, YAML and launch files: edit in `~/patrol_ws/src`, start again. New files, `setup.py`, `CMakeLists.txt` or C++:
```bash
patrol                                   # terminal with ROS
cd ~/patrol_ws && colcon build --symlink-install && source install/setup.bash
python3 -m pytest -q src --ignore=src/third_party
```
Additional Ubuntu or ROS packages need a computer with internet once: add the name to `scripts/packages.txt` (both computers) or
`packages_vm.txt` (laptop), run `scripts/make_offline_bundle.sh`, bring the new ZIP. Python packages from pip are not used on
purpose: they can conflict with the versions ROS was built for.
