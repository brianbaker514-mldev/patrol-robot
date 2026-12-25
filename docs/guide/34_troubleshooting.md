# Part VII: Reference {.part}

# Troubleshooting

## The method

Do not guess. Follow the data from the sensor to the wheel and find the **first** station that is wrong. Everything after it is only a consequence.

![Search from the sensor to the wheel](img/trouble.svg)

```bash
patrol
ros2 node list                                                   # 1. does everything run?
ros2 topic hz /scan_raw                                          # 2. LiDAR: 10
ros2 topic hz /imu/data                                          # 3. IMU: 100
ros2 topic echo --once /odom/health                              # 4. odometry
ros2 run tf2_ros tf2_echo map base_link                          # 5. position on the map
ros2 topic echo --once /patrol/status                            # 6. supervisor: mode, reason
ros2 topic echo --once /cmd_vel_nav                              # 7. does Nav2 want to drive?
ros2 topic echo --once /cmd_vel_safe                             # 8. is it allowed?
ros2 topic echo --once /stm/status                               # 9. motor board
```

On the robot also: `journalctl -u patrol -b | grep -E "ERROR|FATAL|FAULT|WRONG" | head -30`. The first line counts.

## The software does not start

| Message or observation | Cause | Solution |
|---|---|---|
| `patrol: command not found` | Not installed, or the terminal is older than the installation | `bash install.sh`; open a new terminal |
| `the patrol software is already running` | The service or another terminal | `sudo systemctl stop patrol`, or Ctrl+C there |
| `WRONG: … line N` | Mistake in `~/patrol_config.ini` | Correct line N, then `check_config` |
| `map file not found` | Wrong path; `~` is not replaced inside `map:=~/…` | Write `map:=$HOME/maps/site.yaml` |
| `Package 'x' not found` | Not built | `colcon build --symlink-install`, `source install/setup.bash` |
| `the old program main_.py is running` | Old automatic start | Disable it |
| Service: `activating (auto-restart)` again and again | The program ends at once | `journalctl -u patrol -n 50` |
| `permission denied` for `/dev/ttyUSB…` | Rights | Chapter 11; log out and in again |

## LiDAR

| Observation | Cause | Solution |
|---|---|---|
| `operation time out` | Wrong baud rate, wrong port, or too little current | `model` in the settings; cable; own 5 V supply |
| Motor turns, no data | Data line, or wrong `scan_mode` | `scan_mode = Standard` |
| Motor does not turn | Supply | Voltage at the plug: at least 4.9 V |
| Rate below 9 | USB hub overloaded, voltage | Own USB port |
| Stops after minutes | Loose plug, heat, voltage | `dmesg | tail` shows "USB disconnect" |
| Points at 20 to 40 cm all around | It sees the robot | `view_degrees`, `range_min`, move posts |
| Holes in walls | Glass, mirrors, matt black | Tape at LiDAR height |

## IMU

| Observation | Cause | Solution |
|---|---|---|
| No `/imu/data` | Port, baud rate | 9600 as delivered, 115200 after `imu_configure` |
| 10 instead of 100 Hz | Not configured | `imu_configure` once |
| Values drift | Robot moved during the first 3 seconds | Restart while standing |
| Wrong sign | Mounted upside down | `upside_down`, or `gyro_z_sign` |

## Odometry and position

| Observation | Cause | Solution |
|---|---|---|
| `lost_scans` rises | Few walls, or fast turning; LiDAR not level; wrong `lidar_yaw` | Chapter 17, step 3 |
| Walls smear while turning | `beam_time_reversed` or gyro sign | The other value |
| The dots turn away from the walls | Gyro sign, or `lidar_yaw` | Chapter 17 |
| Position jumps on the map | Map is old; `sigma_hit` too small | New map |
| `extrapolation into the future` | Clocks of laptop and robot differ | `patrol chronyc tracking` on the laptop |
| `/odom` missing with `odometry:=wheels` | The bridge does not publish `/wheel/odom` | `ros2 topic hz /wheel/odom` |

