# Other kinds of robots

This chapter names the changes. Only the kind of robot "two driven wheels, up to 0.35 m/s" was tested in the simulator. Everything here is a starting point for your own tests.

## Another size

`[robot]` in the settings file is enough up to about 0.6 × 0.6 m. Then check in `nav2.yaml`:

| Value | Rule |
|---|---|
| `inflation_radius` (twice) | Half the diagonal + 0.15 m |
| Local costmap `width`, `height` | At least 3 × length + 2 m |
| `xy_goal_tolerance` | 0.08 to 0.15 |

A long robot (length more than 1.5 × width) should use `SmacPlannerHybrid`: Navfn plans for a point and does not know that the rear swings out.

A **round** robot: in both costmaps delete the line `footprint` and write `robot_radius: 0.25`. The collision monitor uses the outline from the costmap; it works with both.

## Faster

The settings are for 0.30 m/s. The way until standstill grows with the square of the speed:

| Speed | Reaction 0.3 s | Braking with 0.8 m/s² | Together |
|---|---|---|---|
| 0.3 m/s | 0.09 m | 0.06 m | 0.15 m |
| 0.5 m/s | 0.15 m | 0.16 m | 0.31 m |
| 0.8 m/s | 0.24 m | 0.40 m | 0.64 m |
| 1.0 m/s | 0.30 m | 0.63 m | 0.93 m |

Change **together**:

1. `site_config.py`, table `KEYS`: the upper limit of `max_speed`
2. `~/patrol_config.ini`: `max_speed`
3. `nav2.yaml`, `controller_server`: `desired_linear_vel`, `max_lookahead_dist` (speed × 1.5)
4. `nav2.yaml`, `velocity_smoother`: `max_velocity`, `max_accel`, `max_decel`
5. `nav2.yaml`, `collision_monitor`: `time_before_collision` ≥ speed / braking + 0.5 s
6. `nav2.yaml`, `local_costmap`: half the width ≥ 3 × stopping distance
7. STM32 only: `max_lead`. The target must run further ahead, and the way after a broken cable grows with it
8. Board program: `MAX_ACCEL`, and check that `MAX_MM_S` is reached under load

Above about 0.7 m/s a 2D LiDAR with 10 Hz becomes the limit: 7 cm between two scans. And the kinetic energy at 1 m/s is eleven times that at 0.3 m/s. Near people that is another class of machine.

## Four wheels or tracks (skid steering)

They turn by sliding. Keep `odometry:=laser`: wheel data are wrong while turning. The motor board needs more torque for turning. The *effective* wheel distance is larger than the measured one, often 1.3 to 2 times. Find it with the turning test in chapter 7.

If it cannot turn in small steps: `rotate_to_heading_angular_vel` higher, `yaw_goal_tolerance` 0.15.

## Mecanum and omni wheels

They can also drive sideways. If you do **not** need that, use them like a normal robot; everything works as delivered. With sideways driving:

| Place | Change |
|---|---|
| amcl | `robot_model_type: nav2_amcl::OmniMotionModel` |
| Controller | MPPI with `motion_model: "Omni"`, or DWB with `max_vel_y` |
| `velocity_smoother` | The middle numbers: `max_velocity: [0.3, 0.2, 1.0]`, also min, accel, decel |
| Supervisor | `on_cmd()` and `output()` pass only x and turning: add `linear.y` with its limit |
| Bridge | `on_cmd()` reads `linear.y`; four wheel speeds |
| `laser_odometry` | It predicts forward motion only. Slow sideways motion is found by the matching; for more, add `v_y` as for `v_` |

The wheel speeds of a mecanum base, with half the wheelbase `a` and half the track `b`:

$$ v_{fl} = v_x - v_y - (a+b) \cdot \omega \quad v_{fr} = v_x + v_y + (a+b) \cdot \omega $$

$$ v_{rl} = v_x + v_y - (a+b) \cdot \omega \quad v_{rr} = v_x - v_y + (a+b) \cdot \omega $$

(fl = front left, rr = rear right; for the usual mounting, where the rollers form an X when seen from above.)

## Steering like a car

It cannot turn on the spot; the smallest curve has the radius `R`:

$$ R = \frac{wheelbase}{\tan(steering\ angle)} $$

| Place | Change |
|---|---|
| Planner | `nav2_smac_planner::SmacPlannerHybrid`, `minimum_turning_radius: R`, `motion_model_for_search: DUBIN` (forward only) |
| Controller | `use_rotate_to_heading: false` |
| Behaviours | Remove `spin` from `behavior_plugins` **and** use a behaviour tree without `Spin` |
| Goal | `yaw_goal_tolerance` larger, 0.3 |
| Bridge | Steering angle = atan(wheelbase × ω / v). At v = 0: straight, no movement |

The offline packages contain `nav2_smac_planner`.

## Outdoors

This software is made for flat floors inside buildings. Outside: the LiDAR plane hits the ground on slopes, sunlight, rain, few walls. You would need 3D sensors and GPS, and that is another project.

## Driving backwards

It is switched off. If your robot needs it (for example it must leave a dead end and cannot turn):

1. LiDAR must look all around (`view_degrees = 360`)
2. `min_velocity: [-0.1, 0.0, -1.0]`; then the recovery "back up" really drives
3. `allow_reversing` only together with `use_rotate_to_heading: false`
4. STM32 bridge: `Lead.update()` refuses `v < 0` on purpose. The speed board accepts it.
