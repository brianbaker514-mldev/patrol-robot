# Researcher guide

Do the steps in order. **Do not continue past a STOP line until it passes.**
Before each test: `~/patrol_ws/scripts/record_test.sh NAME` in a second terminal, Ctrl+C at the end.
Send the folder `~/patrol_reports` back to the developer if site rules allow it; otherwise fill in the
results table at the end.

RViz, simulator, and three checks for the Pi right after installing: `docs/7_RVIZ_AND_SIMULATOR.md`. Everything in detail: `docs/6_COMPLETE_GUIDE.pdf`.
**Read `docs/guide/37_questions.md` before mapping**: glass walls, the person behind the robot, restricted areas, connecting the laptop.

## 0. Hardware check (power off)
1. Read the LiDAR label. Expected S2 (model S2M1). If it is another model, set `model` in
   `~/patrol_config.ini` (step 1) and send a photo: only S2 data was simulated.
2. **LiDAR power:** the S2 draws about 1.5 A at start-up; all Pi 4 USB ports together supply 1.2 A.
   Use a powered USB hub or a separate 5 V supply (4.9-5.2 V, 2 A or more).
3. Keep the present wiring to the STM32 (`/dev/SGUTTL`) and to the LiDAR (`/dev/SGULIDAR`).
4. Emergency stop: must cut motor power directly. No E-stop: **STOP**, do not drive autonomously.
5. Measure the robot; enter the values in `~/patrol_config.ini`, section `[robot]`.
   `lidar_x` is measured from the point the robot turns around, not from the front.

## 1. Install (no internet)
**On the Pi, stop the old program first** (`main_.py`), also its automatic start: both programs would use the same LiDAR and
STM32. Its files are not changed.

Your present systems stay. The same command works on:

| Computer | System | Free disk space, besides ZIP and extracted folder |
|---|---|---|
| Laptop VM | Ubuntu 22.04 or 24.04 Desktop | 9 GB |
| Raspberry Pi 4 | Raspberry Pi OS (Raspbian) 64-bit, or Ubuntu 24.04 | 7 GB |

On the Pi, `uname -m` must show `aarch64`. If it shows `armv7l`, add the line `arm_64bit=1` to `/boot/firmware/config.txt`
(older systems: `/boot/config.txt`) and restart.

1. Copy the ZIP file to the computer. Extract **all of it** (right click > Extract Here). Do not extract it on Windows.
2. Open the extracted folder, right click on an empty place > **Open in Terminal**:
```bash
bash install.sh
```
3. Enter your password. Wait for `DONE` (laptop 5-10 minutes, Pi 15-60 minutes). Then restart the computer.
4. Laptop: `bash run.sh` starts the simulator and RViz. The robot is not needed for that. To drive the simulated robot:
   - Second terminal: `patrol ros2 service call /patrol/enable_auto std_srvs/srv/Trigger`. It must answer `success=True`.
   - In RViz click **Nav2 Goal**, then press the mouse on a white place of the map, pull in the direction the robot shall
     look, and release. The robot drives there. In the panel "Navigation 2", *Localization: inactive* is normal.
   - Close RViz to end it. `bash run.sh map` shows how a map is made (about 3 minutes).

If it stops with a message: fix what the message says and run it again. The complete text is in `/opt/patrol/install.log`.
The ZIP and the extracted folder can be deleted after both computers are installed.

**Type `patrol` first.** ROS is installed in its own folder, `/opt/patrol`; the packages of your system are not changed.
`patrol` opens a terminal, marked `(patrol)`, in which all `ros2` commands of this guide work, also RViz. Leave it with
`exit`. Use a normal terminal for commands that start with `sudo`.
Remove everything again: `sudo bash /opt/patrol/uninstall` (your settings, maps and project files stay).

For the simulator any VMware network setting is fine, also **Host-only**. To reach the real robot, set the adapter to
**Bridged**, or ROS 2 cannot find it. The addresses are Pi `192.168.10.20`, VM `192.168.10.10`.
Clock check with the robot connected: `patrol chronyc tracking` in the VM shows a system time offset below 0.01 s.

**Automatic start on the Pi:** until step 5 has passed, nothing is sent to the STM32. Without a map only the
sensors run. With `~/maps/site.yaml` navigation runs, but the robot waits for an operator (step 8).
**For steps 2-8 stop it first**, because only one copy can run: `sudo systemctl stop patrol`

