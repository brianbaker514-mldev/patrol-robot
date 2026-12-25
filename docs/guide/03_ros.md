# ROS 2 in one chapter

ROS 2 ("Robot Operating System") is not an operating system. It is a set of libraries and tools that let many small programs work together. This chapter teaches what you need for this project. Start the simulator (`bash run.sh`) and try every command in a second terminal.

## Opening a terminal with ROS

ROS is installed in its own folder, `/opt/patrol`. The command `patrol` opens a terminal in which all ROS commands work:

```bash
patrol                        # the prompt now begins with (patrol)
ros2 topic list               # a ROS command
exit                          # back to the normal terminal
patrol ros2 topic list        # or: one single command, without opening
```

Commands that start with `sudo` need a **normal** terminal. In the rest of this guide, commands that start with `ros2`, `colcon` or `python3` belong into a `patrol` terminal.

## Nodes

A **node** is one running program with a name. List them:

```bash
ros2 node list
ros2 node info /patrol_supervisor      # its inputs, outputs and services
```

Several nodes can run inside one process. Nav2 does that here (`nav2_container`), because messages between them then do not have to be copied. That saves processor time on the Raspberry Pi.

## Topics and messages

A **topic** is a stream with a name, for example `/odom`. Any number of nodes can write to it (publish) and read from it (subscribe). They do not know each other. A **message type** says which values are inside.

```bash
ros2 topic list -t                          # all topics with their types
ros2 topic echo --once /odom                # one message
ros2 topic echo /odom --field twist.twist.linear.x      # only one value, continuously
ros2 topic hz /scan                         # messages per second
ros2 topic info -v /scan                    # who writes, who reads
ros2 interface show sensor_msgs/msg/Imu     # meaning of the fields
```

You can also write to a topic by hand. This is how you test one station without the others:

```bash
ros2 topic pub --once /patrol/light std_msgs/msg/Bool "{data: true}"
```

!!! warning "Attention"
    The type must be written exactly: `geometry_msgs/msg/Point`, not `Points`. A wrong type gives "The passed message type is invalid".

### Quality of service

A publisher and a subscriber must agree on how messages are delivered ("QoS"). Three settings matter here:

| Setting | Values | Meaning |
|---|---|---|
| Reliability | reliable / best effort | Lost messages are sent again / are simply gone. Sensor data use best effort: the next scan is better than an old one |
| Durability | volatile / transient local | Only new messages / the last one is also given to programs that start later. Used for `/map` and `/patrol/mode` |
| Depth | a number | How many messages may wait |

If a topic exists but nothing arrives, incompatible settings are the usual reason: a *reliable* reader does not receive from a *best effort* writer. `ros2 topic info -v` shows both sides.

## Services

A **service** is a question with one answer. The robot has three of its own:

```bash
ros2 service call /patrol/enable_auto   std_srvs/srv/Trigger
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger
ros2 service call /patrol/stop          std_srvs/srv/Trigger
```

The answer contains `success` and `message`. If AUTO is refused, the message names the reason.

## Actions

An **action** is a job that takes a while, reports progress and can be cancelled. "Drive to this point" is an action:

```bash
ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: map}, pose: {position: {x: 2.0, y: 0.0}, orientation: {w: 1.0}}}}" --feedback
```

At the end you see `SUCCEEDED`, `ABORTED` (given up) or `CANCELED`. In programs these are the numbers 4, 6 and 5.

## Parameters

A **parameter** is a setting of a node.

```bash
ros2 param list /patrol_supervisor
ros2 param get /patrol_supervisor max_speed
ros2 param describe /controller_server FollowPath.desired_linear_vel
```

`ros2 param set` changes a value until the next restart. Many Nav2 parameters react to it at once, which is useful for trying. **The nodes of this project read their parameters only at the start.** For a lasting change use the files of chapter 10.

In a YAML file, parameters are written under the name of the node:

```yaml
/patrol_supervisor:
  ros__parameters:              # two underscores
    max_speed: 0.35             # a number with a point is a float
    some_text: "hello"
```

!!! warning "Attention"
    ROS distinguishes `1` and `1.0`. If a node expects a float and gets `1`, it stops with "parameter … has invalid type". Write `1.0`.

## Launch files

A **launch file** starts many nodes with their settings. This robot has one, `robot.launch.py`:

```bash
ros2 launch patrol_robot_bringup robot.launch.py --show-args        # everything that can be chosen
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=mapping rviz:=true
```

Arguments are written as `name:=value` without spaces. All of them are explained in chapter 35.

## TF: where is what

Every part of the robot has its own coordinate system ("frame"). TF is the ROS service that knows how they are placed relative to each other at every moment.

```bash
ros2 run tf2_ros tf2_echo map base_link       # where the robot is on the map
ros2 run tf2_tools view_frames                # draws the whole tree into a PDF file
```

Chapter 4 explains the frames in detail. Almost all strange behaviour of a new robot comes from a wrong frame, so this chapter is worth the time.

## Time

Every measurement carries the time at which it was made. Nav2 uses it to calculate where the robot was at that moment. Two consequences:

- The clocks of laptop and robot must agree to about 0.01 s. The installation sets that up: the robot is the clock, the laptop follows it.
- Recorded data that is replayed next to live data confuses everything. Replay only with the robot switched off.

## DDS: how the messages travel

ROS 2 uses a network layer called DDS. Programs find each other without a central server. Two environment variables control it, set in `deploy/env.sh`:

| Variable | Here | Meaning |
|---|---|---|
| `RMW_IMPLEMENTATION` | `rmw_cyclonedds_cpp` | Which DDS program is used. Must be the same on all computers |
| `ROS_DOMAIN_ID` | 42 | Only computers with the same number (0 to 101) see each other |

DDS finds other computers with *multicast* messages. Company networks and Wi-Fi often block them. A direct cable between laptop and robot always works.

## Recording and replaying

```bash
ros2 bag record -o ~/drive1 /scan_raw /imu/data /odom /tf /tf_static /cmd_vel_safe
ros2 bag info ~/drive1
ros2 bag play ~/drive1
```

A recording ("bag") is the best tool for finding mistakes: you can look at the same second as often as you want. The script `~/patrol_ws/scripts/record_test.sh NAME` records everything a developer needs, together with the settings and the processor load.

## Building

Programs in C++ must be translated ("compiled") before they run. Python programs do not, but ROS must know where they are. Both is done by **colcon**:

```bash
cd ~/patrol_ws
colcon build --symlink-install
source install/setup.bash             # makes the result known in this terminal
```

`--symlink-install` links to your files instead of copying them. So a change in a Python, YAML or launch file works after a restart, without building again. Chapter 27 tells the whole story.
