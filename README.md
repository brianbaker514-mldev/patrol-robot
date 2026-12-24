# Patrol robot - ROS 2 Jazzy navigation (V0.9, simulation-tested, NOT yet tested on hardware)

| Read | Who |
|---|---|
| `docs/1_STM32_INTERFACE_REQUEST.md` | STM32 team: 8 questions and 4 required behaviours |
| `docs/2_RESEARCHER_GUIDE.md` | Researcher: install, bench test, calibration, mapping, navigation |
| `docs/3_TEST_REPORT.md` | What was tested, results, estimates for the real robot, limits |

## Data flow
```
RPLIDAR -> /scan_raw -> laser_odometry (+ gyro) -> /odom, odom->base_link, /scan (motion-corrected)
/scan + map -> AMCL -> map->odom
goal -> Nav2 planner -> controller -> smoother -> collision monitor -> /cmd_vel
/cmd_vel -> supervisor (modes, faults) -> /cmd_vel_safe -> stm_bridge -> RS232 X/Y vector -> STM32
remote --Zigbee--> STM32   (does not pass through the Pi)
```

## Packages (`src/`)
| Package | Purpose |
|---|---|
| patrol_stm_bridge | Velocity to X/Y vector, serial link, `vector_probe`, `motion_test` |
| patrol_imu_cmp10a | CMP10A driver, `imu_configure` (one-time set-up) |
| patrol_laser_odometry | LiDAR + gyro odometry, scan motion correction (C++) |
| patrol_safety | Supervisor: INHIBITED / MANUAL / AUTO / FAULT |
| patrol_robot_description | Robot model; dimensions in one YAML file |
| patrol_robot_navigation | SLAM Toolbox and Nav2 settings, simulator map |
| patrol_robot_bringup | Launch file, `robot.yaml`, udev rules |
| patrol_robot_simulation | Simulator, simulated operator, automatic evaluation |
| third_party/sllidar_ros2 | SLAMTEC driver 1.0.1, commit 34300099 (BSD), unmodified |

## Assumptions to replace
Everything not confirmed on the real hardware is marked `REPLACE-WITH-REAL` in the code, with a kind:
`protocol` (ask the STM32 team), `values` (measure on the robot), `check` (compare with the label or manual).
```bash
grep -rn REPLACE-WITH-REAL src deploy scripts
```

## Try it in simulation (no GPU or Gazebo needed)
```bash
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=mapping          # terminal 1
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger                      # terminal 2
ros2 run patrol_robot_simulation drive_mapping
ros2 run nav2_map_server map_saver_cli -f ~/maps/sim

M=$(ros2 pkg prefix --share patrol_robot_navigation)/maps/sim_map.yaml
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=navigation start_at_origin:=true map:=$M
ros2 run patrol_robot_simulation evaluate goals --n 10
ros2 run patrol_robot_simulation evaluate faults
```
View in the VM: `ros2 launch nav2_bringup rviz_launch.py`