**All hardware settings are in one file: `~/patrol_config.ini`** (LiDAR model, ports, baud rates, robot
size, speed limit). Nothing has to be compiled after a change, and a reinstall keeps the file.
```bash
nano ~/patrol_config.ini                         # edit
ros2 run patrol_stm_bridge check_config          # check: shows the values and the STM32 bytes, sends nothing
sudo systemctl restart patrol                    # apply; the robot starts INHIBITED again
```

**Device names:** the old names are used. Pass: `ls -l /dev/SGU*` shows `SGULIDAR` and `SGUTTL`. If not (new SD card),
follow the comments in `/etc/udev/rules.d/99-patrol.rules`. The IMU is expected at `/dev/ttyUSB2`, as in the old program;
if it has another number, change `port` in section `[imu]`.

## 2. IMU set-up (once)
The old program did not use the IMU. It is worth connecting: the position gets better. As delivered it sends only 10 times
per second at 9600 baud. Without any IMU the software still runs, with the LiDAR alone.
```bash
ros2 run patrol_imu_cmp10a imu_configure --port /dev/ttyUSB2
```
Pass: "now 100 Hz at 115200 baud". Then set `baud = 115200` in section `[imu]`. (The old program expects 9600; it does
not read the IMU, so it still works.) Mount the IMU flat, away from motors.

## 3. Sensors only (motors off)
```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=sensors
```
| Check | Command | Pass |
|---|---|---|
| LiDAR | `ros2 topic hz /scan` | 9.5-10.5 Hz |
| Odometry | `ros2 topic hz /odom` | about 50 Hz (10 Hz without step 2) |
| Matching | `ros2 topic echo --once /odom/health` | inliers > 0.8, lost_scans 0 |
| Gyro sign | turn robot left by hand, `ros2 topic echo /odom --field twist.twist.angular.z` | positive; else set `gyro_z_sign = -1` |
| LiDAR direction | RViz, fixed frame `odom`; put a box in front | appears on +X (red axis); else change `lidar_yaw` (delivered: 3.1416; try 0) |
| Rear view | RViz: look for points that move with the robot | none; else set `view_degrees = 180` (the old program also used only the front half) |
| Motion | push 1.00 m forward by hand; `ros2 topic echo /odom --field pose.pose.position` | x grows by 0.97-1.03 |
| Turning | turn by hand a full circle | walls in RViz stay sharp, not doubled |

`gyro_z_sign`, `lidar_yaw`, `view_degrees` and `beam_time_reversed` are in `~/patrol_config.ini`.
If walls smear only while turning, set `beam_time_reversed = no` and repeat. Keep the sharper one.
**STOP** if any check fails.

## 4. STM32 link (wheels OFF the ground)
The message bytes are those of the old program. The old program has no stop command, so the Pi stops the robot with a
new target at its present position. This step proves that it works. Stop the launch, then:
```bash
ros2 run patrol_stm_bridge stm_test ask            # nothing moves; shows position, stop flag, battery
ros2 run patrol_stm_bridge stm_test forward        # 0.5 m
ros2 run patrol_stm_bridge stm_test left           # 30 degrees on the spot
ros2 run patrol_stm_bridge stm_test stop           # drives towards 1 m; "stop" is sent after 1 second
```
Pass: each of the last three ends with `PASS`, the wheels turned the right way, and after "stop" they stood at once.
Repeat `stop` 5 times. Then run `forward --metres 1` and pull the STM32 cable while the wheels turn: they will probably
continue to the target and stop there. Note how long.
**STOP** if `stop` fails even once: do not drive autonomously, and send the `stm_test_*.csv` files to the developer.
If only `left` fails, the robot may not be able to turn on the spot: also send the files.

## 5. Remote and emergency stop
| Test | Wheels | Pass |
|---|---|---|
| Use the remote while `stm_test forward --metres 2` runs | OFF the ground | Remote wins at once |
| Switch the remote off while driving with it | OFF the ground | Stops within 0.5 s |
| Press E-stop while the wheels turn, then release it | OFF the ground | Stops; does NOT restart by itself |
| Start `mode:=sensors`, enable MANUAL, drive 1 m with the remote, release it | on the floor | Smooth, and it does **not** drive back |

If the remote drives jerkily in the last test, set `hold_in_manual = no` in section `[stm32]` and repeat it.
**STOP** if any fails. If all of steps 4 and 5 passed, allow the automatic start to use the STM32:
`touch ~/.patrol_stm32_ok` (delete this file to forbid it again).

