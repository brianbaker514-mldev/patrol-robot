# Serial devices with fixed names

## The problem

USB devices get their names in the order in which Linux finds them: `/dev/ttyUSB0`, `/dev/ttyUSB1`, `/dev/ttyACM0`. After a restart the order can be different. Then the LiDAR driver talks to the motor board.

The solution is a **udev rule**: it gives a device a fixed second name, for example `/dev/patrol_lidar`.

## Which device is which?

Plug in only one device and look:

```bash
ls -l /dev/ttyUSB* /dev/ttyACM* /dev/serial/by-id/
```

Pull it out, repeat, and compare. Or watch the messages of the system while you plug it in: `sudo dmesg -w`.

`/dev/serial/by-id/` already contains names that do not change, as long as every device has its own serial number. If your three devices show three different names there, you can write these long names directly into `~/patrol_config.ini` and skip the rest of this chapter.

## Writing the rules

Cheap USB adapters often have no serial number: two of them look the same. Then use the **USB socket** instead.

**1. Find the socket** of a connected device:

```bash
udevadm info -a -n /dev/ttyUSB0 | grep -m1 'KERNELS=="[0-9]-[0-9.]*"'
```

Answer for example: `KERNELS=="1-1.2"`.

**2. Edit the file with the rules:**

```bash
sudo nano /etc/udev/rules.d/99-patrol.rules
```

One line per device:

```
SUBSYSTEM=="tty", KERNELS=="1-1.1", SYMLINK+="patrol_lidar", MODE="0660", GROUP="dialout"
SUBSYSTEM=="tty", KERNELS=="1-1.2", SYMLINK+="patrol_base",  MODE="0660", GROUP="dialout"
SUBSYSTEM=="tty", KERNELS=="1-1.3", SYMLINK+="patrol_imu",   MODE="0660", GROUP="dialout"
```

`==` compares, `+=` adds. For a device with its own identity, use this instead of the socket:

```
SUBSYSTEM=="tty", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", ATTRS{serial}=="0001", SYMLINK+="patrol_lidar", MODE="0660", GROUP="dialout"
```

**3. Activate and check:**

```bash
sudo udevadm control --reload
sudo udevadm trigger
ls -l /dev/patrol_*
```

**4. Mark the sockets** on the robot with tape. From now on each device must stay in its socket.

## Rights

Only members of the group `dialout` may use serial ports. The installer adds you to it; it works after the next login.

```bash
id                                   # must contain dialout
sudo fuser -v /dev/patrol_base       # which program uses the port now?
```

## Typical problems

| Message | Cause |
|---|---|
| `Permission denied` | Not in the group `dialout`, or not logged in again since |
| `No such file or directory` | Wrong name, cable, or device without power |
| `Device or resource busy` | Another program uses it: the automatic start (`sudo systemctl stop patrol`), a terminal program, the old software |
| Device disappears after seconds | Too little current from the USB port, or a bad cable |
| An Arduino restarts when the port is opened | Normal. The bridge simply tries again until answers come |
| Ubuntu: device is taken by `brltty` | A service for Braille devices claims some adapters: `sudo systemctl disable --now brltty-udev brltty` |

In a VMware machine a USB device must first be connected to the virtual machine: menu *VM → Removable Devices → … → Connect*.
