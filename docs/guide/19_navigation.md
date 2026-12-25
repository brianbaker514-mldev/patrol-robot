# Driving by itself: goals and routes

## Starting

On the robot, navigation starts by itself at every boot if `~/maps/site.yaml` and `~/.patrol_stm32_ok` exist. By hand:

```bash
ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=$HOME/maps/site.yaml
```

## Telling the robot where it is

After a start, the robot does not know its place. Three ways:

| Way | How |
|---|---|
| RViz | **2D Pose Estimate** |
| Always start at the marked zero point | Launch argument `start_at_origin:=true` |
| Command | see below |

```bash
ros2 topic pub --once -w 1 /initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
  "{header: {frame_id: map}, pose: {pose: {position: {x: 0.0, y: 0.0}, orientation: {w: 1.0}}}}"
```

Half a metre and 20° of error are allowed; the position is corrected while driving. **Check in RViz that the dots lie on the walls** before you enable AUTO. In a building with many equal rooms, a robot that starts in the wrong one will find everything "right" and drive to the wrong place.

## Enabling and stopping

```bash
ros2 service call /patrol/enable_auto std_srvs/srv/Trigger
ros2 service call /patrol/stop        std_srvs/srv/Trigger
```

Reasons why AUTO is refused:

| Message | Meaning |
|---|---|
| LiDAR scan is stale | No scan for 0.35 s |
| odometry is stale | No `/odom` for 0.25 s |
| scan matching lost | The LiDAR does not recognise its surroundings |
| no localization (map->odom) | No position: 2D Pose Estimate |
| STM32 does not answer | Motor board: cable, supply, E-stop (example board) or fault flag |
| the robot is moving | Wait until it stands |
| clear the fault first with /patrol/stop | It is in FAULT; the reason follows in brackets |

## Patrol routes

A route is a text file with one point per line: x and y in metres on the map, direction in degrees.

```
# x m, y m, heading degrees
2.00, 0.00, 0
3.80, 2.00, 90
-0.20, 2.00, 180
```

**Recording a route** by driving with the remote. Navigation must run and know the position; mode MANUAL:

```bash
ros2 service call /patrol/enable_manual std_srvs/srv/Trigger
ros2 run patrol_robot_navigation patrol_route --record ~/maps/route.csv
```

Drive to a point, press Enter, drive on. `q` and Enter finishes.

**Driving it:**

```bash
ros2 service call /patrol/enable_auto std_srvs/srv/Trigger
ros2 run patrol_robot_navigation patrol_route --route ~/maps/route.csv               # one round
ros2 run patrol_robot_navigation patrol_route --route ~/maps/route.csv --rounds 0    # until stopped
```

How the program behaves:

- It begins with the point nearest to the robot.
- The next point is sent when the robot is closer than 1 m, so it does not stop at each point. The direction in the file counts only for the last point.
- A point that cannot be reached is skipped. Three in a row end the route.
- If the mode is no longer AUTO (stop, fault, remote), the route ends. It does **not** continue by itself.

Good points: in the middle of corridors, in front of and behind doors, 3 to 10 m apart, at least 0.5 m from walls.

## What happens at an obstacle

![What the robot does when something is in the way](img/obstacle.svg)

| Situation | Behaviour |
|---|---|
| Object beside the path | It stays outside the coloured margin |
| Object on the path, space around it | A new path is calculated within about a second |
| Object appears suddenly | The collision monitor reduces the speed, down to stop |
| Everything blocked | It waits, clears the obstacle memory, turns, tries again; then it gives up: `ABORTED` |
| Person stands in the way | It stops. When the person leaves, it drives on (if the goal has not been given up yet) |

Things that the 2D LiDAR does not see are not avoided. Tables: it sees only the legs and may drive under the table top, if the robot is higher than the top is above the floor, it hits it. Paint such tables as black areas on the map.

## Rules for daily operation

- One person is responsible for the robot and can reach the emergency stop.
- Test the emergency stop every day.
- Do not leave boxes, cables or carpets with raised edges on the route.
- After a FAULT look at the robot first, then clear it.
- Charge before the battery is empty: voltage below the limit weakens the motors, and the robot stops in the middle of a corridor.
