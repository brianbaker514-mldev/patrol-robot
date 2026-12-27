# Part I: Understand the system {.part}

# About this guide

## Who this guide is for

This guide is for people who want to **build, run, understand or change** a patrol robot with this project. It assumes that you can use a computer, copy files and type a command into a terminal. It does not assume that you know ROS, robotics or Linux well. Words that are special are explained where they first matter, and again in the glossary.

You can use this guide without the internet and without other books. Where a deeper source helps, it is named; the complete ROS 2 and Nav2 manuals are in the project folder under `docs/manuals/index.html`.

## What you can do with it

| You want to … | Read |
|---|---|
| Try the software on a laptop, without a robot | Chapters 9, 15 and 16 |
| Run the existing robot (Raspberry Pi 4, RPLIDAR S2, STM32) | Chapters 9 to 20, in order |
| Build a new robot from nothing | Chapters 2 to 8, then 33 (a complete example) |
| Put this software on another robot that you already have | Chapters 4, 8, 10, 14 and 29 |
| Understand why it works | Chapters 21 to 26 |
| Add a sensor, a task or a second robot | Chapters 28 to 32 |
| Find out why something does not work | Chapter 34 |
| Get a quick answer to a practical question (glass walls, people, restricted areas …) | Chapter 37 |
| Look up a setting, topic or command | Chapters 10, 35 and 36, and the appendix |

## How the text is marked

Commands look like this. Type them without the text after `#`, which is only an explanation:

```bash
patrol ros2 topic hz /scan        # how many LiDAR measurements arrive per second
```

!!! danger "Danger"
    A person can be hurt or the robot damaged. Do not skip it.

!!! warning "Attention"
    A common mistake, or something that costs hours if you miss it.

!!! note "Good to know"
    Helpful, but you can continue without it.

**Pass** after a step means: this is the result you need before you go on. If you do not get it, stop and use chapter 34.

## What is proven, and what is not

Please read this before you trust the robot. The software was tested in a **simulator** that imitates the building, the LiDAR, the IMU and the motor controller down to the bytes on the serial cables. It was **not** tested on a real robot by the author.

| Statement in this guide | How sure is it? |
|---|---|
| The installation works without internet on Ubuntu 22.04 | Tested in a clean system, and on a real virtual machine |
| The installation works on Raspberry Pi OS | Tested on Debian 12, the system it is based on, but on an Intel processor |
| The robot drives, avoids obstacles and stops on faults | Tested in the simulator; the numbers are in the test report |
| The messages of the existing STM32 | Read from the working old program; their effect on the real motors was not measured |
| The example board of chapter 8 | Program compiled and run against simulated motors, never on real hardware |
| Speeds, distances, tuning values | Good starting values. **Measure on your robot** |

In the code, every value that must be checked on a real robot is marked `REPLACE-WITH-REAL`:

```bash
grep -rn REPLACE-WITH-REAL ~/patrol_ws/src ~/patrol_ws/deploy
```

!!! danger "This software is not a safety system"
    The supervisor, the collision monitor and all software stops are helpful, but they are not certified. A robot that can hurt somebody needs an emergency stop button that cuts the motor power in hardware, without any computer. Chapter 6 shows how to build it.

## The project folder

After the installation the project is in `~/patrol_ws` (`~` is your home folder). These are the places you will use:

| Place | Content |
|---|---|
| `~/patrol_config.ini` | **The settings of your robot.** The file you change most often |
| `~/patrol_ws/src/` | The source code, one folder per package |
| `~/patrol_ws/docs/` | This guide, the researcher guide, the manuals |
| `~/patrol_ws/deploy/` | Start scripts, service files, the template of the settings file |
| `~/patrol_ws/scripts/` | Tools for the developer: record a test, build the offline packages |
| `~/maps/` | Your maps |
| `/opt/patrol/` | ROS and all other programs. You never need to change anything there |

The researcher guide (`docs/2_RESEARCHER_GUIDE.md`) is the short checklist for the first tests of the existing robot. This guide explains the same steps in more depth and covers everything around them.
