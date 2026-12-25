# Finding the place: AMCL and SLAM

## Two different questions

| | Mapping | Navigation |
|---|---|---|
| Known | nothing | the map |
| Wanted | map **and** position | position |
| Program | SLAM Toolbox | AMCL |
| Publishes | `/map`, `map → odom` | `map → odom` |

Both correct the odometry. They do not move the robot in the frame `odom`; they move the frame `odom` in the map. Therefore the path of the robot in `odom` stays smooth, and the controller does not see a jump.

## AMCL: many guesses

AMCL is a *particle filter*. Imagine 1000 invisible robots on the map, each one a guess: "maybe I am here".

1. **Move.** Odometry says "0.05 m forward". All guesses move by that, each with a slightly different random error (`alpha1` to `alpha4`).
2. **Compare.** For each guess: if I were here, how well would the present scan fit to the map? Good guesses get a large weight.
3. **Select.** New guesses are drawn, more of them near the good ones. Bad ones die out.

The result is the middle of the group. In RViz you see the group as *Amcl Particle Swarm*.

![The three steps of AMCL](img/amcl.svg)

### How the comparison works

Before the start, a table is calculated from the map: for each cell the distance to the nearest wall. For a guess, the end points of the beams are looked up in this table. Point on a wall: distance 0, good. This model is called *likelihood field*. It is fast, because one lookup per beam is enough, and tolerant of small errors in the map.

### The number of guesses

It changes between `min_particles` 300 and `max_particles` 1500. If the group is tight, few are enough.

### When AMCL gets lost

| Reason | Sign | Remedy |
|---|---|---|
| Wrong start position | Dots beside the walls from the beginning | 2D Pose Estimate again |
| Robot was lifted and carried | Dots suddenly beside the walls | 2D Pose Estimate |
| Many moved objects | Group becomes wide | `laser_model_type: likelihood_field_prob`, or a new map |
| Long equal corridors | Position slides along the corridor | Objects with a clear shape; `alpha3` smaller with good odometry |
| Wheels slip (`odometry:=wheels`) | Errors after thresholds | `alpha` values 0.2 to 0.3 |

AMCL does **not** notice itself that it is wrong, if the wrong place looks similar. Your check is the picture in RViz.

### Values

| Name | Here | Effect |
|---|---|---|
| `alpha1` turning noise from turning | 0.05 | Larger: spreads the guesses more; finds back more easily; jitters more |
| `alpha2` turning noise from driving | 0.05 | |
| `alpha3` distance noise from driving | 0.05 | |
| `alpha4` distance noise from turning | 0.05 | |
| `sigma_hit` | 0.05 m | Expected error of LiDAR and map |
| `max_beams` | 120 | Beams used; more = more exact and more computing |
| `update_min_d`, `update_min_a` | 0.05 | New calculation after this movement |
| `laser_max_range` | 16 m | Longer beams are not used |

The value 0.05 for the alphas is much smaller than the usual 0.2, because the odometry of this project is good. **With wheel odometry, raise them.**

## SLAM Toolbox: a net of scans

SLAM (*simultaneous localization and mapping*) must solve a puzzle: to draw a map you need the position, to find the position you need the map.

SLAM Toolbox stores one scan every 0.4 m or 23° and connects it to the previous ones. The connection says: "this scan was taken 0.41 m ahead and 2° to the left of that one". So a net is made, called a *pose graph*.

![The net before and after closing the round](img/slam.svg)

**Closing the loop.** When the robot returns to a known area, the present scan is compared with the old ones there. If it fits, a new connection is made between the end and the beginning. It shows how much error was collected during the round, for example 20 cm. An optimisation program (Ceres) distributes these 20 cm over the whole round, so that all connections fit as well as possible. In RViz the map suddenly jumps into the right shape. This is the reason why you should drive rounds.

**The danger.** If two different places look alike, for example two equal offices, a wrong connection destroys the map. The limits for that are `loop_match_minimum_response_coarse` and `_fine`. The delivered values, 0.45 and 0.55, were found by replaying one recorded drive again and again.

### Values

| Name | Here | Effect |
|---|---|---|
| `resolution` | 0.05 m | Size of a cell. 0.025 needs four times the memory |
| `minimum_travel_distance` | 0.4 m | Smaller = denser net, more computing |
| `correlation_search_space_dimension` | 0.3 m | Search window for the next scan. Must be larger than the odometry error. With wheel odometry 0.5 |
| `loop_search_maximum_distance` | 3 m | How far to look for old places. Must be larger than the collected error |
| `loop_match_minimum_chain_size` | 10 | So many old scans must be there |
| `distance_variance_penalty`, `angle_variance_penalty` | 0.1, 0.2 | Smaller = the odometry is trusted more |
| `max_laser_range` | 16 m | Longer beams are not drawn |

## Could the robot start anywhere without help?

AMCL has the service `/reinitialize_global_localization`, which spreads the guesses over the whole map. Then the robot must be driven around by remote until only one group is left. In a building with many equal rooms this can end in the wrong place. A marked starting place is simpler and safer. If you try it, raise `max_particles` to 5000 or more.
