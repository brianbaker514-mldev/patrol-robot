# Connecting the LiDAR

## An RPLIDAR

1. Connect it, with its own 5 V supply if it is an S-type.
2. Set `model` and `port` in `~/patrol_config.ini`.
3. Start only the sensors, without sending anything to the motor board:

```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=sensors stm:=false
```

4. In a second terminal:

```bash
ros2 topic hz /scan_raw          # Pass: 9.5 to 10.5 for an S2
ros2 topic hz /scan              # the same
```

The driver prints the model, firmware version, the possible scan modes and the health of the LiDAR.

| Problem | Cause and solution |
|---|---|
| `operation time out` | Wrong baud rate or wrong port |
| Motor turns, no data | Too little current, or wrong scan mode: `scan_mode = Standard` |
| Motor does not turn | Supply; on some models the adapter needs its own 5 V |
| `/scan_raw` exists, `/scan` does not | `laser_odometry` needs at least 100 points per turn, and enough walls to match |
| Much less than 10 per second | Another model, or the processor is overloaded: `top` |

## What a scan contains

`sensor_msgs/msg/LaserScan`:

| Field | Meaning |
|---|---|
| `header.stamp` | Time of the first point |
| `angle_min`, `angle_increment` | Direction of the first point and step to the next one, in the frame of the LiDAR |
| `scan_time` | Time for a whole turn |
| `ranges[]` | Distances in m. `inf` = no echo |
| `range_min`, `range_max` | Values outside are invalid |

## The scan moves while it is measured

One turn takes 0.1 s. If the robot turns with 1 rad/s, it has turned by 0.1 rad = 6° at the end of the scan. A wall 5 m away would be drawn 0.5 m wrong. `laser_odometry` calculates for every single point where the robot was at that moment and corrects it ("de-skewing"). For this it must know the order in which the points were measured. The SLAMTEC driver stores them backwards, therefore `beam_time_reversed = yes`.

**Test:** drive or turn the robot by hand quickly in front of a straight wall. Wrong setting: the wall bends or becomes double. Right setting: it stays straight.

## A LiDAR of another make

You need its ROS 2 driver. If it is not in the offline packages, see chapter 27 for adding it. Then change one place in `robot.launch.py`. Now it says:

```python
out.append(node('sllidar_ros2', 'sllidar_node', 'sllidar_node', respawn=True,
                respawn_delay=2.0, remappings=[('scan', scan_topic)]))
```

For another driver, for example the YDLIDAR:

```python
out.append(Node(package='ydlidar_ros2_driver', executable='ydlidar_ros2_driver_node', name='lidar',
                output='screen', respawn=True, respawn_delay=2.0,
                parameters=['/home/me/lidar.yaml'],          # as described by the maker
                remappings=[('scan', scan_topic)]))
```

Four conditions must be true:

| Condition | How to check |
|---|---|
| Type is `sensor_msgs/msg/LaserScan` | `ros2 topic info /scan_raw` |
| `header.frame_id` is `laser` | `ros2 topic echo --once /scan_raw --field header`. Otherwise set the driver's parameter `frame_id` |
| `scan_time` is right (time for one turn) | `ros2 topic echo --once /scan_raw --field scan_time`. If it is 0, the correction for movement is switched off; that is acceptable below about 0.3 m/s |
| The angles run counter-clockwise | A box to the left of the robot appears on the left in RViz |

Set `beam_time_reversed` by the test above; most drivers of other makers store the points in the order of time, so `no`.

### 3D LiDARs

A 3D LiDAR publishes a point cloud. The package `pointcloud_to_laserscan` cuts a horizontal slice out of it and gives a normal scan. The navigation of this project then works unchanged. Add the slice above the floor and below the top of the robot, for example 0.10 to 0.60 m. The package is not in the offline folder (chapter 27).

## Two LiDARs

Large or rectangular robots often have two LiDARs at opposite corners. The simplest way:

- LiDAR 1 (front) is used exactly as described: odometry, map, position.
- LiDAR 2 (rear) is used only for obstacles: start a second driver with another node name, its topic `/scan_rear` and `frame_id: laser_rear`; add this link in `patrol_robot.urdf.xacro`; add it as a second source in the costmaps and in the collision monitor (chapter 31).

Set `view_degrees` for the first LiDAR to its free angle.
