# Coordinates, units and a little mathematics

## Units

ROS uses metres, seconds, kilograms and radians, everywhere. Only a few places in this project use other units, and they say so: the route files contain degrees, and the motor boards use centimetres or millimetres in their messages.

| Quantity | Unit | Example |
|---|---|---|
| Length | m | 0.30 |
| Speed | m/s | 0.30 = 1.1 km/h, slow walking |
| Angle | rad | 3.1416 rad = 180° |
| Turning speed | rad/s | 0.7 rad/s = 40° per second |

Degrees to radians: multiply by 0.01745. Radians to degrees: multiply by 57.3.

## Directions

![Directions on the robot, seen from above](img/axes.svg)

- **x** points forward, **y** to the left, **z** up.
- Angles are positive **counter-clockwise**, seen from above. Turning left is positive.

These rules hold for the robot, for each sensor and for the map. If you remember only one thing from this chapter: *forward is +x, left is +*.

## The frames

![The tree of frames](img/tf.svg)

| Frame | Where it is | Who publishes it |
|---|---|---|
| `map` | Fixed to the building. Its origin is where the robot stood when mapping began | SLAM Toolbox or AMCL publish `map` → `odom` |
| `odom` | Also fixed, but it drifts slowly. The movement in it is always smooth, without jumps | `laser_odometry` (or the wheel filter) publishes `odom` → `base_link` |
| `base_link` | On the floor, under **the point around which the robot turns on the spot** | |
| `laser` | In the middle of the LiDAR, turned like its zero direction | `robot_state_publisher`, from the settings file |
| `imu_link` | In the IMU | `robot_state_publisher` |

Why two fixed frames? The odometry is smooth, but its error grows. The position from the map is correct, but it jumps by a few centimetres when a correction arrives. The controller needs smooth data, so it works in `odom`. The planner needs the correct place, so it works in `map`. The transform `map` → `odom` is exactly the correction between both.

### Where exactly is base_link?

For a robot with two driven wheels it is the middle between the two wheels, on the floor. It is **not** the middle of the housing, unless both are at the same place. All sensor positions are measured from there:

![Measuring the position of the LiDAR](img/measure.svg)

In the picture the LiDAR sits 0.12 m in front of the wheel axis and 0.02 m to the right, so `lidar_x = 0.12` and `lidar_y = -0.02`.

If this point is wrong by 5 cm, the robot seems to swing sideways when it turns, and walls in the map become thick.

## The yaw of a sensor

`lidar_yaw` is the direction of the LiDAR's own x axis, seen from the robot. If the LiDAR is mounted with its zero direction to the front, it is 0. Mounted with the cable to the front it may be 3.1416 (half a turn). The LiDAR driver of this project counts from the side opposite to the zero mark of the old program, therefore the delivered value is 3.1416.

You do not need to calculate it: put a box in front of the robot and look where it appears in RViz (chapter 17).

## Rotation as a quaternion

In ROS messages a direction is not written as an angle but as four numbers, a *quaternion*. For a robot on a flat floor only two of them matter:

$$ z = \sin(\text{yaw}/2), \quad w = \cos(\text{yaw}/2) $$

| Direction on the map | yaw | z | w |
|---|---|---|---|
| +x | 0° | 0 | 1 |
| +y (left) | 90° | 0.7071 | 0.7071 |
| −x | 180° | 1 | 0 |
| −y (right) | −90° | −0.7071 | 0.7071 |

In Python: `yaw = 2 * math.atan2(q.z, q.w)`.

## A robot with two driven wheels

Let `b` be the distance between the middles of the two driven wheels. Then the forward speed `v` and the turning speed `w` of the robot belong to these wheel speeds:

$$ v_{left} = v - w \cdot b/2, \quad v_{right} = v + w \cdot b/2 $$

and the other way round:

$$ v = (v_{right} + v_{left})/2, \quad w = (v_{right} - v_{left})/b $$

**Example.** `b` = 0.25 m, wanted: 0.30 m/s forward and 0.70 rad/s to the left.
Left wheel: 0.30 − 0.70 × 0.125 = 0.2125 m/s. Right wheel: 0.3875 m/s.

The function `wheel_speeds()` in `patrol_example_robot/speed_protocol.py` contains exactly this formula.

The curve that results has the radius `r = v / w`. In the example: 0.30 / 0.70 = 0.43 m. With `v` = 0 the robot turns on the spot; with `w` = 0 it drives straight.

### From wheel turns to position

When the left wheel has rolled `dl` and the right wheel `dr`:

$$ d = (dl + dr)/2, \quad \Delta yaw = (dr - dl)/b $$

$$ x \leftarrow x + d \cdot \cos(yaw + \Delta yaw/2), \quad y \leftarrow y + d \cdot \sin(yaw + \Delta yaw/2) $$

$$ yaw \leftarrow yaw + \Delta yaw $$

This is called *dead reckoning* or wheel odometry. Its weak point is the angle. If `b` is wrong by only 2 %, a full turn is wrong by 7°, and 5 m later the robot is 0.6 m beside its calculated place. That is why a gyro is so valuable: it measures the turning directly.

## Distances for stopping

A robot with speed `v`, reaction time `t` and braking `a` needs this way to stop:

$$ s = v \cdot t + \frac{v^2}{2a} $$

| Speed | Reaction 0.3 s | Braking at 0.8 m/s² | Total |
|---|---|---|---|
| 0.15 m/s | 0.05 m | 0.01 m | 0.06 m |
| 0.30 m/s | 0.09 m | 0.06 m | 0.15 m |
| 0.60 m/s | 0.18 m | 0.23 m | 0.41 m |
| 1.00 m/s | 0.30 m | 0.63 m | 0.93 m |

Double speed means about three times the way. In the simulator, the robot with 0.30 m/s needed 0.17 to 0.20 m. Keep this table in mind when you choose the speed of a new robot.
