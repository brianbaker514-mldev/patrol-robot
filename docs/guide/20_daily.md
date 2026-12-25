# Watching the robot: status, messages and records

## The three status topics

```bash
ros2 topic echo --once /patrol/status
ros2 topic echo --once /stm/status
ros2 topic echo --once /odom/health
```

**`/patrol/status`**, five times per second: `message` contains mode and reason, for example `AUTO: operator request` or `FAULT: LiDAR scan is stale`. The value `not_ready` is empty when all checks are fulfilled, otherwise it contains the first problem. So you can see *before* enabling AUTO whether it would be accepted.

**`/stm/status`**: connection to the motor board (chapters 14 and 25).

**`/odom/health`**, with every scan:

| Value | Meaning | Good |
|---|---|---|
| `inliers` | Share of points that lie on known walls | > 0.8 |
| `rms_m` | Their average distance to the walls | < 0.03 |
| `weakest_axis` | Information in the worst direction. Near 0 in a long corridor | > 0.05 |
| `lost_scans` | Scans in a row without a match | 0 |
| `gyro_bias` | Zero error of the gyro in rad/s | small, stable |
| `compute_ms` | Calculation time | < 50 |

## Messages of the programs

```bash
journalctl -u patrol -f                      # live, on the robot
journalctl -u patrol -b                      # since the last boot
journalctl -u patrol --since "10 min ago" | grep -E "FAULT|ERROR|->"
```

The supervisor writes every mode change with its reason, for example `AUTO -> FAULT: odometry is stale`. That is the first line to look for.

## Records

```bash
~/patrol_ws/scripts/record_test.sh corner_test
```

creates `~/patrol_reports/<date>_corner_test/` with

- `bag/`: all important topics, for replay,
- a copy of the settings,
- `system.txt`: computer, memory, supply problems,
- `load.txt`: processor load and temperature every five seconds.

About 25 to 50 MB per minute with an S2 is a realistic order of magnitude; watch the free space with `df -h`. Old records are never deleted automatically.

**Looking at a record** on the laptop, with the robot disconnected:

```bash
ros2 bag info bag
ros2 bag play bag                                        # and in a second terminal:
ros2 launch patrol_robot_bringup view.launch.py
```

**Calculating anew with other settings.** Record only the raw data and play it into the real programs:

```bash
ros2 run patrol_laser_odometry laser_odometry_node --ros-args -p lidar_yaw:=3.1416 -p view_degrees:=180.0
ros2 bag play bag --topics /scan_raw /imu/data
```

So you can try ten settings with one single drive.

## Several terminals over one connection

Work on the robot from the laptop with SSH, and keep programs running when the connection breaks:

```bash
ssh USER@192.168.10.20
screen -S robot            # a terminal that survives. Leave: Ctrl+A, then D
screen -r robot            # come back
```

## Maintenance

| When | What |
|---|---|
| Daily | Emergency stop, look at wheels and cables, battery |
| Weekly | Wipe the LiDAR window with a dry soft cloth. Hair and threads in wheels and casters. Free disk space |
| Monthly | Screws, belts, plugs. Backup of settings and maps. Drive 5 m straight and compare with a tape |
| After each change of the mechanics | Chapter 7 measures, chapter 17 step 3 |
| Yearly | Test under full load how far the robot rolls after an emergency stop. Capacity of the battery |
