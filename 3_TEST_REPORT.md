# Test report - 23 December 2026

**Scope: simulation only.** ROS 2 Jazzy, Nav2 1.3.14 and SLAM Toolbox 2.8.5 were run for real (RoboStack
packages, Intel Xeon 2.1 GHz). The robot, sensors, STM32 firmware and Zigbee link were simulated. The STM32
and IMU were emulated on virtual serial ports, so the real drivers were exercised. Nothing here proves
behaviour on the physical robot.

Simulated robot: 0.40 x 0.30 m, 0.30 m/s, real speed 93 % and turning 80 % of command, motor lag 150 ms,
STM32 delay 30 ms, S2 noise model, gyro bias 0.3 deg/s, building 12 x 8 m.

## Results
| Test | Result |
|---|---|
| Unit tests | 30 passed |
| Odometry, 52 m survey, no wheel sensors | mean error 1.6 cm, max 3.3 cm, heading max 0.9 deg |
| Map against true walls | 99.7 % of wall cells within 5 cm |
| Navigation, normal | 35 / 35 goals, 0 contacts. Position error mean 3.4 cm, 95 % < 6.6 cm, max 7.1 cm. Heading mean 2.7 deg, max 4.0 deg |
| Navigation, heavy slip and double lag | 6 / 6, 0 contacts, max 5.2 cm, but slower |
| "Heading" vector firmware, text protocol | 3 / 4; one failed to finish the final turn. "Mix" is preferred |
| Object appears 0.60 m ahead at 0.28 m/s (8x) | 0 contacts, smallest gap 19 cm |
| Object appears 0.25 m ahead at 0.28 m/s (10x) | 0 contacts, first reaction 0.10 s mean / 0.15 s max, standstill 0.80 s, 13 cm |
| Only door blocked | Gives up after 26 s, no contact; succeeds after the door opens |

| Fault while driving | Stops in | Travel |
|---|---|---|
| LiDAR data stops | 0.8 s | 14 cm |
| RS232 lost, STM32 watchdog present | 0.7 s | 12 cm |
| **RS232 lost, NO STM32 watchdog** | **never** | **2.7 m, then hits the wall** |
| Motor power lost | 0.4 s | 4 cm; stays stopped |
| Operator stop service | 0.45 s | 5 cm |
| IMU data stops | FAULT, no contact | - |
| Remote takes over | Pi notices in 1.25 s (0.3 s with STM32 status) | remote drives |

## Latency: obstacle appears -> robot reacts
| Stage | Measured here | Estimate on Pi 4 |
|---|---|---|
| LiDAR turn (10 Hz) | 0-100 ms | same |
| Scan correction and matching | 2-9 ms | 10-40 ms |
| Nav2 20 Hz loops | 0-100 ms | same |
| Supervisor + bridge + serial | 4.4 ms mean, 5.8 ms (95 %) | 10-25 ms |
| STM32 control delay | 30 ms (assumed) | UNKNOWN |
| Motor response | 150 ms (assumed) | UNKNOWN |
| **First STM32 command change** | **100 ms mean, 150 ms max** | **150-300 ms** |
| **Standstill from 0.28 m/s** | **0.8 s, 13 cm** | **1.0-1.5 s, 15-30 cm** |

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

## Defects found and fixed during testing
1. Supervisor crashed when reporting a fault (robot still stopped through the bridge timeout).
2. Default SLAM settings created false loop closures and a badly smeared map.
3. "Heading" mode sent zero when asked to turn on the spot.
4. Two copies of the software could run together; the second start is now refused.
5. Robot could resume by itself if motor power returned within 2-3 s; reduced to about 1.2 s. STM32 rule A4 removes it fully.

## Not tested
Real hardware of any kind; ARM64 build; the offline bundle with ROS packages (the ROS package server was not
reachable here; only the local-repository mechanism was tested, with ordinary Ubuntu packages); VMware networking;
RViz; moving people; glass; long corridors; patrol waypoints; stairs; Orange Pi.
