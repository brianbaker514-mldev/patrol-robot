# First tests with a real robot

This chapter is the bridge between a finished machine and the first autonomous metre. **Do the steps in this order and do not skip a failed one.** Each step uses only things that were proven before.

![Order of the first tests](img/bringup.svg)

!!! danger "Rules for all tests"
    Two people: one at the keyboard, one with the hand at the emergency stop. No spectators in the way of the robot. Up to and including step 4 the wheels are off the ground.

Before each test start a recording in a further terminal: `~/patrol_ws/scripts/record_test.sh NAME`. If something strange happens, you have the data.

## Step 1: Emergency stop

The tests of chapter 6. Without a working emergency stop there is no step 2.

## Step 2: Each device alone

| Device | Command | Pass |
|---|---|---|
| Motor board | example board: `board_test.py` (chapter 8). STM32: `stm_test ask` (chapter 14) | answers arrive |
| LiDAR | `ros2 launch patrol_robot_bringup robot.launch.py mode:=sensors stm:=false`, then `ros2 topic hz /scan` | 9.5–10.5 |
| IMU | `ros2 topic hz /imu/data` | about 100 |

## Step 3: Directions

This is the most important step. With `mode:=sensors stm:=false` running, push the robot by hand.

| Check | How | Pass | If not |
|---|---|---|---|
| LiDAR direction | RViz, *Fixed Frame* = `odom`. Put a box 1 m in front of the robot | The box appears in front (red axis, +x) | Correct `lidar_yaw`: box appears behind → add 3.1416; left → subtract 1.5708; right → add 1.5708 |
| LiDAR not mirrored | Box to the left | Appears left (green axis, +y) | The driver counts clockwise: its parameter `inverted` |
| Gyro sign | `ros2 topic echo /odom --field twist.twist.angular.z`, turn left | positive | `gyro_z_sign = -1` |
| Matching | `ros2 topic echo --once /odom/health` | `inliers` > 0.8, `lost_scans` 0 | Too few walls, or LiDAR not level |
| Distance | Push exactly 1.00 m forward; `ros2 topic echo --once /odom --field pose.pose.position` | x grew by 0.97 to 1.03 | LiDAR direction |
| Full turn | Turn by hand once around | Walls in RViz stay sharp | `beam_time_reversed`, `lidar_x`, `lidar_y` |
| Own parts | Look for points that move along with the robot | none | `view_degrees`, or `range_min` in `robot.yaml` |

## Step 4: Motors, wheels in the air

Example board: chapter 14, step 5 of the set-up. STM32: `stm_test forward`, `left`, `stop`. Then test the faults:

| Test | Pass |
|---|---|
| Pull the cable of the motor board while the wheels turn | Speed board: stop within 0.5 s. STM32: stops at its last target |
| Switch off the remote while driving with it | Stop within 0.5 s |
| Use the remote while the computer drives | The remote wins at once |
| Emergency stop, then release | Stop; no restart |

## Step 5: On the floor, straight and turning

An area of at least 3 × 3 m. Use the test programs of the board, not the navigation.

| Test | Pass |
|---|---|
| 1 m forward, three times | 0.95 to 1.05 m, less than 5 cm sideways |
| 90° left and right, three times each | 80° to 100° |
| Stop during driving | Write down the way |

If distance or angle are wrong in the same way each time, correct the wheel diameter and then the wheel distance (chapter 7).

## Step 6: Allow the automatic start to use the motors

```bash
touch ~/.patrol_stm32_ok        # delete this file to forbid it again
```

## Step 7: Map

Chapter 18. The driving is done with the remote.

## Step 8: First autonomous metre

Set `max_speed = 0.15`. No stairs nearby.

```bash
sudo systemctl stop patrol                                                # normal terminal
ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=$HOME/maps/site.yaml
```

1. RViz on the laptop: `bash run.sh view`.
2. **2D Pose Estimate** at the real place of the robot. The LiDAR dots must lie on the walls.
3. `ros2 service call /patrol/enable_auto std_srvs/srv/Trigger` → `success=True`
4. **Nav2 Goal** 1 m ahead, in the direction it already looks.
5. Then 3 m, then around a corner, then through a door.

| Observation | Meaning |
|---|---|
| FAULT "commanded but not moving" | The board does not react, or too slowly |
| FAULT "moving opposite to the command" | A direction from step 3 or 4 is wrong |
| Drives in waves | Chapter 23, "Tuning" |
| Stands in front of a door | Margins too large for this robot, chapter 23 |

## Step 9: Faults while driving, on the floor

| Test | Pass |
|---|---|
| Soft box 1 m in front, 10 times | Never touched |
| Cover the LiDAR | Stop |
| Remote during AUTO | The remote wins, the mode leaves AUTO within about 1.5 s (MANUAL or FAULT), and no long driving back after release |
| `/patrol/stop` | Stop |
| Pull the motor board cable at 0.15 m/s | Stop |

## Step 10: Endurance

One hour of rounds with a person beside it. Then look at the load of the computer:

```bash
top                                                # "id" (idle) above 25 %
cat /sys/class/thermal/thermal_zone0/temp          # below 80000 = 80 °C
ros2 topic echo --once /odom/health                # compute_ms below 50
```

Chapter 36 contains a form for the results of all these steps.
