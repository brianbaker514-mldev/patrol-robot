# RViz and the simulator: short guide

`bash run.sh` starts the simulator with RViz. Commands below that begin with `patrol` go into a second terminal. More: chapters 15 and 16 of `6_COMPLETE_GUIDE.pdf`.

## First drive
1. `patrol ros2 service call /patrol/enable_auto std_srvs/srv/Trigger` must answer `success=True`.
2. In RViz click **Nav2 Goal**, press on a white place of the map, pull in the wanted direction, release.
3. *Feedback* in the panel on the left becomes `reached`. **Cancel** ends a goal. Everything stops with `patrol ros2 service call /patrol/stop std_srvs/srv/Trigger`.

## What the colours mean
| You see | Meaning |
|---|---|
| Dark lines | Walls on the map |
| Dots along the walls | What the LiDAR sees now. They must lie on the walls |
| Cyan | The **centre** of the robot must not go there, otherwise it could touch |
| Red, pink, purple | Safety margin. Allowed, but avoided if possible |
| White / grey-green | Free / unknown |
| Red curve | Planned path |
| Blue box, green outline | The robot; the outline is 1 cm larger |

**Is it colliding?** Only if the green outline touches a dark line or a LiDAR dot. Overlapping colours are normal, for example in a door.
"Localization: inactive" in the panel is normal too.

## Driving to several points
1. Click **Waypoint / Nav Through Poses Mode**.
2. Click **Nav2 Goal** and set a point. Repeat for each point; they get numbers.
3. **Start Waypoint Following** stops 2 seconds at each point. **Start Nav Through Poses** drives through.

For real patrols use a route file: `patrol ros2 run patrol_robot_navigation patrol_route --route FILE.csv` (researcher guide, step 8).

## Obstacles and faults
```bash
# round object, radius 15 cm. The type is Point, not Points. x, y count from the corner of the simulated building
patrol ros2 topic pub --once /sim/obstacle geometry_msgs/msg/Point "{x: 5.0, y: 3.8, z: 0.15}"
patrol ros2 topic pub --once /sim/obstacle geometry_msgs/msg/Point "{x: 5.0, y: 3.8, z: 0.0}"      # remove it
patrol ros2 topic pub --once /sim/fault std_msgs/msg/String "{data: '+stm'}"                       # pull the STM32 cable
patrol ros2 topic pub --once /sim/fault std_msgs/msg/String "{data: '-stm'}"                       # plug it in again
```
Other faults: `lidar`, `imu`, `motor`. The robot stops and the mode becomes FAULT. To continue: remove the fault, call `/patrol/stop`,
then `/patrol/enable_auto`, then set a new goal.

## Raspberry Pi: three checks after the installation
```bash
systemctl status patrol                 # active (running). Leave with q
patrol ros2 topic hz /scan              # about 10 per second: LiDAR and odometry work. Ctrl+C ends it
patrol ros2 topic hz /imu/data          # 10 as delivered, about 100 after imu_configure
```
Nothing is sent to the motors before you have created `~/.patrol_stm32_ok` (researcher guide).
If the service is not active: `journalctl -u patrol -n 50` shows why.
