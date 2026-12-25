# Part II: Build a robot {.part}

# Choosing the hardware

This chapter helps you to choose parts that fit together. The order matters: first the task, then the base, then motors, battery, sensors and computer. If you already have a robot, read the section "Minimum requirements" and continue with chapter 7.

## Start with the task

Write down the answers before you buy anything:

| Question | Why it matters | Example |
|---|---|---|
| Narrowest door or passage | Largest possible width | 0.80 m |
| Steepest ramp, highest threshold | Motor torque, wheel size | 3°, 10 mm |
| Weight to carry | Motor torque, battery | 10 kg |
| Length of one round, rounds per charge | Battery | 300 m, 4 rounds |
| Are people there? | Speed, emergency stop, rules that apply | yes, employees |
| Floor | Wheels | tiles and carpet |
| Stairs or edges downwards | **The LiDAR does not see them** | stairs at the end of a corridor |

!!! danger "Stairs"
    A 2D LiDAR measures in one horizontal plane. It sees no stairs downwards, no low objects and no table tops. If stairs are near the route, use a mechanical barrier, or downward-looking distance sensors that the motor board evaluates itself.

## Minimum requirements of this software

| Part | Requirement |
|---|---|
| Base | Drives forward at a commanded speed and can turn on the spot (two driven wheels or tracks). Other types: chapter 30 |
| Motor board | A serial port or USB. Accepts wheel speeds, or a target point like the existing STM32. Stops by itself when messages stop |
| LiDAR | 2D, 360° or at least 180° in front, 8 m range or more, 5 turns per second or more, with a ROS 2 driver |
| IMU | A gyro for turning (z axis), 50 measurements per second or more. Recommended, not mandatory |
| Computer | 64-bit, 4 cores, 4 GB memory or more, Linux based on Debian 12 or newer, or Ubuntu 22.04 / 24.04 |
| Emergency stop | Cuts the motor power in hardware |

## The base

| Type | Advantages | Disadvantages | Fits this software |
|---|---|---|---|
| Two driven wheels + casters | Simple, cheap, exact, turns on the spot | Casters get stuck at thresholds | **Yes, as delivered** |
| Two driven wheels in the middle, casters in front and behind | Turns in its own circle: the best for corridors | Needs suspension so that both driven wheels always touch the floor | **Yes, as delivered** |
| Four driven wheels, fixed (skid steering) | Good on rough floor | Slides while turning: wheel odometry is bad, high current | Yes, with LiDAR odometry |
| Tracks | Steps, thresholds | Slides, loud, damages floors | Yes, with LiDAR odometry |
| Mecanum or omni wheels | Drives sideways | Sensitive to dirt, inexact, expensive | Yes, with other settings (chapter 30) |
| Steering like a car | Fast, good outdoors | Cannot turn on the spot | Yes, with other settings (chapter 30) |

**Recommendation for a first robot:** round or almost round housing, two driven wheels in the middle, one spring-loaded caster in front and one behind. A round robot can always turn out of a corner without touching anything.

### Size

The width must leave space on both sides in the narrowest door. The software keeps 1 cm around the housing as "touch", and it prefers more. A good rule is

$$ width \le door - 0.30\,m $$

so for a door of 0.80 m at most 0.50 m. Below 0.15 m of space on each side, navigation becomes slow and sometimes gives up.

### Height and stability

Put the battery as low as possible. When the robot brakes with 0.8 m/s², it must not tip. The centre of mass at height `h` and horizontal distance `d` to the front wheel is safe if `h × 0.8 < d × 9.81`, thus `h < 12 d`. With an emergency stop, the braking can be five times stronger: then `h < 2.4 d`.

## Motors

You need two numbers: speed and torque at the wheel.

### Speed

$$ rpm = \frac{v \cdot 60}{\pi \cdot D} $$

With `v` = 0.5 m/s and a wheel diameter `D` = 0.125 m: 0.5 × 60 / (3.1416 × 0.125) = **76 turns per minute** at the wheel. Choose a motor whose rated speed (under load) is about 1.3 to 1.5 times this value, here 100 to 115 rpm. More is wasted: a motor that is much too fast is inexact at low speed.

### Torque

The motors must overcome rolling resistance, ramps and acceleration:

$$ F = m \cdot (9.81 \cdot c + 9.81 \cdot \sin(slope) + a) $$

- `m`: total weight in kg
- `c`: rolling resistance, 0.02 on tiles, 0.05 on carpet
- `slope`: steepest ramp
- `a`: acceleration, 0.5 m/s²

**Example.** 25 kg, carpet, ramp 3°: `F` = 25 × (0.49 + 0.51 + 0.5) = 37.5 N. For one of two wheels with radius 0.0625 m: 37.5 / 2 × 0.0625 = **1.2 Nm**. Gears lose about 30 %, and you want a reserve: choose a rated torque of **2 to 2.5 Nm** per motor. Turning on carpet with casters needs more than driving, so do not save here.

Data sheets often write kg·cm: 1 Nm = 10.2 kg·cm.

### Encoders

