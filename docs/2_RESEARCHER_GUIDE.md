# Researcher guide

Do the steps in order. **Do not continue past a STOP line until it passes.**
Before each test: `~/patrol_ws/scripts/record_test.sh NAME` in a second terminal, Ctrl+C at the end.
Send the folder `~/patrol_reports` back to the developer if site rules allow it; otherwise fill in the
results table at the end.

## 0. Hardware check (power off)
1. Read the LiDAR label. Expected S2 (model S2M1). If it is another model, **STOP** and send a photo.
2. **LiDAR power:** the S2 draws about 1.5 A at start-up; all Pi 4 USB ports together supply 1.2 A.
   Use a powered USB hub or a separate 5 V supply (4.9-5.2 V, 2 A or more).
3. RS232: use a USB-RS232 adapter. Never connect RS232 to the Pi's GPIO pins.
4. Emergency stop: must cut motor power directly. No E-stop: **STOP**, do not drive autonomously.
5. Measure the robot; edit `src/patrol_robot_description/config/robot_dimensions.yaml`.
   `lidar_x` is measured from the point the robot turns around, not from the front.

## 1. Install (no internet)
Pi: Ubuntu Server 24.04 64-bit. VM: Ubuntu 24.04. Do not update them. The same command on both:
```bash
cd /media/$USER/*/PatrolRobot_Offline      # the USB drive (Ubuntu Server: mount it first)
sudo bash install.sh
sudo reboot
```
Pass: it ends with `DONE`. It installs everything, sets the clock and the network address
(Pi `192.168.10.20`, VM `192.168.10.10`), and on the Pi starts the software at every boot.
In VMware set the network adapter to **Bridged**, not NAT, or ROS 2 cannot find the robot.
Clock check: `chronyc tracking` in the VM shows a system time offset below 0.01 s.

**Automatic start on the Pi:** until step 5 has passed, nothing is sent to the STM32. Without a map only the
sensors run. With `~/maps/site.yaml` navigation runs, but the robot waits for an operator (step 8).
**For steps 2-8 stop it first**, because only one copy can run: `sudo systemctl stop patrol`

**Device names:** follow the comments in `/etc/udev/rules.d/99-patrol.rules` (installed with default USB sockets).
Pass: `ls -l /dev/patrol_*` shows lidar, imu, stm32.

## 2. IMU set-up (once)
The CMP10A leaves the factory at 9600 baud, 10 Hz: too slow.
```bash
ros2 run patrol_imu_cmp10a imu_configure --port /dev/patrol_imu
```
Pass: "now 100 Hz at 115200 baud". Mount it flat, away from motors.

## 3. Sensors only (motors off)
```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=sensors
```
| Check | Command | Pass |
|---|---|---|
| LiDAR | `ros2 topic hz /scan` | 9.5-10.5 Hz |
| Odometry | `ros2 topic hz /odom` | about 50 Hz |
| Matching | `ros2 topic echo --once /odom/health` | inliers > 0.8, lost_scans 0 |
| Gyro sign | turn robot left by hand, `ros2 topic echo /odom --field twist.twist.angular.z` | positive; else set `gyro_z_sign: -1.0` |
| LiDAR direction | RViz, fixed frame `odom`; put a box in front | appears on +X (red axis); else set `lidar_yaw` (often 3.1416) |
| Motion | push 1.00 m forward by hand; `ros2 topic echo /odom --field pose.pose.position` | x grows by 0.97-1.03 |
| Turning | turn by hand a full circle | walls in RViz stay sharp, not doubled |

If walls smear only while turning, set `beam_time_reversed: false` and repeat. Keep the sharper one.
**STOP** if any check fails.

