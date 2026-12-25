# The settings file

Everything that depends on *your* robot is in one text file, `~/patrol_config.ini`. Nothing has to be compiled after a change.

```bash
nano ~/patrol_config.ini                              # edit; save: Ctrl+O, Enter; leave: Ctrl+X
patrol ros2 run patrol_stm_bridge check_config        # shows the values, finds mistakes, sends nothing
sudo systemctl restart patrol                         # apply on the robot
```

Rules:

- One setting per line: `name = value`. Text after `#` is a comment.
- A wrong name or an impossible value stops the software from starting. That is intended: a robot with a typing mistake in its size should not drive. `check_config` tells you the line.
- A deleted line means: use the default.
- Yes/no: `yes`, `no`, `true`, `false`.
- The simulator uses only the section `[robot]`.

## Which file wins?

![Order of the settings](img/config.svg)

Later sources win over earlier ones. If you wonder why a change has no effect, look at the running program: `ros2 param get /node name`.

## Section [lidar]

| Name | Values | Explanation |
|---|---|---|
| `model` | A1, A2M7, A2M8, A2M12, A3, C1, S1, S2, S3, other | Sets baud rate and scan mode. Read the label. `other` needs a number for `baud` |
| `port` | device name | `/dev/SGULIDAR` or for example `/dev/ttyUSB0`. Chapter 11 |
| `baud` | `auto` or a number | A wrong value gives "operation time out" in the messages |
| `scan_mode` | `auto` or a name | S2/S3: `DenseBoost`, `Standard`. The driver prints the possible names when it starts |
| `beam_time_reversed` | yes / no | Order in which the driver stores the points. Wrong: walls smear while turning |
| `view_degrees` | 90 to 360 | 360 = all around. 180 = only the front half, if the robot itself blocks the rear |

## Section [stm32]

The name is historical; it belongs to the motor board, whatever it is.

| Name | Values | Explanation |
|---|---|---|
| `port` | device name | |
| `baud` | number | Must equal the value in the board program. STM32 of the existing robot: 19200. Example board: 115200 |
| `rate` | 2 to 20 per second | Only the STM32 bridge. Each message with its reply takes 20 ms at 19200 baud |
| `max_lead` | 0.1 to 1.5 m | Only the STM32 bridge: how far the target may be ahead. **Also the way the robot can still drive when the cable fails.** Chapter 25 |
| `max_turn` | 0.1 to 1.5 rad | The same for turning |
| `command_timeout` | 0.1 to 0.5 s | No new command for this long = stop |
| `hold_in_manual` | yes / no | Only the STM32 bridge: renew the target while the remote drives |

The example bridge uses `port`, `baud` and `command_timeout` and ignores the others. Its `wheel_separation` is set in `robot.yaml`, see chapter 14.

## Section [imu]

| Name | Values | Explanation |
|---|---|---|
| `port` | device name | |
| `baud` | number | 9600 as delivered; 115200 after `imu_configure` |
| `upside_down` | yes / no | yes, if the label points to the floor |
| `gyro_z_sign` | 1 / −1 | Turning left must give positive values. Test in chapter 17 |

## Section [robot]

| Name | Values | Explanation |
|---|---|---|
| `length`, `width`, `height` | 0.05 to 2 m | Largest outer sizes |
| `lidar_x`, `lidar_y`, `lidar_z` | −2 to 2 m | Middle of the LiDAR, measured from the turning point on the floor |
| `lidar_yaw` | −6.3 to 6.3 rad | Direction of the LiDAR |
| `imu_x`, `imu_y`, `imu_z` | −2 to 2 m | Only for the picture |
| `max_speed` | 0.05 to 0.35 m/s | **Hard limit** in the supervisor, for every command. For the first drives 0.15 |
| `max_yaw_rate` | 0.1 to 2 rad/s | The same for turning |

A robot larger than 2 m or faster than 0.35 m/s needs changed limits in `site_config.py` (table `KEYS`). The limit is low on purpose: higher speeds were not simulated. Read chapter 30 first.

## A complete example

This is the file for robot B of chapter 33, a base with the example board and an S2 LiDAR 12 cm in front of the axis:

```ini
[lidar]
model = S2
port = /dev/patrol_lidar

[stm32]
port = /dev/patrol_base
baud = 115200

[imu]
port = /dev/patrol_imu
baud = 115200

[robot]
length = 0.46
width = 0.40
height = 0.35
lidar_x = 0.12
lidar_y = 0.0
lidar_z = 0.20
lidar_yaw = 3.1416
max_speed = 0.30
```

The check prints which program receives which value:

```
/home/me/patrol_config.ini: OK
  sllidar_node: serial_baudrate = 1000000
  sllidar_node: scan_mode = 'DenseBoost'
  sllidar_node: serial_port = '/dev/patrol_lidar'
  stm_bridge: port = '/dev/patrol_base'
  ...
```

At the end `check_config` shows examples of the STM32 bytes. They concern only the existing robot.

## Adding your own setting

Suppose you want `wheel_separation` in this file. Four small changes in `src/`, and the tests check that they agree:

1. `patrol_stm_bridge/site_config.py`, table `KEYS`, section `stm32`: `'wheel_separation': number(0.05, 2.0)`
2. The same file: the function `ros_params()` already copies every key of `stm32` to the bridge. For other sections, add a line `put('node', 'parameter', section, 'key')`.
3. `deploy/config.ini`: the line `wheel_separation = 0.25`, with a comment
4. `patrol_robot_bringup/config/robot.yaml`, below `/stm_bridge`: `wheel_separation: 0.25`

Then run the tests (chapter 27) and add the line to your own `~/patrol_config.ini`.
