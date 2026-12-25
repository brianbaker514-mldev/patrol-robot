# More sensors

## The general way

Each new sensor needs four things: a **driver** that publishes a standard message, a **frame** (where is it mounted?), a **purpose** (who uses it?) and a **check** (what if it fails?).

| Sensor | Message | Used by |
|---|---|---|
| Second LiDAR | `LaserScan` | Costmaps, collision monitor |
| Depth camera | `PointCloud2` | Costmaps, collision monitor |
| Ultrasonic, distance sensor | `Range` | Costmap layer `RangeSensorLayer`, collision monitor |
| Bumper, contact | flag in the reply of the motor board | Board first, then supervisor |
| Wheel encoders | `Odometry` on `/wheel/odom` | `odometry:=wheels` |
| Camera for watching | video, not through ROS | A person, or a detection program |
| Temperature, gas, door contact | `Float32`, `Bool` or an own message | Your own node or mission |

## The frame

Add the sensor to `patrol_robot_description/urdf/patrol_robot.urdf.xacro`, before the last line `</robot>`:

```xml
<link name="laser_rear"/>
<joint name="laser_rear_joint" type="fixed">
  <parent link="base_link"/>
  <child link="laser_rear"/>
  <origin xyz="-0.20 0.0 0.20" rpy="0 0 3.1416"/>
</joint>
```

`xyz` = position in metres (forward, left, up), `rpy` = rotation around x, y and z in radians. The sensor's messages must carry this name in `header.frame_id`. Check in RViz with *TF*, and then with a box in front of the sensor.

## A second source for obstacles

In `nav2.yaml` at **two** places. First, the `obstacle_layer` (it is written once and used by both costmaps):

```yaml
        observation_sources: scan rear
        scan:
          ...                              # unchanged
        rear:
          topic: /scan_rear
          data_type: LaserScan
          marking: true
          clearing: true
          min_obstacle_height: 0.0
          max_obstacle_height: 2.0
          obstacle_max_range: 3.0
          raytrace_max_range: 3.5
```

Second, the collision monitor:

```yaml
    observation_sources: [scan, rear]
    rear:
      type: scan
      topic: /scan_rear
      enabled: true
```

If you forget the second one, the robot plans around the object, but does not brake when it appears suddenly.

!!! note "What if the new sensor fails?"
    The collision monitor stops the robot if a source is silent for longer than `source_timeout` (0.6 s). That is what you want. The costmap does not notice it, unless you set `expected_update_rate` for the source.

## A depth camera

It sees what the LiDAR misses: table tops, low boxes, stairs (as missing floor). Its cost: much computing. On a Raspberry Pi 4 there is no reserve for it; use a Pi 5 or better a mini PC.

1. Driver as source code into `src/third_party/`, or as a package (chapter 27). Not included in this project.
2. Frame: cameras have a special one, `..._optical_frame`, with z forward and x to the right. The driver publishes it; you give only the position of its housing.
3. Reduce the data: 5 to 10 pictures per second, low resolution.
4. Source for the `obstacle_layer`:

```yaml
        camera:
          topic: /camera/depth/points
          data_type: PointCloud2
          marking: true
          clearing: true
          min_obstacle_height: 0.05        # everything below is floor
          max_obstacle_height: 0.60        # height of the robot + 5 cm
          obstacle_max_range: 2.0
          raytrace_max_range: 2.5
```

The heights are measured from the floor, in the frame of the costmap. If the camera is mounted 2° wrong, the floor 2 m ahead appears 7 cm high: a phantom obstacle. So adjust the angle in the URDF until the floor lies at 0 in RViz.

5. In the collision monitor: `type: pointcloud`, with `min_height` and `max_height`.

For stairs the simple solution is better: distance sensors that look down, connected to the motor board.

## Ultrasonic and infrared distance sensors

They see glass, which the LiDAR does not. They are inexact in direction (a cone of 15 to 30°). Let the motor board read them and send the value; the bridge publishes `sensor_msgs/msg/Range`. The costmap layer:

```yaml
      plugins: [obstacle_layer, range_layer, inflation_layer]
      range_layer:
        plugin: nav2_costmap_2d::RangeSensorLayer
        topics: [/sonar_front]
```

Several ultrasonic sensors disturb each other. Fire them one after the other.

**The most important use:** a hard limit in the board program. "Closer than 15 cm in front → do not drive forward" works even if the computer is hanging.

## Wheel encoders as odometry

With the example board and bridge, nothing has to be programmed:

```bash
ros2 launch patrol_robot_bringup robot.launch.py bridge:=patrol_example_robot/speed_bridge odometry:=wheels mode:=sensors
```

| Check | Pass |
|---|---|
| `ros2 topic hz /wheel/odom` | about 20 |
| `ros2 topic hz /odom` | about 50 |
| Push 1 m | x of `/odom` grows by 0.98 to 1.02 |
| Turn 10 times by hand | Angle within 10°, thanks to the gyro |

Then change `alpha1` … `alpha4` in `nav2.yaml` to 0.2, and `correlation_search_space_dimension` in `slam.yaml` to 0.5.

If your bridge sends the wheel data in another form: publish `nav_msgs/msg/Odometry` on `/wheel/odom` with `twist.linear.x`, `twist.angular.z` and their `covariance`. The covariance is the square of the expected error; a value of 0 is not allowed for a used value.

## An IP camera for watching

A network camera with RTSP does not need ROS. The video goes over the network directly to the viewer. Keep it away from the driving:

| Rule | Reason |
|---|---|
| The camera goes to its own network connection or a switch, not over USB of the Pi | USB is shared with the LiDAR |
| The robot computer does not decode video | One stream can cost a whole core of a Pi 4 |
| Detection of persons, open doors, lights runs on a second computer | Navigation must never wait for it |
| The camera must not reach the internet | Block it in the network; change its standard password |

**Picture of the camera at each patrol point.** Many cameras offer a still picture under an HTTP address (see the manual of the camera). In `task()` of your mission:

```python
import urllib.request
def task(node, number):
    try:
        data = urllib.request.urlopen('http://192.168.10.50/snapshot.jpg', timeout=3).read()
        with open(f'/home/me/photos/{time.strftime("%H%M%S")}_{number}.jpg', 'wb') as f:
            f.write(data)
    except OSError as e:
        node.get_logger().warning(f'no picture: {e}')
```

The robot stands still while this runs, so the picture is sharp. The path `snapshot.jpg` is only an example.

**Results of a detection program** can come back into ROS: a small node on the second computer publishes `/patrol/finding` (`std_msgs/msg/String`), and a node on the robot writes it into a file together with the position. This is information for people. Do not use it for stopping the robot.

Recording people needs a legal reason in most countries. Clarify that before you install the camera.
