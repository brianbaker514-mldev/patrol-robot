# Commands and forms to print

## Command sheet

**Normal terminal**

| | |
|---|---|
| Open a ROS terminal | `patrol` |
| Simulator | `bash run.sh` |
| Simulator, make a map | `bash run.sh map` |
| RViz for the real robot | `bash run.sh view` |
| Check the settings | `bash run.sh check` |
| Robot software start / stop | `sudo systemctl start patrol` / `stop` |
| Messages of the robot | `journalctl -u patrol -f` |
| Connect to the robot | `ssh USER@192.168.10.20` |

**ROS terminal**

| | |
|---|---|
| AUTO | `ros2 service call /patrol/enable_auto std_srvs/srv/Trigger` |
| MANUAL | `ros2 service call /patrol/enable_manual std_srvs/srv/Trigger` |
| Stop | `ros2 service call /patrol/stop std_srvs/srv/Trigger` |
| Status | `ros2 topic echo --once /patrol/status` |
| Mapping | `ros2 launch patrol_robot_bringup robot.launch.py mode:=mapping` |
| Save the map | `ros2 run nav2_map_server map_saver_cli -f ~/maps/site` |
| Navigation | `ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=$HOME/maps/site.yaml` |
| Record a route | `ros2 run patrol_robot_navigation patrol_route --record ~/maps/route.csv` |
| Drive a route | `ros2 run patrol_robot_navigation patrol_route --route ~/maps/route.csv` |
| Build | `cd ~/patrol_ws && colcon build --symlink-install && source install/setup.bash` |
| Test | `python3 -m pytest -q src --ignore=src/third_party` |

## Every day before the first drive

- [ ] Emergency stop pressed and tested: the motors have no power
- [ ] Wheels, casters: no hair, no threads. Nothing loose
- [ ] LiDAR window clean
- [ ] Battery charged
- [ ] Route free: no boxes, cables, open floor hatches; stairs secured
- [ ] Robot at the starting place, standing still while it starts
- [ ] `not_ready` in `/patrol/status` is empty
- [ ] RViz: dots on the walls
- [ ] Somebody is responsible and can reach the emergency stop
- [ ] AUTO

## Form: acceptance of a new robot

Robot: ______________________   Date: ______________   Persons: ______________________

| No. | Test | Required | Result | Yes / no |
|---|---|---|---|---|
| 1 | E-stop during driving, wheels in the air | Motors off at once | | |
| 2 | E-stop released | Robot does not start by itself | | |
| 3 | Wire of the E-stop pulled off | Same as pressed | | |
| 4 | Motor board: computer cable pulled | Stop within 0.5 s (STM32: at the last target) | | |
| 5 | `/scan` | 9.5 to 10.5 Hz | | |
| 6 | `/imu/data` | 90 to 110 Hz | | |
| 7 | Box in front / left appears in front / left | Right place | | |
| 8 | Turned left by hand: `angular.z` | Positive | | |
| 9 | Pushed 1.00 m | 0.97 to 1.03 m | | |
| 10 | 5 m straight under its own power | Within 5 cm to the side | | |
| 11 | Turn 90°, three times left and right | 85° to 95° (STM32: 80° to 100°) | | |
| 12 | Way to standstill at normal speed | ________ m | | |
| 13 | Map: three rooms measured | Within 5 cm | | |
| 14 | Goal at 1 m, 3 m, around a corner, through the door | All reached | | |
| 15 | Ten goals | At least 9 reached, 0 contacts | | |
| 16 | Soft box 1 m in front, ten times | 0 contacts | | |
| 17 | LiDAR covered during the drive | Stop, FAULT | | |
| 18 | Remote during AUTO (if there is one) | Remote wins, AUTO ends | | |
| 19 | `/patrol/stop` during the drive | Stop | | |
| 20 | One hour of rounds | No fault without a reason | | |
| 21 | Computer after one hour: idle, temperature | > 25 %, < 80 °C | | |
| 22 | Voltage after one hour | ________ V | | |

If one of the tests 1 to 4 or 16 to 19 is not passed, the robot must not drive autonomously.

## Form: settings of this robot

| | Value | Measured on |
|---|---|---|
| length / width / height | | |
| lidar_x / lidar_y / lidar_z / lidar_yaw | | |
| Wheel diameter, `MM_PER_TICK` | | |
| Wheel distance | | |
| gyro_z_sign, upside_down | | |
| beam_time_reversed, view_degrees | | |
| max_speed | | |
| Serial numbers: LiDAR, IMU, motor board | | |
| Version of the software (`git log -1` or name of the ZIP) | | |
| Place of the backup | | |

## Form: log of changes

| Date | What was changed | Old value | New value | Why | Result |
|---|---|---|---|---|---|
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
| | | | | | |
