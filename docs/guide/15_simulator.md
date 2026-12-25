# The simulator

## What it is good for

The simulator replaces the real world: building, LiDAR, IMU, motor board, wheels, remote control. All other programs are the real ones. Even the serial messages are real: the simulator creates virtual serial ports, and the drivers talk to them as if a device were there.

Use it to

- learn the operation without risk,
- test every change before it goes to the robot,
- try settings of another robot (size, speed, slower motors),
- produce faults on purpose.

It cannot tell you how *your* motors, floor and glass walls behave.

## Starting

```bash
bash run.sh             # navigation with RViz
bash run.sh map         # the robot drives by itself through the building and makes a map
```

Or with all options:

```bash
M=$(ros2 pkg prefix --share patrol_robot_navigation)/maps/sim_map.yaml
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=navigation start_at_origin:=true map:=$M rviz:=true
```

With the example board instead of the STM32:

```bash
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=navigation start_at_origin:=true map:=$M rviz:=true \
  bridge:=patrol_example_robot/speed_bridge "sim_params:={protocol: speed}"
```

## The building

12 × 8 m, two rooms, a corridor, a large room, furniture. It is described in `world.py` as a list of wall lines `(x0, y0, x1, y1)` in metres:

```python
WALLS = np.array(
    box(0, 0, 12, 8)                                      # outer walls
    + [(0, 4.6, 2.0, 4.6), (3.0, 4.6, 8.0, 4.6), ...]      # corridor wall with two doors
    + box(2.6, 0.9, 3.6, 1.5) + ... )                      # furniture
START = (1.2, 1.8, 0.0)                                    # x, y, direction of the robot
```

**Building your own world:** change `WALLS`, `START` and the lists `SURVEY` (points of the mapping drive) and `GOALS` (points of the automatic test). A gap between two lines is a door. Then make a new map with `bash run.sh map`, because `sim_map.yaml` belongs to the old building.

!!! note "Two coordinate systems"
    `world.py` and `/sim/obstacle` count from the corner of the building. The map counts from the start point of the robot. So the point (5.0, 3.8) of the building is (3.8, 2.0) on the map: subtract 1.2 and 1.8.

## Changing the robot

Size and LiDAR position come from section `[robot]` in `~/patrol_config.ini`. Everything else is a simulator parameter:

```bash
... "sim_params:={stm_speed: 0.8, stm_tolerance: 0.08, motor_tau: 0.3}"
```

| Parameter | Default | Meaning |
|---|---|---|
| `protocol` | stm32 | `stm32` or `speed` |
| `stm_speed` | 0.40 | m/s, with which the STM32 drives to its target |
| `stm_turn_speed` | 0.9 | rad/s |
| `stm_tolerance` | 0.02 | m, from which the STM32 says "arrived" |
| `stm_turn_first` | 0.4 | rad; with a larger angle it turns on the spot first |
| `stm_obeys_heading` | true | false = it ignores the target heading |
| `encoder_scale` | 1.03 | error of the measured distance |
| `encoder_turn_scale` | 1.08 | error of the measured angle |
| `motor_tau` | 0.15 | s, how slowly the motors follow |
| `stm_delay` | 0.03 | s, reaction time of the board |
| `imu_rate` | 100 | measurements per second |
| `wheel_separation` | 0.25 | m, only for `protocol: speed` |
| `seed` | 1 | start value of the random noise |

## Producing faults and obstacles

```bash
ros2 topic pub --once /sim/fault std_msgs/msg/String "{data: '+stm'}"       # pull the cable
ros2 topic pub --once /sim/fault std_msgs/msg/String "{data: '-stm'}"       # plug it in again
```

| Name | Fault | What you should see |
|---|---|---|
| `lidar` | LiDAR sends nothing | Stop, FAULT "LiDAR scan is stale" |
| `imu` | IMU sends nothing | Stop, FAULT "odometry is stale" |
| `stm` | Cable to the motor board pulled | Stop, FAULT "STM32 does not answer" |
| `motor` | Motor power gone | Stop, FAULT "commanded but not moving" |

After each fault: remove it, call `/patrol/stop`, then `/patrol/enable_auto`, then set a new goal.

```bash
# a round obstacle: x, y in the building, z = radius. z = 0 removes it
ros2 topic pub --once /sim/obstacle geometry_msgs/msg/Point "{x: 5.0, y: 3.8, z: 0.15}"
```

The simulated remote control: `ros2 topic pub -r 10 /sim/remote geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.2}}}"`. In AUTO the supervisor notices within about 1.5 s that somebody else drives. It changes to MANUAL, or to FAULT if the remote drives against the present command.

## Automatic tests

`evaluate` drives the robot and compares with the true position, which only the simulator knows:

| Command | What it measures |
|---|---|
| `evaluate goals --n 10 --seed 5` | Drives to 10 random points: reached, time, position and heading error, contacts |
| `evaluate obstacle --n 8 --distance 0.6` | An object appears 0.6 m in front of the robot: way until it stands |
| `evaluate faults` | All faults one after the other |
| `evaluate blocked` | The only door is closed and opened again |
| `evaluate odom --seconds 300` | Error of the odometry (while `drive_mapping` runs) |
| `evaluate map --map FILE.yaml` | Compares a map with the true walls |
| `evaluate latency --seconds 30` | Delays inside the software |

```bash
ros2 run patrol_robot_simulation evaluate goals --n 10
```

Status 4 means reached. `contacts` must be 0. Do not run other heavy programs at the same time: the simulator runs in real time, and an overloaded computer looks like a slow robot.

A good habit: run `goals`, `obstacle` and `faults` before you change something, write down the numbers, and run them again afterwards.
