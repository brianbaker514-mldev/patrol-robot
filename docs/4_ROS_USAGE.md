# Using ROS 2 on this robot

Daily commands for this robot. For the order of the first tests follow `2_RESEARCHER_GUIDE.md`. For everything
else open the offline manuals: `docs/manuals/index.html`.

**Type `patrol` first.** It opens a terminal, marked `(patrol)`, in which these commands work. Commands that start with
`sudo` need a normal terminal. The shortest start on the laptop: `bash ~/patrol_ws/run.sh` (`map`, `view`, `check`). The laptop and the Pi must be on the same cable.

## 1. The five words you need
| Word | Meaning | Example here |
|---|---|---|
| Node | One running program | `laser_odometry`, `patrol_supervisor` |
| Topic | A stream of data | `/scan`: the LiDAR measurement, 10 times a second |
| Service | A question with one answer | `/patrol/stop` |
| Action | A long job with progress; can be cancelled | `/navigate_to_pose`: drive to a goal |
| Parameter | A setting of a node | `max_speed` of `patrol_supervisor` |

A **launch file** starts many nodes together. This robot has one: `robot.launch.py`.

## 2. Start and stop
Only one copy can run. On the Pi it starts by itself at boot, so stop that copy before starting one by hand.
```bash
sudo systemctl stop patrol                                                   # Pi only
ros2 launch patrol_robot_bringup robot.launch.py mode:=sensors               # sensors and odometry only
ros2 launch patrol_robot_bringup robot.launch.py mode:=mapping               # make a map
ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=$HOME/maps/site.yaml
```
| Add | Effect |
|---|---|
| `stm:=false` | Sends nothing at all to the STM32 |
| `sim:=true` | Uses the simulator: no robot needed |
| `rviz:=true` | Opens RViz too (laptop) |
| `sim:=true mode:=mapping drive:=true` | A simulated operator drives through the building: a map appears by itself |

Stop with Ctrl+C. Automatic start again: `sudo systemctl start patrol`. Its messages: `journalctl -u patrol -f`.

## 3. Operator commands
The robot does not drive by itself until you enable AUTO.
```bash
ros2 service call /patrol/enable_auto   std_srvs/srv/Trigger      # navigation may drive
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger      # drive with the remote
ros2 service call /patrol/stop          std_srvs/srv/Trigger      # software stop; also clears a fault
ros2 topic echo --once /patrol/status                             # mode, and why it is not ready
```
`/patrol/stop` is not an emergency stop. Use the E-stop button for that.

## 4. Look at the running system
```bash
ros2 node list                                  # which programs run
ros2 topic list                                 # which data exists
ros2 topic info -v /scan                        # who sends and who receives it
ros2 topic hz /scan                             # how often (Ctrl+C to stop)
ros2 topic echo --once /odom                    # one message
ros2 interface show nav_msgs/msg/Odometry       # what the fields mean
ros2 run tf2_ros tf2_echo map base_link         # where the robot is on the map
```
| Topic | Content | Normal rate |
|---|---|---|
| `/scan_raw`, `/scan` | LiDAR: raw, and corrected for motion | 10 Hz |
| `/imu/data` | IMU | 100 Hz (10 Hz before guide step 2) |
| `/odom`, `/odom/health` | Position from LiDAR and gyro, and its quality | 50 Hz |
| `/map` | The map | when it changes |
| `/cmd_vel` | What navigation wants | while driving |
| `/cmd_vel_safe` | What the supervisor allows | 20 Hz |
| `/patrol/status`, `/stm/status` | Mode and faults; STM32 link | |

Windows, laptop only: `rqt_graph` draws all nodes and topics, and
`ros2 launch patrol_robot_bringup view.launch.py` shows map, scan and path.

## 5. Drive to a point without RViz
Clear the area and keep one person at the E-stop. Tell the robot where it is, enable AUTO, then send a goal.
x and y are metres on the map; `w: 1.0` means facing along +x.
```bash
ros2 topic pub --once -w 1 /initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
  "{header: {frame_id: map}, pose: {pose: {position: {x: 0.0, y: 0.0}, orientation: {w: 1.0}}}}"
ros2 service call /patrol/enable_auto std_srvs/srv/Trigger
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: 1.0, y: 0.0}, orientation: {w: 1.0}}}}"
```
`SUCCEEDED` means it arrived. **To stop, call `/patrol/stop`.**

A whole route: `ros2 run patrol_robot_navigation patrol_route --help`. Light on the robot:
`ros2 topic pub --once -w 1 /patrol/light std_msgs/msg/Bool "{data: true}"`

## 6. Settings
```bash
ros2 param list /patrol_supervisor
ros2 param get  /patrol_supervisor max_speed
```
To change a setting, edit `~/patrol_config.ini` and restart. A change with `ros2 param set` is lost at the next
restart, and several nodes here read their settings only when they start.

## 7. Record and replay
```bash
~/patrol_ws/scripts/record_test.sh NAME                          # everything the developer needs
ros2 bag record -o ~/my_test /scan /odom /tf /tf_static          # or only what you choose
ros2 bag info ~/my_test
ros2 bag play ~/my_test
```
Replay on the laptop with the robot switched off or disconnected: replayed data mixes with live data.

## 8. Practise without the robot
Disconnect the cable first. In the VM:
```bash
M=$(ros2 pkg prefix --share patrol_robot_navigation)/maps/sim_map.yaml
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=navigation start_at_origin:=true map:=$M
```
Then use sections 3 to 6 in a second terminal. Skip the first command of section 5: the position is already known.

## 9. Change code
Python, launch and YAML files: edit in `~/patrol_ws/src` and restart. New files, C++ or another robot: `5_ADAPTING.md`.
To write your own node, read "Writing a simple publisher and subscriber (Python)" in the ROS 2 manual.

## 10. When something does not work
| Problem | Try |
|---|---|
| The laptop does not see the Pi's topics | `ping 192.168.10.20`; VMware network must be Bridged; `echo $ROS_DOMAIN_ID` must be 42 on both; then `ros2 daemon stop` |
| `already running` | `sudo systemctl stop patrol` |
| Topic exists but `echo` shows nothing | `ros2 topic hz` on it, then `journalctl -u patrol -e` on the Pi |
| `enable_auto` is refused | Read the message in the answer: it names the reason |
| "transform" or time errors | `chronyc tracking` in the VM: offset must be below 0.01 s |
