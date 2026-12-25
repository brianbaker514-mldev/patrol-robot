# The system at a glance

## What the robot does

The robot drives by itself through a building along a route, avoids obstacles, and stops when something is wrong. To do that it must answer four questions again and again:

| Question | Who answers it | How often |
|---|---|---|
| Where am I? | `laser_odometry` and `amcl` | 50 times and about 10 times per second |
| Which way leads to the goal? | the planner of Nav2 | about once per second |
| How fast and in which direction now? | the controller of Nav2 | 20 times per second |
| Is it safe to move at all? | collision monitor, supervisor, motor board | 20 times per second or more |

Before it can do this, it needs a **map**. The map is made once, by driving the robot through the building with the remote control.

## The two computers

![The two computers and the parts of the robot](img/computers.svg)

- **The robot computer** (Raspberry Pi 4) runs everything that is needed for driving. It works without the laptop.
- **The laptop** shows the map in a window, sets goals and is used for development. It also runs the simulator. If the laptop is switched off during a drive, the robot continues.
- **The motor board** (an STM32 in the existing robot) turns the wheels. It receives commands from the robot computer over a serial cable and from the remote control by radio.

Why is the motor board a separate computer? A Raspberry Pi with Linux may sometimes react a few hundredths of a second late. For planning this does not matter. For controlling the current of a motor it does. A small board without an operating system always reacts in time, and it can still stop the motors when the big computer has crashed.

## The way of the data

![From the sensors to the wheels](img/dataflow.svg)

Follow one turn of the LiDAR through the picture:

1. The LiDAR driver publishes 3240 distances as `/scan_raw`, ten times per second.
2. `laser_odometry` corrects them, because the robot moved during the measurement, and compares them with the last measurements. The result is the movement of the robot (`/odom`) and a clean scan (`/scan`).
3. `amcl` compares the scan with the map and corrects the position on the map.
4. The planner calculates a route on the map. The controller follows it and says for example "0.3 m/s forward, 0.1 rad/s to the left".
5. `velocity_smoother` limits the acceleration. `collision_monitor` looks at the scan once more and slows down in front of obstacles.
6. `patrol_supervisor` lets the command pass only if the robot is in the mode AUTO and all parts are healthy.
7. The bridge translates the speed into the messages of the motor board.

Every arrow is a **topic**, a named stream of messages. That is the most important design idea of this project: *each station knows only its topics, not its neighbours.* You can exchange the LiDAR, the motor board or the odometry, and the other stations do not notice.

## The packages

A package is a folder with programs that belong together. All of them are in `src/`:

| Package | What it contains | Language |
|---|---|---|
| `patrol_robot_bringup` | The launch file that starts everything, settings, RViz view | YAML, Python |
| `patrol_robot_description` | Size of the robot and position of the sensors | XML, YAML |
| `patrol_laser_odometry` | Movement from LiDAR and gyro | C++ |
| `patrol_imu_cmp10a` | Driver of the IMU, and its one-time set-up | Python |
| `patrol_stm_bridge` | Messages of the existing STM32, bench test, reader of the settings file | Python |
| `patrol_safety` | The supervisor | Python |
| `patrol_robot_navigation` | Settings of Nav2 and SLAM Toolbox, maps, routes, route program | YAML, Python |
| `patrol_robot_simulation` | The simulator and automatic tests | Python |
| `patrol_example_robot` | **Example of another robot:** motor board that accepts speeds, wheel odometry, an own node, a mission | Python, C++ |
| `third_party/sllidar_ros2` | The driver of the LiDAR maker, unchanged | C++ |

Everything else (ROS itself, Nav2, SLAM Toolbox, RViz) is installed as finished packages.

## The four modes

The robot is always in exactly one mode. Only the supervisor changes it.

![Modes of the robot](img/modes.svg)

| Mode | Who drives | How to get there |
|---|---|---|
| INHIBITED | Nobody. The state after every start | `/patrol/stop` |
| MANUAL | A person with the remote control | `/patrol/enable_manual`, or simply use the remote during AUTO |
| AUTO | The navigation | `/patrol/enable_auto`; refused if something is not healthy |
| FAULT | Nobody. A person must look first | automatically, when a check fails during AUTO |

The robot never changes to AUTO by itself: not after switching on, not after a fault, not when the cable is plugged in again.

## Decisions behind the design

| Decision | Reason | When another choice is better |
|---|---|---|
| ROS 2 Jazzy with Nav2 | The largest open collection of tested robot software, supported until 2029 | Very small robots without Linux |
| 2D LiDAR as the main sensor | Exact, works in the dark, low computing load | Stairs, shelves, glass: add a depth camera or ultrasonic sensors |
| Odometry from LiDAR + gyro | The existing motor board has no usable wheel data | Long empty corridors, or good encoders: `odometry:=wheels` |
| Own small simulator | Tests the real drivers and bytes, needs no graphics card | Slopes, 3D sensors: Gazebo |
| Everything offline | The robot's site has no internet | With internet, ordinary `apt` packages are simpler |
| Settings in one text file | A person without programming knowledge can change them | |
