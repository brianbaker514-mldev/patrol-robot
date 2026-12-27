# Test report - 25 December 2026

**Scope: simulation only. The real robot, its STM32, LiDAR, IMU, remote and Raspberry Pi were never available.**
ROS 2 Jazzy, Nav2 and SLAM Toolbox ran for real. Robot, sensors, building, STM32 and remote were simulated. The STM32 and IMU
were connected through virtual serial ports, so the real drivers and message bytes were exercised. The STM32 behaviour was
rebuilt from the old Python program; its firmware source was not available. Guide steps 3-6 check these assumptions.

Simulated robot: 0.40 x 0.30 m, 0.30 m/s, motor lag 150 ms, STM32 delay 30 ms, S2 noise model, gyro bias 0.3 deg/s, building
12 x 8 m.

## Results with the messages of the existing robot
| Test | Result |
|---|---|
| Unit tests | 41 passed. One compares our bytes with a copy of the old program's send function |
| Straight driving | 0.30 m/s as commanded; the target runs about 0.16 m ahead |
| Navigation, 3 STM32 variants (normal; fast and inexact; large wheel errors) | 19 / 19 goals, 0 contacts, position error max 8 cm, heading max 4.5 deg |
| STM32 that ignores the target heading | Goals **not** reached; stops safely with FAULT "commanded but not moving". `stm_test left` finds this |
| IMU as delivered (10 Hz) | 4 / 4 goals, 0 contacts, but heading errors of 4-10 deg. On an overloaded PC up to 13.5 deg and one false "LiDAR scan is stale" stop. Do guide step 2 (100 Hz) |
| Making a map by driving through the building | 181 s, 0 contacts, straight single walls, map saved |
| Object appears 0.60 m ahead (6x) | 0 contacts, smallest gap 15.6 cm |
| Object appears 0.25 m ahead (8x) | 0 contacts, smallest gap **5.4 cm**, standstill after 0.89-0.96 s and 17-20 cm |
| Patrol route | 7 points driven, 0 contacts; refused when AUTO is off; ends when the remote takes over |

| Fault while driving | Result |
|---|---|
| STM32 cable pulled | Stops after 0.13-0.15 m, at the last target (earlier design: 2.7 m) |
| LiDAR data stops | Stops in 0.79 s, 0.15 m |
| Motor power lost, operator stop, IMU data stops | Stops, no contact |
| Remote takes over | Noticed after 1.4 s. After release the robot moved 0.20 m and stayed |

## Earlier results (23 December, other STM32 messages, same odometry and mapping)
| Test | Result |
|---|---|
| Odometry, 52 m survey, no wheel sensors | mean error 1.6 cm, max 3.3 cm, heading max 0.9 deg |
| Map against true walls | 99.7 % of wall cells within 5 cm |
| Only door blocked | Gives up after 26 s, no contact; succeeds after the door opens |

## Latency: obstacle appears -> robot reacts (measured 23 December)
| Stage | Measured here | Estimate on Pi 4 |
|---|---|---|
| LiDAR turn (10 Hz) | 0-100 ms | same |
| Scan correction and matching | 2-9 ms | 10-40 ms |
| Nav2 20 Hz loops | 0-100 ms | same |
| Supervisor + bridge + serial | 4.4 ms mean, 5.8 ms (95 %) | 10-25 ms |
| STM32 control delay | 30 ms (assumed) | UNKNOWN |
| Motor response | 150 ms (assumed) | UNKNOWN |
| **First STM32 command change** | **100 ms mean, 150 ms max** | **150-300 ms** |
| **Standstill from 0.3 m/s (25 December)** | **0.9 s, 19 cm** | **1.0-1.5 s, 20-35 cm** |

Remote -> STM32 over Zigbee: 20-50 ms expected on a direct link; more with interference or mesh hops.

## Accuracy expected on the real robot (estimates)
| Quantity | Simulation | Expect on hardware |
|---|---|---|
| Stop position at goal | 3.4 cm mean, 7 cm max | 5-10 cm typical, 15 cm bad case |
| Heading at goal | 2.7 deg mean | 3-6 deg |
| Map | 5 cm | 5-10 cm |
| Odometry drift | 0.05 % | 0.5-2 %; worse in long bare corridors |

## Processor load (share of one core of this PC)
Nav2 26 %, supervisor 12 %, bridge 6 %, odometry 6 %, IMU 4 %: together 54 %. A Pi 4 core is roughly 4-5 times
slower, so expect 2-3 of its 4 cores busy. **This is the largest software risk.** If idle falls below 25 %:
reduce costmap and controller rates, or use a Pi 5.

## Second robot type (package `patrol_example_robot`, 25 December)
Board that accepts wheel speeds; board, encoders and motors simulated. The Arduino program compiles and ran on a PC against two
simulated motors (speed control, watchdog, E-stop, wrongly connected encoder). It has never driven a real motor.
| Test | Result |
|---|---|
| Navigation, 0.40 x 0.30 m, LiDAR + gyro odometry | 8 / 8 goals, 0 contacts, position max 7.1 cm, heading max 8.0 deg |
| The same with wheel + gyro odometry (`odometry:=wheels`) | 5 / 5 goals, 0 contacts, position max 8.0 cm, heading max 7.5 deg |
| "Robot B" of the guide, 0.46 x 0.40 m, LiDAR 12 cm in front | 12 / 12 goals, 0 contacts, position max 8.0 cm, heading max 8.4 deg |
| Robot B, object appears 0.60 m ahead (4x) | 0 contacts, smallest gap 21 cm |
| Faults: LiDAR, cable, motor power, IMU, operator stop, remote | Stops every time and stays stopped; at most 0.15 m after a fault |

## Practical situations (simulator, 27 December)
| Test | Result |
|---|---|
| Restricted area painted black in the map, detour possible | Goal reached, 0 contacts, robot centre at least 48 cm from the area |
| Only way painted black | Goal refused, robot does not move |
| Mapping, person walks 1.3 m behind, `view_degrees` 360 | About six false spots in the map, up to 84 cm from the next wall |
| The same with `view_degrees` 270 | No false spots; every black cell within 11 cm of a real wall |

## Installation
Tested in clean containers without any network; `scripts/verify_zip.sh` repeats the first test.
| Test | Result |
|---|---|
| Extract ZIP, `bash install.sh` on Ubuntu 22.04 | Passed, about 5 minutes; the system's own packages unchanged |
| `bash run.sh`, AUTO, goal set with the mouse in RViz | Goal reached |
| Ctrl+C, closing the terminal, closing RViz | All programs stop |
| Installing a second time, from a folder with spaces in its name | Passed; settings kept |
| `sudo bash /opt/patrol/uninstall` | Everything removed; project and settings kept |
| Real VMware virtual machine, Ubuntu 22.04 Desktop (done by the user) | Installation, goals, 8 waypoints and an obstacle worked |
| Debian 12 (base of Raspberry Pi OS), role `pi`, on an Intel processor | Passed |
| C++ programs for the Pi (ARM) | Compiled; both start in an emulator |


## Not tested
Real hardware of any kind; the installation on a real Pi (ARM); the real speed, precision and turning of the STM32; remote priority on
the real robot; moving people; glass; long corridors; stairs; the whole 296 m route.