## 4. STM32 link (wheels OFF the ground)
Set codec, baud and axes in `src/patrol_robot_bringup/config/robot.yaml` from the STM32 team's answers.
Stop the launch, then:
```bash
ros2 run patrol_stm_bridge vector_probe --port /dev/patrol_stm32 --x 100 --y 0      # forward
ros2 run patrol_stm_bridge vector_probe --port /dev/patrol_stm32 --x 0 --y 100      # left turn
ros2 run patrol_stm_bridge vector_probe --port /dev/patrol_stm32 --x 100 --y 0 --no-stop
```
The third command goes silent without sending "stop". **The wheels must stop by themselves within 0.5 s.**
Repeat, and pull the RS232 cable while they turn. **STOP** if they keep turning: the STM32 watchdog is
missing, and autonomous driving is not safe.

## 5. Remote and emergency stop (wheels OFF the ground)
| Test | Pass |
|---|---|
| Hold the remote while `vector_probe --seconds 5` runs | Remote wins at once |
| Switch the remote off while driving with it | Stops within 0.5 s |
| Press E-stop while the wheels turn, then release it | Stops; does NOT restart by itself |

**STOP** if any fails. If all of steps 4 and 5 passed, allow the automatic start to use the STM32:
`touch ~/.patrol_stm32_ok` (delete this file to forbid it again).

## 6. Calibration (on the floor, 1.5 m free all round)
Start `mode:=sensors`, then:
```bash
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger
ros2 run patrol_stm_bridge motion_test --x 150 --y 0 --seconds 2
ros2 run patrol_stm_bridge motion_test --x 0 --y 150 --seconds 3
```
Use `--codec ascii` if that is your format. Repeat each 3 times, also with negative values. Enter the
printed `units_per_mps` and `turn_gain_m` in `robot.yaml`. Find the smallest value that moves the robot
and enter it as `min_magnitude` in m/s.
If the robot cannot turn on the spot, tell the developer: the path planner settings must change.

## 7. Mapping with the remote
```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=mapping
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger
```
Mark the start position on the floor. Drive slowly (below 0.3 m/s), through every room, and finish at the start.
```bash
mkdir -p ~/maps && ros2 run nav2_map_server map_saver_cli -f ~/maps/site
```
Pass: walls single and straight; three measured room lengths agree within 5 cm.

## 8. Autonomous driving (flat floor, NO stairs nearby, one person at the E-stop)
```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=$HOME/maps/site.yaml
```
1. RViz in the VM: `ros2 launch nav2_bringup rviz_launch.py`. Click **2D Pose Estimate** at the robot's position.
2. `ros2 service call /patrol/enable_auto std_srvs/srv/Trigger`. If refused, the answer says why.
3. Click **Nav2 Goal** 1 m ahead. Then 3 m, then around a corner, then through a door.
4. 30 goals; measure the final position with a tape at 10 of them.
5. Soft box (not a person) 1 m ahead in the path: must stop or go round, never touch. 10 times.
6. While driving: take over with the remote; cover the LiDAR; `ros2 service call /patrol/stop std_srvs/srv/Trigger`.

First runs: set `max_speed: 0.15` for `/patrol_supervisor` in `robot.yaml`; raise it after step 5 passes.
Pi load during a run: `top` (idle must stay above 25 %) and `cat /sys/class/thermal/thermal_zone0/temp` (below 80000 = 80 C).

## Messages
| Message | Meaning |
|---|---|
| no localization (map->odom) | Click 2D Pose Estimate |
| commanded but not moving | Blocked, motors off, or remote active |
| moving opposite to the command | X/Y settings wrong: step 4 |
| already running | Second start refused: `systemctl status patrol` |
| FAULT | Remove the cause, call `/patrol/stop`, then `/patrol/enable_auto` |

Known blind spots: the LiDAR sees only one height. Table tops, low objects, glass and **stairs** are not seen.

## Results to return
| Item | Value |
|---|---|
| LiDAR label / Pi RAM / STM32 baud and format | |
| /scan Hz, /odom Hz, inliers, compute_ms | |
| Pushed 1.00 m shows | |
| Wheels stop after silence / cable pull (s) | |
| units_per_mps, turn_gain_m, min_magnitude, first motion (ms), coasting (m) | |
| Room lengths: tape / map | |
| Goals reached / 30, errors at 10 goals (cm) | |
| Box test: contacts / 10, smallest gap (cm) | |
| Pi idle %, temperature | |
