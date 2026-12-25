# Mounting and measuring

## Where to mount the LiDAR

- **Horizontal.** A tilt of 1° means 17 cm of height difference at 10 m distance. The LiDAR then sees the floor or misses obstacles. Use a small spirit level on the LiDAR while the robot stands on a flat floor.
- **Free view.** Nothing of the robot should be in its plane. If posts or the housing are in the way, the robot sees itself as an obstacle. Use `view_degrees` (chapter 10) if the rear is blocked.
- **The right height.** The robot only sees what is at this height. 15 to 25 cm is a good compromise: table legs, boxes, feet. Low objects such as forks of a pallet truck remain invisible.
- **Stiff.** If the LiDAR vibrates, walls in the map become thick.
- **Near the turning point.** Every mounting place works, but errors in measuring `lidar_x` matter less when it is small.

## Where to mount the IMU

Flat, screwed or glued firmly, away from motors, magnets and power cables. The position is unimportant for the turning speed; the direction of the vertical axis is important. If the label shows downwards, set `upside_down = yes`.

## Measuring the robot

Put the robot on a large sheet of paper or mark the floor with tape.

**1. Find the turning point.** Let the robot turn on the spot several times (with the remote or by hand). With a pen fixed to the housing it draws a circle; the middle of the circle is the turning point. For two driven wheels it is the middle between the wheels. Mark it.

**2. Measure from the turning point** (all values in metres):

| Setting | What to measure |
|---|---|
| `length` | Longest size from front to back, with bumpers and plugs |
| `width` | Largest width, with wheels |
| `height` | Only for the picture |
| `lidar_x` | From the turning point forward to the middle of the LiDAR. Behind it: negative |
| `lidar_y` | To the left positive, to the right negative |
| `lidar_z` | From the floor to the laser plane, not to the top of the housing |
| `lidar_yaw` | First guess 0 or 3.1416, corrected in chapter 17 |

**3. Is the turning point in the middle of the housing?** The software assumes that the housing extends equally to the front and to the back of the turning point. If the axis is not in the middle, use the larger half twice: axis 0.15 m from the front and 0.30 m from the back → `length` = 0.60. That is safe, but the robot thinks it is longer. For an exact outline, change the footprint in `robot.launch.py`:

```python
text = f.read().replace('$FOOTPRINT', f'[[{x},{y}],[{x},{-y}],[{-x},{-y}],[{-x},{y}]]')
```

Write your own corner points here, for example `[[0.16,0.21],[0.16,-0.21],[-0.31,-0.21],[-0.31,0.21]]`. The order goes around the robot; x is forward, y left, measured from the turning point.

## The wheel distance

For a board that accepts wheel speeds, `wheel_separation` is the distance between the points where the wheels touch the floor. Measure from the middle of the left tyre to the middle of the right tyre. Then correct it by a test:

1. Mark the direction of the robot on the floor.
2. Let it turn on the spot 10 full turns according to its own calculation.
3. Read the real angle `A` (for example 3560° instead of 3600°).

$$ b_{new} = b_{old} \cdot \frac{commanded\ angle}{real\ angle} $$

In the example: 0.25 × 3600 / 3560 = 0.2528 m.

## The wheel diameter

Let the robot drive 5 m straight according to its own calculation and measure with a tape:

$$ D_{new} = D_{old} \cdot \frac{real\ distance}{calculated\ distance} $$

Do this **first**, and the wheel distance second, because the second depends on the first. Repeat both once. Rubber wheels become smaller under load, so do it with the final weight.

## Checklist

- [ ] LiDAR level in both directions, nothing in its plane
- [ ] IMU flat, screwed, 10 cm away from power cables
- [ ] All measures entered in `~/patrol_config.ini`
- [ ] Both driven wheels touch the floor also on uneven ground
- [ ] The robot does not tip when stopped by hand
- [ ] All plugs secured
