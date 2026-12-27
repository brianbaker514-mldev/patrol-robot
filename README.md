# Patrol robot - ROS 2 Jazzy navigation (V0.9, simulation-tested, NOT yet tested on hardware)

## Install without internet
1. On a computer with internet: GitHub page > **Code** > **Download ZIP** (about 1.4 GB). Nothing else is needed.
2. Copy the ZIP to the laptop VM (Ubuntu 22.04 or 24.04 Desktop) and to the Raspberry Pi (64-bit). **Extract the whole ZIP there.**
3. In the extracted folder, open a terminal:
```bash
bash install.sh       # installs everything: ROS 2, Nav2, SLAM, RViz, compiler, this project. Your system's packages stay unchanged
bash run.sh           # laptop: simulator + RViz, no robot needed
```
Free disk space needed, besides ZIP and folder: 9 GB on the laptop, 7 GB on the Pi. Next: `docs/2_RESEARCHER_GUIDE.md`.

## Documents

| Read | Who |
|---|---|
| `docs/1_STM32_INTERFACE_REQUEST.md` | The STM32 messages of the existing robot, and what is still assumed |
| `docs/2_RESEARCHER_GUIDE.md` | Researcher: install, bench test, calibration, mapping, navigation |
| `docs/3_TEST_REPORT.md` | What was tested, results, estimates for the real robot, limits |
| `docs/4_ROS_USAGE.md` | Everyone: daily ROS 2 commands for this robot |
| `docs/5_ADAPTING.md` | Developers: other robots, sensors, tasks; decisions and their alternatives |
| **`docs/6_COMPLETE_GUIDE.pdf`** | Everyone: the complete book. Understand, build, install, operate, change, second robot, troubleshooting, reference. Source: `docs/guide`, made by `scripts/build_guide.sh` |
| `docs/7_RVIZ_AND_SIMULATOR.md` | Everyone: RViz colours, goals, several points, obstacles, first checks on the Pi |
| `docs/guide/37_questions.md` | Everyone: practical questions. Glass walls, people behind the robot, restricted areas, connecting the laptop (also chapter 37 of the PDF) |
| `docs/manuals/index.html` | Complete ROS 2 Jazzy and Nav2 manuals, offline. Open in a browser |

## Data flow
```
RPLIDAR -> /scan_raw -> laser_odometry (+ gyro) -> /odom, odom->base_link, /scan (motion-corrected)
/scan + map -> AMCL -> map->odom
goal -> Nav2 planner -> controller -> smoother -> collision monitor -> /cmd_vel
/cmd_vel -> supervisor (modes, faults) -> /cmd_vel_safe -> stm_bridge -> "you are here, drive there" -> STM32
remote --Zigbee--> STM32   (does not pass through the Pi)
```

## Packages (`src/`)
| Package | Purpose |
|---|---|
| patrol_stm_bridge | Speed command to a target just ahead, serial link, `stm_test`, `check_config` |
| patrol_imu_cmp10a | CMP10A driver, `imu_configure` (one-time set-up) |
| patrol_laser_odometry | LiDAR + gyro odometry, scan motion correction (C++) |
| patrol_safety | Supervisor: INHIBITED / MANUAL / AUTO / FAULT |
| patrol_robot_description | Robot model; dimensions in one YAML file |
| patrol_robot_navigation | SLAM Toolbox and Nav2 settings, simulator map, `import_old_map`, `patrol_route` |
| patrol_robot_bringup | Launch file, `robot.yaml`, udev rules |
| patrol_robot_simulation | Simulator, simulated operator, automatic evaluation |
| patrol_example_robot | **Example of another robot:** board that accepts wheel speeds (bridge and Arduino program), wheel odometry, own node, mission |
| third_party/sllidar_ros2 | SLAMTEC driver 1.0.1, commit 34300099 (BSD), unmodified |

## Assumptions to replace
Everything not confirmed on the real hardware is marked `REPLACE-WITH-REAL` in the code, with a kind:
`values` (measure on the robot), `check` (compare with the label or manual).
```bash
grep -rn REPLACE-WITH-REAL src deploy scripts
```

## Settings
Hardware settings are in `~/patrol_config.ini` (template: `deploy/config.ini`). They are read at every start, no
compiling. Values in it win over the YAML files. The simulator uses only its `[robot]` section.

## The folder `offline/`
Everything `install.sh` needs, as ordinary Git files, because GitHub's "Download ZIP" leaves out Git LFS files and submodules:
| Folder | Content |
|---|---|
| `apt/amd64`, `apt/arm64`, `apt/all` | Ubuntu and ROS packages for the laptop, the Pi, and both |
| `base` | A small Ubuntu 24.04 for each processor |
| `prebuilt/arm64` | The two C++ packages compiled for the Pi. Used only if they belong to exactly this source; otherwise the Pi compiles them |
| `SHA256SUMS` | Checked before the installation |

Author, with internet and Docker: `scripts/make_offline_bundle.sh` renews it, `scripts/verify_zip.sh` tests ZIP and installation.
Do not add `*.deb` to `.gitignore`, and do not use Git LFS here.

## Try it in simulation (no GPU or Gazebo needed)
```bash
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=mapping drive:=true     # terminal 1: drives by itself
mkdir -p ~/maps && ros2 run nav2_map_server map_saver_cli -f ~/maps/sim                  # terminal 2, after the drive

M=$(ros2 pkg prefix --share patrol_robot_navigation)/maps/sim_map.yaml
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=navigation start_at_origin:=true map:=$M
ros2 run patrol_robot_simulation evaluate goals --n 10
ros2 run patrol_robot_simulation evaluate faults
```
Add `rviz:=true` to see it, or start RViz alone: `ros2 launch patrol_robot_bringup view.launch.py`
