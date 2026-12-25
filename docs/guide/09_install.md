# Part III: Install and configure {.part}

# Installation

## What you need

| | Laptop | Robot computer |
|---|---|---|
| System | Ubuntu 22.04 or 24.04 Desktop, also in VMware | Raspberry Pi OS 64-bit, Debian 12 or Ubuntu 24.04 |
| Processor | Intel or AMD, 64-bit | ARM 64-bit, or Intel/AMD |
| Memory | 4 GB, better 8 GB | 4 GB |
| Free disk space | 9 GB, plus 3 GB for the ZIP and the extracted folder | 7 GB, plus 3 GB |
| Internet | **not needed** | **not needed** |

## Step by step

**1. Get the project.** On any computer with internet: GitHub page → **Code** → **Download ZIP**. The file is about 1.4 GB.

**2. Copy it** to the laptop and to the robot computer, for example with a USB stick.

**3. Extract the whole ZIP on the target computer.** Right click → *Extract Here*, or `unzip patrol-robot-main.zip`. Do not extract it on Windows and copy the folder: Windows changes file rights.

**4. Install.** In the extracted folder:

```bash
bash install.sh
```

Enter your password when asked. Wait for the line `DONE`. This takes 5 to 10 minutes on a laptop and an estimated 15 to 60 minutes on a Raspberry Pi.

**5. Restart** the computer.

**6. Test.** Laptop: `bash run.sh` opens the simulator. Robot computer: `systemctl status patrol` shows *active (running)*.

!!! warning "On the existing robot"
    Stop the old program `main_.py` first and disable its automatic start. Two programs cannot use the same LiDAR and motor board. The old files are not changed.

## What the installation does

ROS 2 Jazzy is made for Ubuntu 24.04. To make it work on other systems, the installer puts a small private Ubuntu 24.04 into one folder, `/opt/patrol/ubuntu`, and installs ROS there. Your own system and its packages stay unchanged.

![Private Ubuntu inside the host system](img/chroot.svg)

| Step on the screen | What happens |
|---|---|
| 1/5 checking the files | Every file is compared with its checksum. Finds incomplete copies |
| 2/5 private Ubuntu 24.04 | Extracts the base system, creates your user inside |
| 3/5 ROS 2 and the project | Installs about 1200 packages from the folder `offline/`, copies the project to `~/patrol_ws`, builds it, runs the unit tests |
| 4/5 clock, network, device names | Clock service, additional network address, rights for serial ports |
| 5/5 automatic start | Only on the robot: a service that starts the software at every boot |

The command `patrol` enters this private system. Your home folder, screen, USB devices and network are the real ones; only the programs come from there. This technique is called *chroot*.

## Options

Write them in front of the command:

| Option | Meaning |
|---|---|
| `PATROL_ROLE=laptop` or `pi` | Default: ARM processor = `pi`, Intel/AMD = `laptop`. **For a robot with a mini PC (Intel) write `PATROL_ROLE=pi`** |
| `PATROL_IP=192.168.10.X` | Address for the cable between laptop and robot. Default: laptop .10, robot .20. `none` = do not touch the network |
| `PATROL_NEED_GB=N` | Demanded free space, if you know better |

```bash
PATROL_ROLE=pi PATROL_IP=192.168.10.21 bash install.sh
```

## Network

![Network between laptop and robot](img/network.svg)

- The robot gets the address 192.168.10.20, the laptop 192.168.10.10, in addition to addresses that already exist.
- The laptop VM needs a **bridged** network adapter to reach the robot. *Host-only* is enough for the simulator.
- Test: `ping 192.168.10.20`

Another address range: install with `PATROL_IP=...` on both computers and change the addresses in `deploy/chrony_pi.conf` and `deploy/chrony_laptop.conf` **before** the installation.

### Clock

ROS rejects measurements that seem to come from the past or the future. So the robot runs a small clock service (chrony) and the laptop follows it. No internet time is needed. Test on the laptop, with the robot connected:

```bash
patrol chronyc tracking          # "System time" must be below 0.01 seconds
```

The *absolute* time may be wrong on a Raspberry Pi without a battery-powered clock. That only affects the dates of your recordings, not the driving.

## Installing again, updating, removing

**Again or a new version:** extract the new ZIP and start `bash install.sh`. Your settings (`~/patrol_config.ini`) and maps stay. The previous project folder is kept as `~/patrol_ws.old.<number>`. If you changed `robot.yaml` or `robot_dimensions.yaml`, your version is kept and the new one is saved beside it with the ending `.new`. Other files that you changed are only in the old folder: copy your changes from there.

**Remove everything:**

```bash
sudo bash /opt/patrol/uninstall
```

Your files stay: `~/patrol_ws`, `~/patrol_config.ini`, `~/maps`, `~/patrol_reports`.

**Backup.** These are the files that you cannot get again. Copy them after every change:

```bash
tar czf ~/robot_backup_$(date +%F).tar.gz -C ~ patrol_config.ini maps
```

## When the installation fails

The complete text is in `/opt/patrol/install.log`.

| Message | Cause and solution |
|---|---|
| `Only N GB free on the disk` | Delete something, or enlarge the virtual disk **and** the partition inside Ubuntu |
| `Files are damaged or missing` | The ZIP was not copied completely. Copy it again, compare the size, extract again |
| `The folder offline/ is missing` | Started from inside the archive window, or only a part was extracted |
| `This Raspberry Pi OS runs in 32-bit mode` | Add `arm_64bit=1` to `/boot/firmware/config.txt`, restart. For a new robot better install the 64-bit version |
| `/opt/patrol is in use` | Restart the computer, try again |
| `INSTALLATION FAILED (install.sh line …)` | Read the lines above it. Starting again is always allowed |
| `WARNING: the robot software did not start` | `journalctl -u patrol -n 50` shows why. Often a mistake in `~/patrol_config.ini` |

## Automatic start on the robot

The service `patrol` starts `deploy/start_robot.sh` at every boot. This script decides what is safe:

| Situation | What is started |
|---|---|
| No map `~/maps/site.yaml` | Sensors and odometry only |
| Map exists | Navigation, in the mode INHIBITED |
| File `~/.patrol_stm32_ok` does not exist | **Nothing is sent to the motor board.** You create this file after the bench tests: `touch ~/.patrol_stm32_ok` |
| The old program `main_.py` is running | Nothing; the service reports the reason |

```bash
sudo systemctl stop patrol          # stop, for example before tests by hand
sudo systemctl start patrol
sudo systemctl disable patrol       # no automatic start any more
journalctl -u patrol -f             # its messages (Ctrl+C ends the display)
```

For another bridge or wheel odometry, add one line to `~/patrol_ws/deploy/start_robot.sh`, directly before the line that begins with `echo "starting:`:

```bash
ARGS+=(bridge:=patrol_example_robot/speed_bridge odometry:=wheels)
```

Then `sudo systemctl restart patrol`. A new installation replaces this file, so keep a note of your change.
