# The supervisor: permission to move

`patrol_supervisor` is the only program that can let a command pass to the motors. It is small on purpose, about 170 lines and a file with rules, so that you can read and check it completely.

## Two files

| File | Content |
|---|---|
| `patrol_safety/rules.py` | The decisions, without ROS. So each rule can be tested in milliseconds |
| `patrol_safety/supervisor_node.py` | The connection to ROS: subscriptions, services, modes |

This separation is a good pattern for your own programs: *think* in one file, *talk* in the other.

## Rule 1: Is everything alive?

Twenty times per second, each input is checked for its age:

| Input | Maximum age | Text |
|---|---|---|
| `/scan` | 0.35 s | LiDAR scan is stale |
| `/odom` | 0.25 s | odometry is stale |
| `/odom/health` | must not say ERROR | scan matching lost |
| `map → odom` | 1.5 s | no localization |
| `/stm/status` | 0.5 s and `connected` = 1 | STM32 does not answer |

How are these numbers chosen? *Normal period × 2 to 3, plus a reserve for a busy computer.* The LiDAR sends every 0.1 s, so 0.35 s means that three scans in a row are missing. Smaller would stop for no reason, larger would drive blind for longer: at 0.3 m/s, 0.35 s are 10 cm.

An old `/cmd_vel` (0.3 s) is not a fault: Nav2 sends nothing when there is no goal. Then the output is simply zero.

## Rule 2: Does the robot do what was commanded?

The remote control talks to the motor board directly. The computer cannot see it. It can only notice that the robot moves differently from the command. `MotionCheck` compares:

| Observation | For how long | Conclusion |
|---|---|---|
| Moves (> 0.08 m/s or > 0.25 rad/s) although nothing was commanded | 0.6 s | A person drives → MANUAL |
| Moves against the command | 0.7 s | Wrong direction setting, or remote → FAULT |
| Does not move although commanded | 1.2 s | Blocked, motor off, or remote → FAULT |

After the last command there are 0.8 s of `settle_time`, because rolling to a stop is not "somebody else".

These rules also find mistakes during the set-up. If `gyro_z_sign` is wrong, the first turn ends with "moving opposite to the command", before anything bad happens.

## Rule 3: Only a person allows AUTO

- After the start: INHIBITED.
- After a fault: FAULT, even if everything is healthy again. A person calls `/patrol/stop` (that clears it), looks, and enables AUTO again.
- `/patrol/enable_auto` is refused while a check fails or the robot moves.
- When AUTO ends, the running goal is cancelled, so that the robot does not start to drive to an old goal later.

If the supervisor itself crashes, it is started again automatically, and is INHIBITED. If it hangs, the bridge gets no more commands and stops after 0.25 s.

## Changing limits

In `patrol_robot_bringup/config/robot.yaml`:

```yaml
/patrol_supervisor:
  ros__parameters:
    max_speed: 0.35
    disagree_time: 2.0       # for motors that start slowly
```

All names are in the class `Limits` in `rules.py`.

## Adding a condition

Example: the robot has a bumper. The motor board reports it in its flags, the bridge publishes `bumper` = 1 in `/stm/status`, and the robot must stop.

**1.** `rules.py`: a new value in `Inputs` and a new line in `health()`:

```python
    bridge_ok: bool = False
    bumper: bool = False                      # new
...
        (i.bumper, 'bumper pressed'),         # new, inside checks
```

**2.** `supervisor_node.py`, in `on_bridge()`:

```python
        self.i.bumper = kv.get('bumper') == '1'
```

**3.** `test_rules.py`: add one line to the list of failures

```python
    ({'bumper': True}, 'bumper'),
```

**4.** Build and test (chapter 27). In the simulator, enable AUTO, then produce the condition.

!!! danger "A bumper belongs to the motor board first"
    The board should stop the motors by itself, in the same moment. The way through the computer is about 0.1 to 0.3 s slower and only serves the information.

## Limits of this program

It is ordinary software on an ordinary computer. It has not been certified and does not replace a safety controller. If your risk assessment demands a guaranteed function (for example for machines with people according to ISO 3691-4 or ISO 13849), you need certified components: a safety laser scanner and a safety relay that act without this software.