## It does not drive

| `/patrol/status` says | Cause | Solution |
|---|---|---|
| `INHIBITED` | Nobody enabled AUTO | `/patrol/enable_auto` |
| `MANUAL: motion that was not commanded` | Remote was used, or the robot rolled, or was pushed | Enable AUTO again |
| `FAULT: LiDAR scan is stale` | See LiDAR. Or the computer is overloaded | `top` |
| `FAULT: STM32 does not answer` | Cable, supply of the board, port name, E-stop (example board) | Chapter 14 |
| `FAULT: commanded but not moving` | Wheel blocked, motor power off, E-stop, remote has priority, speed too small for the motors | Measure the slowest speed that works; `disagree_time` |
| `FAULT: moving opposite to the command` | Sign of motor, encoder or gyro; `lidar_yaw` | Chapter 17, step 3 |
| `AUTO`, but no movement | No goal, or goal refused | See below |

| Nav2 | Cause | Solution |
|---|---|---|
| Goal is refused | Position unknown; navigation not active | 2D Pose Estimate; wait until the panel says "active" |
| `Failed to create plan` | Goal in a wall or in an unknown area; door too narrow; robot stands inside an obstacle | Look at the global costmap in RViz |
| `Failed to make progress` | Robot too slow or blocked | Real speed; `movement_time_allowance` |
| Turns left and right on the spot | Position and picture do not fit | Dots on walls? |
| `RPP: detected collision ahead` | Something near, or robot points in the scan | Local costmap in RViz |
| Drives, stops, drives | Old objects in the costmap; dust | Clean; `ros2 service call /local_costmap/clear_entirely_local_costmap nav2_msgs/srv/ClearEntireCostmap` |

## It drives badly

Chapter 23, "Problem → value". First exclude: tyre slips, screw on the wheel shaft loose, caster blocked, battery low.

**Test: base or navigation?** Drive 3 m straight with the test program of the board. If that is not straight, the navigation cannot be better.

## Laptop and robot do not see each other

Go through this list from the top:

1. `ping 192.168.10.20` in a normal terminal. No answer → cable, address, VMware adapter not "bridged", or bridged to the wrong network card (VMware: *Virtual Network Editor*).
2. On the robot: does `ros2 node list` show the programs there?
3. Same number on both: `patrol bash -c 'echo $ROS_DOMAIN_ID $RMW_IMPLEMENTATION'`
4. Firewall on the laptop: `sudo ufw status` should say inactive, or allow the robot: `sudo ufw allow from 192.168.10.20`
5. `ros2 daemon stop`, then `ros2 node list` again: the list may be old.
6. More than one network active: switch Wi-Fi off for a test.

## Raspberry Pi

| Observation | Cause |
|---|---|
| Restarts when the motors start | 5 V falls. Own converter, thicker cables, star point |
| Does not start any more | SD card. Keep a copy of the card |
| Slow after some minutes | Heat, or low voltage: `vcgencmd get_throttled` |
| `No space left on device` | Records: `du -sh ~/patrol_reports/*`. Copy, then delete what you do not need |

## Simulator

| Observation | Cause |
|---|---|
| FAULT "scan is stale" without reason | The laptop is overloaded: close programs, give the VM 4 cores and 8 GB |
| Window outside the screen | Super key + arrow up |
| `The passed message type is invalid` | Typing mistake in the type: `Point`, not `Points` |
| Nothing after a goal | AUTO not enabled |
| The dots do not fit to the map | Another map than the simulated building, or `start_at_origin:=true` missing |

## Asking for help

Send these things, not a photo of the screen:

1. What did you do, what did you expect, what happened? One sentence each.
2. The record: `scripts/record_test.sh NAME` during the problem; the folder `~/patrol_reports/…`
3. `~/patrol_config.ini`
4. `journalctl -u patrol -b > log.txt`
5. What did you change last?
