# Making a map

## What a map is

Two files: a grey picture (`.pgm`) and a small text file (`.yaml`). One pixel is 5 × 5 cm. Black = wall, white = free, grey = unknown.

![A finished map of the simulated building](img/map_example.png)

```yaml
image: site.pgm
resolution: 0.050             # m per pixel
origin: [-1.243, -1.834, 0]   # position of the lower left corner of the picture, in m
occupied_thresh: 0.65
free_thresh: 0.196
```

The point (0, 0) of the map is where the robot stood when mapping began, and +x is where it looked. **Mark this place on the floor with tape.** Later it is a perfect starting place.

## Preparing the building

- Open all doors that the robot will use, and close those that it must not use.
- Move things away that do not normally stand there. Everything the LiDAR sees becomes part of the map.
- Ask people to stay out of the way. Someone walking behind the robot leaves traces.
- Cover glass walls and mirrors at LiDAR height with paper strips if possible.

## Driving

```bash
sudo systemctl stop patrol                                       # normal terminal
ros2 launch patrol_robot_bringup robot.launch.py mode:=mapping
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger     # second terminal
```

Watch it on the laptop with `bash run.sh view`. Drive with the remote:

| Do | Why |
|---|---|
| Stand still for 3 seconds after the start | The gyro is measured |
| Drive slowly, 0.2 m/s, and turn slowly | More scans for each place |
| Drive a **round** and return to the start early | The program recognises the place and corrects the whole map ("loop closing") |
| First the large round, then the rooms | Errors are corrected before details are added |
| Enter each room and turn once slowly | The corners behind the door |
| Drive through long corridors twice, in both directions | Little information along the corridor |
| Finish at the starting point | |

![RViz while a map is being made](img/rviz_mapping.png)

## Saving

While the mapping is still running:

```bash
mkdir -p ~/maps
ros2 run nav2_map_server map_saver_cli -f ~/maps/site
```

`Map saved successfully` must appear. The name `site` is the one that the automatic start looks for.

If you want to continue the map later, also store the internal state of SLAM Toolbox:

```bash
ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph "{filename: '/home/me/maps/site_graph'}"
```

## Is the map good?

| Check | Pass |
|---|---|
| Walls | One thin line each, straight |
| Start and end | No double walls where the round closed |
| Three rooms measured with a tape | Within 5 cm (use *Measure* in RViz) |
| Corridor length | Within 1 % |

## Repairing a bad map

| Fault | Try, in this order |
|---|---|
| Walls thick or doubled after turning | Chapter 17, step 3 (`beam_time_reversed`, `lidar_yaw`, `lidar_x`); then drive slower |
| End does not meet the start | Drive the round once more; `loop_search_maximum_distance` 3 → 6; `loop_match_minimum_response_fine` 0.55 → 0.45 in `slam.yaml` |
| Different rooms on top of each other | False recognition: raise `loop_match_minimum_response_fine` to 0.65 |
| Corridor too short | Long bare walls: put a few boxes along the corridor while mapping, or use wheel odometry |
| Traces of people | Edit the picture |

### Editing the picture

Open the `.pgm` file with GIMP on any computer and paint: white (254) = free, black (0) = wall, grey (205) = unknown. **Do not change the size of the picture**, and save it as `.pgm` again ("raw").

Useful changes: remove traces of people; draw a black line across a staircase or a forbidden area; close a glass wall that the LiDAR did not see. A black line really is a wall for the planner. It is the simplest way to forbid an area.

!!! danger "Lines on the map do not replace a barrier"
    If the position is wrong by a metre, the painted line is at the wrong place too. Secure stairs mechanically.

## Using a map of the old program

```bash
ros2 run patrol_robot_navigation import_old_map ~/PiCounter/floor4_lidarMap.bmp ~/maps/site
```

The bitmap is only read. The program turns it upside down, because the old program counted rows from the top and ROS counts from the bottom. Check afterwards that the LiDAR dots lie on the walls; if the map is mirrored, do not use it.

## When must the map be renewed?

Moved furniture is no problem as long as most walls are unchanged: the robot avoids things that are not on the map. Make a new map when more than about a third of what the LiDAR sees has changed, or when the Amcl particles become a wide cloud in some areas.
