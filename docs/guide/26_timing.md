# Timing, computing load and memory

## From the obstacle to the brake

A robot reacts late, always. The question is how late. These are the stations (measured in the simulator on a PC; estimates for a Raspberry Pi 4):

| Station | PC | Raspberry Pi 4 (estimate) |
|---|---|---|
| The LiDAR beam passes the obstacle again | 0–100 ms | the same |
| Straightening and matching the scan | 2–9 ms | 10–40 ms |
| Controller and collision monitor (20 Hz) | 0–100 ms | the same |
| Supervisor, bridge, cable | 4 ms, at most 6 ms | 10–25 ms |
| Motor board | 30 ms (assumed) | unknown |
| Motors | 150 ms (assumed) | unknown |
| **First changed command** | **100 ms, at most 150 ms** | **150–300 ms** |
| **Standstill from 0.3 m/s** | **0.9 s, 19 cm** | **1.0–1.5 s, 20–35 cm** |

You can see that the LiDAR and the 20 Hz loops cause most of the delay, not the programming language. Python in the supervisor costs a few milliseconds.

## Why is odometry in C++ and the rest in Python?

`laser_odometry` compares hundreds of points with thousands of stored points, up to 15 times per scan. In C++ this takes a few milliseconds, in Python it would take many times longer. The bridge handles 38 bytes ten times per second; Python is fast enough for that and easier to change.

## The load

Share of **one** core of a PC: Nav2 26 %, supervisor 12 %, bridge 6 %, odometry 6 %, IMU 4 %. Together 54 %.

A core of a Raspberry Pi 4 is about four to five times slower, so expect two to three of its four cores to be busy. **This is an estimate, and it is the largest risk of the Pi 4.** Measure it (chapter 17, step 10). If the idle time is below 25 %, reduce the load in this order:

| Measure | Where | Loss |
|---|---|---|
| Do not run RViz on the robot | – | none |
| `output_beams` 720 → 360 | `robot.yaml` | Small things at a distance |
| `max_beams` 120 → 60 | `nav2.yaml`, amcl | Little |
| `controller_frequency` 20 → 10 | `nav2.yaml` | Reaction 50 ms later |
| Local costmap 10 → 5 Hz | `nav2.yaml` | Reaction up to 100 ms later |
| `max_rate` of `laser_odometry` 50 → 25 | `robot.yaml` | Below 20 the supervisor limit must be changed |
| Raspberry Pi 5 | | Money |

After each of these, repeat the obstacle test.

## Heat and power

A Raspberry Pi slows down at 80 °C, and also when its supply voltage is too low. Both look like "sometimes the robot stutters". Check:

```bash
vcgencmd get_throttled                          # normal terminal on the Pi. 0x0 = everything is fine
cat /sys/class/thermal/thermal_zone0/temp       # 60000 = 60 °C
```

| Value of `get_throttled` | Meaning |
|---|---|
| `0x0` | Good |
| contains `0x1` | Voltage too low **now** |
| contains `0x4` | Slowed down now |
| contains `0x10000` | Voltage was too low since the start |
| contains `0x40000` | Was slowed down since the start |

Remedy: a 5 V supply with enough current and short thick wires; a cooler.

## Memory

Navigation needs well under 1 GB in this project. 4 GB are enough. If the memory is full, Linux ends a program; `journalctl -k | grep -i "out of memory"` shows it.

## Real time

Linux on the robot computer is not a real-time system. It can happen that a program waits 50 ms. The design allows for this at three places: the time limits of the supervisor have a reserve, the bridge stops by itself after 0.25 s, and the watchdog of the motor board acts after 0.3 s without any help.