## 6. Short drive on the floor (2 m free all round, one person at the E-stop)
With the launch stopped, 3 times each; measure with a tape:
```bash
ros2 run patrol_stm_bridge stm_test forward --metres 1
ros2 run patrol_stm_bridge stm_test left --degrees 90
ros2 run patrol_stm_bridge stm_test stop
```
Write down the real distance, the real angle, the printed highest speed, and how far it rolled after "stop".
**The STM32 chooses the speed**; the Pi only holds back the target. If the robot moves faster than is safe, set
`max_lead = 0.20` in section `[stm32]`: shorter steps, and a shorter way if the cable fails.

## 7. Mapping with the remote
```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=mapping
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger
```
A new map is recommended, because it also shows changes in the building. To use the old map instead, see the end of this step.
Mark the start position on the floor. Drive slowly (below 0.3 m/s), through every room, and finish at the start.
```bash
mkdir -p ~/maps && ros2 run nav2_map_server map_saver_cli -f ~/maps/site
```
Pass: walls single and straight; three measured room lengths agree within 5 cm.

**Old map instead of a new one.** Converts the bitmap of the old program; the original is only read:
```bash
ros2 run patrol_robot_navigation import_old_map ~/PiCounter/floor4_lidarMap.bmp ~/maps/site
```
Then in step 8, after setting the position, the red LiDAR points must lie on the walls. If the map is a mirror image of
the building, do not use it and tell the developer.

## 8. Autonomous driving (flat floor, NO stairs nearby, one person at the E-stop)
```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=$HOME/maps/site.yaml
```
1. RViz in the VM: `ros2 launch patrol_robot_bringup view.launch.py`. Click **2D Pose Estimate** at the robot's position.
2. `ros2 service call /patrol/enable_auto std_srvs/srv/Trigger`. If refused, the answer says why.
3. Click **Nav2 Goal** 1 m ahead. Then 3 m, then around a corner, then through a door.
4. 30 goals; measure the final position with a tape at 10 of them.
5. Soft box (not a person) 1 m ahead in the path: must stop or go round, never touch. 10 times.
6. While driving: take over with the remote; cover the LiDAR; `ros2 service call /patrol/stop std_srvs/srv/Trigger`.
7. **Patrol route**, only after 1-6 passed. The 45 points of the old program fit only the converted old map:
```bash
ros2 run patrol_robot_navigation patrol_route --set-start      # robot stands at the old start point
ros2 run patrol_robot_navigation patrol_route                  # one round; AUTO must be enabled
```
   With a new map, make a new route: `patrol_route --record ~/maps/route.csv` while driving by remote, then
   `patrol_route --route ~/maps/route.csv`. `/patrol/stop`, a fault or the remote ends the route.

First runs: set `max_speed = 0.15` in `~/patrol_config.ini`, section `[robot]`; raise it after step 5 passes.
Pi load during a run: `top` (idle must stay above 25 %) and `cat /sys/class/thermal/thermal_zone0/temp` (below 80000 = 80 C).

## Messages
| Message | Meaning |
|---|---|
| no localization (map->odom) | Click 2D Pose Estimate |
| commanded but not moving | Blocked, motors off, or remote active |
| moving opposite to the command | `lidar_yaw` or `gyro_z_sign` wrong: step 3 |
| STM32 does not answer | Cable, power, port, or the old program is still running |
| already running | Stop the first one: Ctrl+C in its terminal, on the Pi `sudo systemctl stop patrol` |
| FAULT | Remove the cause, call `/patrol/stop`, then `/patrol/enable_auto` |

Known blind spots: the LiDAR sees only one height. Table tops, low objects, glass and **stairs** are not seen.

## Results to return
| Item | Value |
|---|---|
| LiDAR label / Pi RAM | |
| /scan Hz, /odom Hz, inliers, compute_ms | |
| Pushed 1.00 m shows | |
| `stm_test`: ask / forward / left / stop (5 times) | |
| Cable pulled: wheels stop after (s) | |
| Remote: wins at once / does not drive back | |
| 1 m and 90 degrees: real values; highest speed; way after stop | |
| Room lengths: tape / map | |
| Goals reached / 30, errors at 10 goals (cm) | |
| Box test: contacts / 10, smallest gap (cm) | |
| Pi idle %, temperature | |
