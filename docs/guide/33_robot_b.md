# A complete example: robot B

This chapter builds a new robot from the parts list of chapter 5 to the first patrol. It uses everything from before and refers to the chapters for details. Nobody has built this robot yet; it was driven in the simulator with exactly the settings shown here.

## The task

An office floor: corridors 1.6 m wide, doors 0.80 m, tiles and carpet, no ramps, one staircase at the end of a corridor. Rounds of 300 m in the evening. A person is in the building.

## The plan

| Decision | Result | Chapter |
|---|---|---|
| Width at most 0.80 − 0.30 | 0.40 m chosen | 5 |
| Two driven wheels in the middle, 2 casters | Length 0.46 m | 5 |
| Weight | 25 kg with battery | 5 |
| Speed 0.3 m/s, motor for 0.5 m/s | 76 rpm needed, 100 rpm motor | 5 |
| Torque | 1.2 Nm calculated, 2.5 Nm motor | 5 |
| Battery | 240 Wh, about 5 hours | 5 |
| Staircase | Steel chain across it, 20 cm high at the height of the LiDAR, and two downward sensors on the board | 5, 31 |
| Computer | Raspberry Pi 5 | 5 |

![Robot B from above](img/robot_b.svg)

## Week plan

A realistic order for one person with some experience. The times are estimates for people.

| Step | Time | Result |
|---|---|---|
| Install the software on the laptop, simulator | 1 day | You can operate the robot before it exists |
| Order parts | – | |
| Frame, motors, wheels, casters | 3 days | Rolls straight by hand |
| Power, fuses, emergency stop | 2 days | Chapter 6 tests passed |
| Motor board | 2 days | Chapter 8 tests passed |
| Computer, LiDAR, IMU | 1 day | Topics with the right rate |
| Measure, settings | 1 day | Directions right |
| First drives, map | 2 days | Map |
| Tuning, faults, endurance | 3 days | Form in chapter 36 filled in |

## Step 1: Simulator, before the parts arrive

Install on the laptop (chapter 9). Put robot B into `~/patrol_config.ini` (section `[robot]` as in chapter 10). Then:

```bash
M=$(ros2 pkg prefix --share patrol_robot_navigation)/maps/sim_map.yaml
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=navigation start_at_origin:=true map:=$M rviz:=true \
  bridge:=patrol_example_robot/speed_bridge "sim_params:={protocol: speed, wheel_separation: 0.34}"
```

Before that, write the same wheel distance for the bridge into `robot.yaml`:

```yaml
/stm_bridge:
  ros__parameters:
    ...
    wheel_separation: 0.34
```

Enable AUTO, give goals. The blue box in RViz is now larger. Measured in the simulator with these settings:

| Test | Result |
|---|---|
| 12 random goals (`evaluate goals`) | 12 reached, 0 contacts |
| Position error at the goal | At most 8.0 cm |
| Heading error at the goal | At most 8.4° |
| Object appears 0.60 m ahead, 4 times | 0 contacts, 21 cm left |

So you know: the size fits through the simulated doors, and the settings are consistent. Now the hardware.

## Step 2: Frame

- Plate 0.44 × 0.38 m, 8 mm plywood or 4 mm aluminium
- Motors under the plate, axis exactly in the middle (0.22 m from the front and the back)
- Distance between the middles of the tyres 0.34 m
- Caster in front rigid, caster at the back on a spring or a rocker, so that both driven wheels always carry weight
- Battery in the middle, directly over the axis, strapped
- LiDAR on a post, 0.12 m in front of the axis, laser plane 0.20 m above the floor, free all around
- Electronics on a second plate, 5 cm above the first. **The post of the second plate must not stand in the laser plane**

*Check:* 60 % or more of the weight on the driven wheels. Weigh with a bathroom scale under the casters: with 25 kg at most 10 kg there.

## Step 3: Power

Follow chapter 6. For robot B:

| Circuit | Fuse | Cable |
|---|---|---|
| Battery → main switch | 15 A at the battery | 2.5 mm² |
| Contactor → motor driver | (main) | 2.5 mm² |
| Electronics 24 V → converters | 5 A | 0.75 mm² |
| Converter 5 V → Raspberry Pi | – | 1 mm², as short as possible |
| Converter 5 V → LiDAR | – | 0.5 mm² |

Emergency stop: contact 1 in the coil circuit of the contactor, contact 2 to pin 22 of the board. Battery divider 50 kΩ / 10 kΩ to pin A0: at 29.2 V (end of charging) this gives 4.87 V, still below 5 V.

*Check:* the five tests in chapter 6.

## Step 4: Motor board

Load `speed_board.ino` with these values:

```cpp
const float MM_PER_TICK = 0.1534;    // 125 mm wheel, 2560 edges
const float MAX_MM_S = 650;          // 100 rpm: 3.1416 x 125 x 100 / 60 = 654 mm/s
```

Then the eight steps of chapter 8.

*Check:* `300 300` drives 3 m with less than 5 cm sideways error; pulling the plug stops it.

## Step 5: Computer

Raspberry Pi OS 64-bit, then `bash install.sh`. Device names (chapter 11): `/dev/patrol_lidar`, `/dev/patrol_base`, `/dev/patrol_imu`. IMU: `imu_configure` once. The complete settings file is in chapter 10.

The automatic start must know the bridge. In `~/patrol_ws/deploy/start_robot.sh`, directly before the line `echo "starting: …"`:

```bash
ARGS+=(bridge:=patrol_example_robot/speed_bridge)
```

*Check:* `systemctl status patrol` is active, `/scan` 10 Hz, `/imu/data` 100 Hz, `/stm/status` shows `connected` 1 and the voltage.

## Step 6: Measure

Wheel diameter over 5 m, then wheel distance over 10 turns (chapter 7).

**Example of a calculation.** The robot reports 5.00 m, the tape says 4.93 m. So D = 125 × 4.93 / 5.00 = 123.25 mm, `MM_PER_TICK` = 0.1534 × 0.986 = 0.1513. Then ten turns: commanded 3600°, really 3520°. `wheel_separation` = 0.34 × 3600 / 3520 = 0.3477.

## Step 7: First tests, map, patrol

Chapters 17, 18 and 19 without changes. Because robot B has no remote control on the motor board, the driving for the map needs another solution:

| Possibility | Effort |
|---|---|
| Radio receiver at the motor board (recommended; also useful as a safety) | Hardware and 30 lines in the board program. Flag 1 reports it to the computer |
| Push the robot by hand while mapping | None. Motors without power (E-stop pressed); walk behind it, out of the view of the LiDAR as far as possible |
| Keyboard on the laptop | Needs the package `teleop_twist_keyboard`, which is not included, and a way through the supervisor |

Pushing works surprisingly well, because the odometry uses the LiDAR and not the motors. The gears must allow it.

## Step 8: Acceptance

Fill in the form in chapter 36. Robot B is finished when each line has "yes", not when it "mostly works".

## What robot B teaches

Of the software, these things were changed: one settings file, one line in `robot.yaml`, one line in the start script, two numbers in the board program. Mapping, position, planning, obstacle avoidance and supervision are the same for every robot. That is the purpose of the stations in chapter 2.
