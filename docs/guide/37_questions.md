# Practical questions

Questions that come up when you really stand beside the robot. Each answer is short; the chapter with the details is named.

## Before mapping

### Which system does the Raspberry Pi need?

Raspberry Pi OS ("Raspbian" is its old name) in **64-bit mode**. `uname -m` must show `aarch64`. If it shows `armv7l`, add the line `arm_64bit=1` to `/boot/firmware/config.txt` and restart (chapter 9). Ubuntu is not needed: the installer brings its own.

### Must the laptop be connected while mapping?

No. The Pi makes the map alone; the laptop only shows it live. For the first map, use the laptop: you see mistakes at once.

### Can I use a display on the Pi instead?

For typing commands, yes. RViz is not installed on the Pi, and the display cable holds the robot back. Start mapping, unplug the display, drive, plug it in again **without restarting the Pi**, and save the map.

### How do I connect the laptop?

1. On the Pi, once: `sudo systemctl enable --now ssh`
2. Network cable from the laptop to the Pi.
3. VMware: adapter *Bridged*. In the *Virtual Network Editor*, bridge VMnet0 to the **wired** card, not "Automatic".
4. Restart the virtual machine. `ping 192.168.10.20` must answer.
5. Commands for the Pi: `ssh USER@192.168.10.20`. RViz on the laptop itself: `bash run.sh view`.

Do not unplug the cable while a program runs in an SSH window: the program can end, and an unsaved map is lost. ROS over Wi-Fi out of a virtual machine was not tested.

### Should doors be open or closed?

Open every door that the robot will use. A closed door becomes a wall in the map.

### How long does it take?

At 0.2 to 0.3 m/s, 300 m take 17 to 25 minutes, plus the rooms. Begin with a full battery.

## While mapping

### Does the robot stop by itself when I drive with the remote?

!!! danger "No"
    The remote talks directly to the motor board. Obstacle check and restricted areas do not work then. Only the driver prevents a collision.

### The person with the remote follows the robot. How do I keep them out of the map?

Let the software ignore the area behind the robot, and walk there. In `~/patrol_config.ini`, section `[lidar]`:

```ini
view_degrees = 270          # hides 90 degrees behind the robot. 180 = only the front half
```

- Start mapping again after the change.
- Walk directly behind the robot, 1 to 2 m away. When it turns, walk around with it.
- **Check before the drive:** stand behind it, no dots in RViz where you stand. Step to the side, dots appear.
- Remaining spots can be painted white in the picture of the map (chapter 18).
- After mapping set the value back to 360, unless the robot itself blocks the view.

Tested in the simulator with a person of 36 cm width, always about 1.3 m behind the robot: with 360, about six black spots stayed in the map where nothing stands. With 270 there were none. Not tested with real people.

![The same drive with a person behind the robot. Left: black spots in free space. Right: clean](img/person_behind.png)

### Can I map half today and half tomorrow?

Plan one single drive. Continuing a saved map is not set up here. Save copies during the drive under another name, for example `~/maps/test`.

### Can the LiDAR see glass walls?

**Not reliably.** The laser goes through and measures what is behind. Often it sees the glass only from straight ahead. The robot can take a glass wall for open space and drive into it.

1. Put a non-transparent, matt, light strip on the glass, 10 to 20 cm high, **at the height of the laser plane** and along the whole wall. Do it before mapping and leave it there for ever. Do not forget glass doors.
2. Check in RViz from 1 m and 3 m, straight and at an angle: a continuous line of dots.
3. Check in the finished map that the glass is a continuous black line, and close gaps with black (next section).

Step 3 alone is not enough. It only prevents planning through the glass. The last stop before a collision uses only what the LiDAR sees live. Without strips, the robot needs other sensors, for example ultrasonic (chapter 31).

## Restricted areas and fixed paths

### How do I forbid an area that is really open?

Paint it black in the picture of the map. The planner then treats it as a wall.

```bash
mkdir -p ~/mapedit && cd ~/mapedit                       # on the laptop, normal terminal
scp USER@192.168.10.20:maps/site.pgm .
cp site.pgm site_original.pgm                            # keep the original
# ... edit site.pgm ...
scp site.pgm USER@192.168.10.20:maps/site.pgm
ssh -t USER@192.168.10.20 sudo systemctl restart patrol
```

In GIMP: tool *Pencil* (not *Brush*), pure black. Fill the area, or draw a closed line at least 3 pixels thick. One pixel is 5 cm. Paint about 4 pixels (20 cm) more than the real area. Do not change the size of the picture; export as `.pgm`, type *Raw*. Then set **2D Pose Estimate** again, and test with a goal behind the area.

Use black, not grey: the LiDAR can turn grey into free space again.

Tested in the simulator: with a painted area in the direct way, the robot drove around it, and its centre stayed 48 cm away. When the only way was painted completely, it refused the goal and did not move.

!!! danger "This is not a barrier"
    If the position is wrong by 50 cm, the forbidden area is also wrong by 50 cm. The remote ignores it completely. Dangerous places need a real barrier.

Start place and route points must lie outside the black areas, with some space.

### How do I make the robot follow a certain path?

With a route file (chapter 19). Between two points the robot chooses the way itself. To keep it on a line, set points every 2 to 3 m, or paint black lines on both sides, as a lane. You find coordinates with **Publish Point** in RViz: move the mouse, read them at the bottom.

## Starting a patrol

### Does the robot know where it is after switching on?

No. Set **2D Pose Estimate** after every start. The tape mark on the floor helps.

### Somebody lifted or carried the robot

Its position is wrong now. Stop, set the position again, look whether the dots lie on the walls, then enable AUTO.

### Furniture was moved

A few chairs and boxes do not matter; the robot drives around them. Make a new map when about a third of the surroundings has changed.

## During a patrol

### What happens if the laptop cable comes out or RViz is closed?

!!! danger "The robot keeps driving"
    All programs for driving run on the robot computer. The laptop is not an emergency stop. Somebody must reach the button or the remote.

### What happens when I release the emergency stop?

Keep it pressed for at least 2 seconds, so that the software notices it and goes to FAULT. After a very short press the robot could go on. Test it with the wheels in the air. Better is a circuit that stays off until somebody presses *Reset* (chapter 6).

### A door is closed or a person stands in the way

The robot stops, looks for another way and tries again. If that fails, a route skips the point. After three failed points in a row the route ends.

### People are in the building

- The robot sees legs, but perhaps not feet, bags, or a person lying on the floor. It is **not** a certified safety system, and it was never tested with people.
- First 0.15 m/s, later at most 0.3 m/s. Test with a soft box, never with a person.
- Until all tests of chapter 17 have passed, only without other people. After that, with somebody near who can press the emergency stop.
- Inform everybody. Before driving without supervision, ask the person responsible for safety.

### How long is a round?

Length divided by speed, plus turns and stops. At 0.3 m/s, 10 minutes are at most 180 m. At 0.15 m/s the same round takes twice as long.

### Does it stop or go home when the battery is low?

Not with the existing STM32: the unit of its battery value is unknown. Write down the value when full and after each patrol; then a limit can be set with `battery_watch` (chapter 28). To end at the start, make it the last point of the route. There is no automatic charging.

### What does it not see?

Stairs, table tops, cables, low boxes, glass. It works in the dark. Close stairs mechanically.