An encoder measures the rotation. Without encoders the motor board cannot hold a speed, and the robot does not drive straight. Look for at least 500 edges per **wheel** turn; 1000 to 5000 is good. A usual gear motor with 16 pulses per motor turn (= 64 edges with two channels) and a gear ratio of 40 gives 2560 edges per wheel turn. With a wheel of 125 mm that is 0.153 mm per edge.

### Motor driver

The driver switches the current. Its continuous current must exceed the current of the motor under full load, and its short-time current must exceed the *stall current* (the motor blocked). A motor with 3 A rated and 12 A stall current needs a driver of about 5 A continuous and 15 A peak. A driver with current limit is better than a fuse alone.

## Battery

$$ time = \frac{capacity\,[Wh] \cdot 0.8}{power\,[W]} $$

Typical power needs:

| Part | Power |
|---|---|
| Raspberry Pi 4 under load | 6–8 W |
| RPLIDAR S2 | 2–3 W (up to 7.5 W for a moment at the start) |
| Motor board, IMU, radio | 1–2 W |
| Motors, 25 kg robot at 0.3 m/s on tiles | 10–20 W |
| Voltage converters | 10–15 % loss |

**Example.** 35 W on average, battery 24 V × 10 Ah = 240 Wh: 240 × 0.8 / 35 = **5.5 hours**.

LiFePO4 batteries are heavier than lithium-ion but much harder to set on fire, and they last longer. For a robot that charges inside a building they are the better choice. In every case use a battery with a protection circuit (BMS) and a charger for exactly this battery type.

!!! danger "Lithium batteries"
    A short circuit can start a fire within seconds. Put a fuse as close as possible to the positive pole, never charge a damaged battery, and do not charge unattended until the system has proven itself.

## The LiDAR

| Property | Why | Good value |
|---|---|---|
| Range | Must reach walls almost everywhere | 12 m for offices, 25 m and more for halls |
| Rotations per second | The robot is blind between two scans | 10 |
| Points per turn | Small objects at a distance | 720 and more |
| Works in sunlight | Windows | outdoor type if there is much sun |
| Driver for ROS 2 | Otherwise you write one | `sensor_msgs/LaserScan` |

The installed driver supports the SLAMTEC models A1, A2, A3, C1, S1, S2, S3. Differences that matter for this project:

| Model | Usable range (approx.) | Points per turn | Remark |
|---|---|---|---|
| A1 | 12 m | about 800–1450 | cheap, slower rotation, noisier. Raise `sigma` in `scan_matcher.hpp` to 0.03 |
| A2 / A3 | 12–25 m | about 800–1600 | good for offices |
| C1 | 12 m | about 500 | small and cheap, sufficient for small rooms |
| S2 / S3 | 30–40 m | about 3200 | **recommended**; the settings here are made for the S2 |

Check the data sheet of your exact model; the makers change versions.

## The IMU

Only one value is used: the turning speed around the vertical axis. It must be read at 50 Hz or more, and its zero error (bias) should be stable. The software measures the bias in the first three seconds after the start, so **the robot must stand still then**. The compass of an IMU is useless inside buildings, because steel and motors disturb it, and this project ignores it.

## The computer

| Computer | Suitability |
|---|---|
| Raspberry Pi 4, 4 or 8 GB | Works according to the estimate in the test report, with little reserve. Needs a heat sink or fan |
| Raspberry Pi 5 | About 2 to 3 times faster: recommended for a new robot |
| Mini PC with Intel N100 or similar, 12–19 V | The easiest: fast, uses the same packages as the laptop. Set `PATROL_ROLE=pi` at the installation |
| Raspberry Pi 3, Zero | Too slow |

Use a good SD card (class A2) or better an SSD on USB 3. Cheap cards are the most frequent reason for a robot computer that no longer starts.

## Shopping list of the example robot

This is the robot that is built in chapter 33. Prices change, so none are given.

| Part | Data |
|---|---|
| 2 gear motors with encoder | 24 V, 100 rpm at the wheel, 2.5 Nm, 2560 edges per wheel turn |
| 2 wheels | 125 mm diameter, rubber |
| 2 casters | 50 mm, one of them on a spring |
| Motor driver | 2 channels, 24 V, 10 A, PWM + DIR inputs |
| Motor board | Arduino Mega 2560 |
| Battery | LiFePO4 24 V (8 cells, 25.6 V), 10 Ah, with BMS |
| E-stop button | 2 contacts that open when pressed (2 × NC), latching |
| Safety relay or contactor | coil 24 V, contacts for the full motor current (DC!) |
| Fuses | main 15 A, electronics 5 A |
| Converter 24 V → 5 V | 5 A or more, for the computer |
| Second converter 24 V → 5 V, or powered USB hub | 2 A or more, for the LiDAR |
| Computer | Raspberry Pi 5, 4 GB, active cooler, SSD |
| LiDAR | RPLIDAR S2 |
| IMU | WIT-Motion CMP10A with USB cable |
| Remote control | industrial radio remote or a receiver on the motor board |
