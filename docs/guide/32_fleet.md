# Several robots, new tasks and new buildings

## Another building

Nothing in the software changes. Make a new map and a new route. If the robot changes between buildings, keep several maps:

```bash
cp ~/maps/hall_a.yaml ~/maps/site.yaml        # the automatic start uses "site"
```

The `.yaml` file names its `.pgm` picture, so keep the picture `hall_a.pgm` in the same folder. After changing: `sudo systemctl restart patrol`, then set the starting position.

## Several floors

One map per floor. The robot cannot change the floor by itself. Carry it, load the other map and set the position:

```bash
ros2 service call /map_server/load_map nav2_msgs/srv/LoadMap "{map_url: /home/me/maps/floor2.yaml}"
```

Mode INHIBITED while you do it. Afterwards 2D Pose Estimate.

## Forbidden and slow areas

The simplest way is painting black lines into the map picture (chapter 18). More elegant are Nav2 *costmap filters*: a second picture of the same size. In a "keepout" picture black means forbidden; in a "speed" picture the grey value means the allowed speed. AMCL continues to use the original map, which is the advantage: painted walls do not confuse the position.

The guide "Navigating with Keepout Zones" in the offline Nav2 manual contains all settings. Keep the order of the layers: the filter goes into `filters: [keepout_filter]`, not into `plugins`.

## Two or more robots in one building

### Level 1: they know nothing of each other

Give each robot its own number for `ROS_DOMAIN_ID` (0 to 101) in `deploy/env.sh` on the robot, for example 42 and 43, and its own address. Then they do not hear each other. The laptop chooses which one it sees:

```bash
patrol bash -c "ROS_DOMAIN_ID=43 ros2 launch patrol_robot_bringup view.launch.py"
```

Each robot sees the other one with its LiDAR as an obstacle and drives around it. In a narrow corridor two robots can block each other. Remedy: separate areas, or separate times.

This level is enough for most installations, and it is the only one that this project supports without changes.

### Level 2: one computer watches all

A program on a laptop reads `/patrol/status` of all robots. With different domain numbers it needs one process per robot, which writes for example into one common file or a small web page. Do not send driving commands over this connection.

### Level 3: a fleet manager

It gives tasks, reserves corridors and lifts. Free software for this exists (Open-RMF), but it needs all robots in namespaces (`/robot1/scan` …) or behind adapters. The names of topics in this project begin with `/`; for namespaces they would have to be changed. Plan several weeks.

## Copying a finished robot

For the second robot of the same kind:

1. Same hardware, same wiring, same board program.
2. Install (chapter 9) with another address: `PATROL_IP=192.168.10.21 bash install.sh`
3. Copy `~/patrol_config.ini` and maps.
4. **Do not copy blindly:** port names by serial number (chapter 11), IMU setting (`imu_configure`), wheel diameter and wheel distance.
5. All tests of chapter 17. Yes, all.

## New tasks

| Task | What to add |
|---|---|
| Record temperature on the round | Sensor node (chapter 28) + mission (chapter 29) |
| Check doors | Camera + detection on another computer (chapter 31) |
| Carry something | Weight changes braking: measure again. Contact for "load present" |
| Tow something | The shape changes: new footprint, driving backwards impossible |
| Charge automatically | Contacts or plug, exact arrival. Nav2 contains the *docking server*; its packages are in the offline folder, but it is not set up here. Needs a marker or a shape that the LiDAR recognises |
| Speak, show a face | A node that listens to `/patrol/mode` |
| Report by phone or cloud | This project is made for sites without internet. Clarify this first |

## Start of a patrol with a button

A push button at the robot is more comfortable than a laptop. The motor board reads it and sets another flag, for example 8. The bridge publishes it. A small node reacts:

```python
def on_status(self, m):
    pressed = {k.key: k.value for k in m.values}.get('button') == '1'
    if pressed and not self.before:
        self.enable.call_async(Trigger.Request())        # client of /patrol/enable_auto
    self.before = pressed
```

This is allowed, because a **person** presses it, stands beside the robot and sees that the way is free. The supervisor still refuses if something is not healthy. After that, the mission starts as soon as `/patrol/mode` is AUTO.
