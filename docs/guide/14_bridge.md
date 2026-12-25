# Connecting the motor board: the bridge

## What a bridge is

The bridge is the only program that knows your motor board. It translates the permitted speed command into the messages of the board, and the answers of the board into a status for the supervisor.

![The bridge between supervisor and board](img/bridge.svg)

Two bridges are included:

| Bridge | For | Start |
|---|---|---|
| `patrol_stm_bridge/bridge_node` | The existing robot: the STM32 receives **target points** and drives there itself | default |
| `patrol_example_robot/speed_bridge` | Boards that accept **speeds**: the example board of chapter 8, and the base for your own bridge | `bridge:=patrol_example_robot/speed_bridge` |

## The five rules

Every bridge must keep these rules. They are the reason why the robot stops in all fault cases:

| Rule | Reason |
|---|---|
| 1. Listen to `/cmd_vel_safe`, never to `/cmd_vel` | Only this topic has passed the supervisor |
| 2. Drive only while `/patrol/mode` is `AUTO` | Otherwise remote and computer fight each other |
| 3. No command for 0.25 s = stop | A crashed program must not leave the robot driving |
| 4. Publish `/stm/status` with `connected` = 1 only while the board **answers** | The port of an unplugged cable still opens without error |
| 5. Send "stop" at the start and at the end | An old command may still be active in the board |

And the board itself must have a watchdog. The computer can do everything right and still be switched off.

## Setting up the example bridge

**1.** `~/patrol_config.ini`:

```ini
[stm32]
port = /dev/patrol_base
baud = 115200
```

**2.** The wheel distance. In `~/patrol_ws/src/patrol_robot_bringup/config/robot.yaml`, below `/stm_bridge: ros__parameters:` add

```yaml
    wheel_separation: 0.25       # m, middle of the left tyre to middle of the right tyre
```

**3.** Start, wheels off the ground:

```bash
ros2 launch patrol_robot_bringup robot.launch.py bridge:=patrol_example_robot/speed_bridge mode:=sensors
```

**4.** Check:

```bash
ros2 topic echo --once /stm/status
```

Pass: `connected` is `1` and `battery` shows the voltage.

| Value | Meaning |
|---|---|
| `connected` | 1 = the board answered within the last 0.5 s, no E-stop, no motor fault |
| `bad_replies` | Damaged messages since the start. A few at the beginning are normal |
| `reply_age` | Seconds since the last answer |
| `battery` | V |
| `estop`, `fault`, `remote` | The flags of the board |

**5. Test the direction without navigation.** The supervisor passes commands only in AUTO, and AUTO needs a position on the map. For a bench test you can take the place of the supervisor: start only the bridge, and send its two inputs by hand.

```bash
# terminal 1: only the bridge. Wheels off the ground!
ros2 run patrol_example_robot speed_bridge --ros-args -p port:=/dev/patrol_base -p wheel_separation:=0.25
# terminal 2
ros2 topic pub --once -w 1 --qos-durability transient_local /patrol/mode std_msgs/msg/String "{data: AUTO}"
# terminal 2: 0.1 m/s forward, ten times per second, until Ctrl+C
ros2 topic pub -r 10 /cmd_vel_safe geometry_msgs/msg/TwistStamped "{twist: {linear: {x: 0.1}}}"
```

Pass: both wheels turn forward and stop within half a second after Ctrl+C. Then with `{twist: {angular: {z: 0.5}}}`: the left wheel turns backwards, the right wheel forwards.

!!! danger "Only with the wheels in the air"
    In this test the supervisor and the obstacle check do not run.

## Setting up the existing STM32

Nothing to choose: it is the default. Test the messages with the bench program. The robot software must be stopped, wheels off the ground:

```bash
sudo systemctl stop patrol                                  # normal terminal
ros2 run patrol_stm_bridge stm_test ask                     # nothing moves: position, stop flag, battery
ros2 run patrol_stm_bridge stm_test forward --metres 0.5
ros2 run patrol_stm_bridge stm_test left --degrees 30
ros2 run patrol_stm_bridge stm_test stop                    # drives, then "stop" after 1 second
```

Each of the last three must end with `PASS`. The most important one is `stop`: the old program had no stop command, so this project sends a new target at the present position. Repeat it five times. If it fails even once, do not drive autonomously.

Every byte is written to a file `stm_test_….csv` in the current folder. Chapter 25 explains the messages.

## Which way should a new robot take?

**Speeds.** A board that receives target points must decide itself how fast it drives and how it turns. The navigation then has two bosses. In this project the STM32 solution works only because the target is always kept just ahead of the robot. For a new board use the speed messages of chapter 8.
