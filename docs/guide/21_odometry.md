# Part V: How it works inside {.part}

# Odometry: measuring the movement

You can operate the robot without Part V. Read it when you want to change something important, or when a problem cannot be explained from outside.

## The task

Odometry answers: *how did the robot move since a moment ago?* It must be smooth and fast, but it may drift slowly. The correction on the map is the task of the next chapter.

Classic robots count wheel turns. The existing robot cannot: its STM32 stores the position that the computer sends, so its own measurement is lost. Therefore the program `laser_odometry` measures the movement with the LiDAR and the gyro.

## The idea

![How laser_odometry works](img/laser_odometry.svg)

Imagine you hold two transparent sheets with drawings of the same room, made from slightly different places. If you push and turn one sheet until the lines cover each other, you know how you moved between the drawings. That is *scan matching*. The computer does it ten times per second.

Between two scans the gyro reports how fast the robot turns, one hundred times per second. The forward speed is taken from the last match. So `/odom` is published up to 50 times per second, although there are only ten scans.

## Step 1: Zero error of the gyro

A standing gyro does not show exactly 0, but for example 0.005 rad/s. After one minute that would be 17°. The program therefore averages at least 50 measurements at the start, while the robot stands still, and subtracts the average. While driving, it is corrected slowly: each scan match also tells how far the robot really turned.

$$ bias \leftarrow bias + 0.01 \cdot \frac{turn_{gyro} - turn_{scan}}{\Delta t} $$

The small factor 0.01 means: about ten seconds until a change is learnt. A single wrong match can therefore do no harm.

## Step 2: Straightening the scan

One turn of the LiDAR takes 0.1 s. A robot that turns with 0.7 rad/s turns 4° in this time. The first and the last point of the scan do not fit together: a wall gets a step. Each point is therefore moved to where it would have been seen in the **middle** of the turn. This is called *de-skewing*. For this the program must know in which order the points were measured; that is the setting `beam_time_reversed`.

The corrected scan is published as `/scan` with 720 points, one per 0.5°, instead of 3240. If several points fall into the same half degree, the nearest one wins, because near things matter for safety.

## Step 3: Directions of the walls

For each point the neighbours are used to calculate the direction of the wall at that place (the *normal*, a short arrow at right angles to the wall). Points without a clear direction, like leaves of a plant, are left out.

## Step 4: Matching

The new scan is compared with a small map made of the last 12 stored scans. For each point the nearest stored point with a similar wall direction is searched. The error is the distance **to the line of the wall**, not to the point:

$$ e_i = n_i \cdot (R(\theta) \cdot p_i + t - q_i) $$

Here `p` is the new point, `q` the stored point, `n` the wall direction; the wanted values are the rotation `θ` and the shift `t`. This method is called *point-to-line ICP*. Why the line and not the point? The LiDAR never hits exactly the same spot of a wall again. Along the wall this does not matter, and the formula knows that.

The sum of all squared errors is minimised with the Gauss-Newton method. That means: assume the function is almost a parabola, jump to its lowest point, repeat. At most 15 rounds, usually far fewer. Points that lie far from a wall get less weight (*Huber weight*), so that a person who walks through the picture does not pull the result away.

### The long corridor

In a corridor with two smooth walls, all wall directions point across. The robot could be anywhere along the corridor and the picture would look the same. The formula then has no answer in this direction. The solution is a *prior*, a weak rope to the predicted position: its strength is given by `prior_xy` = 0.05 m and `prior_yaw` = 0.01 rad. Where walls give information, they are much stronger than the rope. Where they give none, the robot continues with the last speed.

This works for some seconds, not for a hundred metres. The value `weakest_axis` in `/odom/health` shows it: 0.5 is a perfect room, below 0.03 is a corridor without information.

## Step 5: Accept or refuse

The result counts if at least 35 % of the points lie on known walls, on average at most 8 cm away. Otherwise the robot continues with the prediction for this scan. After more than three lost scans in a row, `/odom/health` reports an error and the supervisor stops the robot.

After 0.25 m or 20° of movement the scan is stored in the small map, and the oldest one is removed.

## How good is it?

In the simulator: 52 m of driving, average error 1.6 cm, largest 3.3 cm, without any wheel sensor. On a real robot expect 0.5 to 2 % of the distance, and worse in long bare corridors. This is an estimate, not a measurement.

## Values you can change

| Value | Where | When |
|---|---|---|
| `output_beams` 720 | `robot.yaml` | 360 for less computing, 1440 for small objects |
| `range_min` 0.15 | `robot.yaml` | Larger, if the LiDAR sees the robot |
| `range_max` 16 | `robot.yaml` | Larger for halls |
| `sigma` 0.02 | `scan_matcher.hpp` | 0.03 for noisy LiDARs like the A1 |
| `prior_yaw` 0.01 | `scan_matcher.hpp` | 0.05 without IMU |
| `max_dist` 0.25 | `scan_matcher.hpp` | Larger for fast robots: speed × 0.1 s must be well below it |
| `max_keyframes` 12 | `scan_matcher.hpp` | More for open spaces, costs computing |

A change in `scan_matcher.hpp` needs `colcon build`.

## The alternative: wheels and gyro

With `odometry:=wheels` another program does this work: `robot_localization`, an *extended Kalman filter*. A Kalman filter keeps an estimate and its uncertainty. With each measurement it asks: which is more certain, my estimate or this measurement? The result lies between both, nearer to the more certain one.

| | LiDAR + gyro | Wheels + gyro |
|---|---|---|
| Needs | Walls within the range | Encoders and a bridge that publishes `/wheel/odom` |
| Slipping wheels | No influence | Wrong position |
| Long corridor | Weak | Good |
| Empty hall | Does not work | Good |
| Computing | 6 % of a PC core | less |

The settings are in `patrol_example_robot/config/wheel_odometry.yaml`: which value of which sensor is used. Speeds only, never positions: two sensors that both report a position would contradict each other sooner or later, and the estimate would jump between them.

With wheels, also change in `nav2.yaml` the values `alpha1` to `alpha4` of AMCL from 0.05 to about 0.2: the position correction must expect more error. And note that `/scan` then comes directly from the LiDAR, without straightening. So turn slowly while mapping.
