# Part IV: Operate the robot {.part}

# RViz: seeing what the robot sees

RViz is a window that draws the data of the robot: map, scan, path, position. It is also the simplest way to give a goal.

| Start | Shows |
|---|---|
| `bash run.sh` | Simulator with RViz |
| `bash run.sh view` | Only RViz: for the real robot, on the laptop |

The robot does not need RViz. If you close it on the laptop, the real robot continues. (In the simulator, closing RViz also ends the simulator.)

![RViz while the simulated robot drives to a goal](img/rviz_goal.png)

## The colours of the map

| What you see | Meaning |
|---|---|
| Dark lines | Walls and obstacles on the saved map |
| White or pink dots along them | What the LiDAR measures **now**. They must lie on the walls |
| Cyan | Too close: the **centre** of the robot must not enter, or it could touch |
| Red, pink, purple | Safety margin. Allowed, but the planner prefers to keep away |
| White | Free |
| Grey-green | Unknown: never seen by the LiDAR. The planner does not drive there |
| Red curve | The planned path |
| Square with stronger colours around the robot | The local costmap, 3 × 3 m: the part that is checked live for obstacles. It moves along |
| Blue box with green outline | The robot. The outline is its size plus 1 cm |

### Is it colliding?

Look only at the **green outline** and the dark lines or LiDAR dots. As long as they do not touch, the robot does not touch either. The coloured zones are only a margin: in a narrow door the outline overlaps them, and that is normal.

This is only true if `length` and `width` in the settings are right. If the real robot is larger, it can touch a wall while the picture looks good.

## The buttons at the top

| Button | Use |
|---|---|
| Move Camera | Left button: turn the view. Middle button: move it. Mouse wheel: zoom |
| **2D Pose Estimate** | Tell the robot where it is: press at its place, pull in the direction it looks, release. Needed after each start on the real robot |
| **Nav2 Goal** | Give a goal, in the same way |
| Measure | Distance between two points |
| Publish Point | Move the mouse over the map: the coordinates appear at the bottom |

## The Navigation 2 panel

| Line or button | Meaning |
|---|---|
| Navigation: active | Nav2 runs. `inactive` or `unknown`: not started, or no connection |
| Localization: inactive | **Normal here.** The panel looks for a second manager that this project does not use |
| Feedback | `active` = driving, `reached`, `aborted` = given up |
| Distance remaining, ETA | Estimated |
| Recoveries | How often the robot was stuck and freed itself. Often more than 0: something is wrong |
| **Cancel** | Ends the goal; the robot stops. Not an emergency stop |
| Pause / Reset | Switches Nav2 off for a moment / completely. Not needed in normal operation |

## Driving to several points

1. Click **Waypoint / Nav Through Poses Mode**.
2. Use **Nav2 Goal** several times. Each click adds a point with a number.
3. Click **Start Waypoint Following** (stops two seconds at each point) or **Start Nav Through Poses** (drives through without stopping).

*Num of loops* repeats the round. *Save WPs* and *Load WPs* store the points in a file. For daily patrols use the program `patrol_route` instead (chapter 19): it does not need RViz and ends safely when the mode changes.

## The layers on the left

Switch layers on and off with the check marks:

| Layer | Shows |
|---|---|
| LaserScan | The scan |
| Amcl Particle Swarm | Position guesses. A tight group = the robot is sure. A wide cloud = it is not |
| Map | The saved map |
| Global Planner | Path and margins on the whole map |
| Controller | Local costmap and the short piece of the path that is being followed |
| TF | The frames; useful for checking sensor positions |
| RobotModel | The robot |

*Realsense*, *Docking* and *Selector* belong to functions that this robot does not have.

To add something: **Add** → *By topic* → choose. The view is stored in `patrol_robot_bringup/rviz/patrol.rviz`; use *File → Save Config As…* for your own.

## When RViz shows nothing

| Observation | Cause |
|---|---|
| Red text at *Global Status*: "Frame [map] does not exist" | Navigation or mapping is not running, or no connection to the robot |
| Map, but no robot | No position yet: 2D Pose Estimate |
| Dots beside the walls | The position is wrong: 2D Pose Estimate again; or `lidar_yaw` wrong |
| Everything is empty with the real robot | VMware adapter not bridged, wrong address, or different `ROS_DOMAIN_ID` |
| RViz does not open or closes at once | Graphics driver of the virtual machine: `LIBGL_ALWAYS_SOFTWARE=1 bash run.sh` |
