# Tutorials: your own mission and your own bridge

## A mission: drive somewhere and do something

`patrol_route` only drives. Often the robot should do something at each point: take a photo, read a sensor, wait for a door. The example `visit.py` shows the pattern:

```bash
ros2 service call /patrol/enable_auto std_srvs/srv/Trigger
ros2 run patrol_example_robot visit 2.0,0.0,0  3.8,2.0,90
```

The core has four steps:

```python
nav = ActionClient(n, NavigateToPose, 'navigate_to_pose')    # 1. the connection
nav.wait_for_server(10)

f = nav.send_goal_async(goal(x, y, degrees))                 # 2. the goal; the answer says accepted or refused
rclpy.spin_until_future_complete(n, f)
handle = f.result()

f = handle.get_result_async()                                # 3. wait until it is finished
rclpy.spin_until_future_complete(n, f)
if f.result().status != 4:                                   # 4 = succeeded, 5 = cancelled, 6 = aborted
    ...                                                      # blocked, FAULT, remote: do not simply go on

task(n, k)                                                   # 4. your work, the robot stands
```

Here waiting is allowed, because the program is a sequence and not a node with callbacks.

### Filling task()

**Wait three seconds:**

```python
def task(node, number):
    time.sleep(3.0)
```

**Store one scan and the position** in a text file:

```python
def task(node, number):
    box = []
    sub = node.create_subscription(LaserScan, '/scan', box.append, 1)
    while not box:
        rclpy.spin_once(node, timeout_sec=0.5)
    node.destroy_subscription(sub)
    near = min(r for r in box[0].ranges if math.isfinite(r))
    with open(os.path.expanduser('~/visit_log.csv'), 'a') as f:
        f.write(f'{time.strftime("%F %T")},{number},{near:.2f}\n')
```

**Switch on the light** (existing robot only):

```python
    pub = node.create_publisher(Bool, '/patrol/light', 1)
```

**A photo from an IP camera** needs a program for the camera, see chapter 31.

### Rules for missions

- Never enable AUTO in the program. A person does it, and sees the robot.
- If a goal fails, stop, or skip it **and count**. Never repeat endlessly.
- If the mode is no longer AUTO, end. `/patrol/mode` tells it; `patrol_route` shows how.
- Write to a file what was done and when.

### Starting at a fixed time

Not by a timer without a person. If the robot must begin at 22:00, somebody has to enable AUTO there at that time, or your organisation needs a safety concept for operation without supervision. That is outside of this guide.

## A bridge for your own motor board

You have a board that speaks another language than the two examples. Go in this order, because each step can be tested alone.

### Step 1: The protocol on paper

| Question | Your board |
|---|---|
| Port, baud rate, data bits, parity | |
| Command for a speed: format, unit, order of the wheels | |
| Does it need an "enable" first? | |
| What does it answer, and when? | |
| Watchdog: exists? How long? Must it be switched on? | |
| Stop command, reset after a fault | |
| Checksum: how is it calculated? | |
| Two complete examples from its manual, as bytes | |

If there is no watchdog, choose another board, or put a small microcontroller between.

### Step 2: The protocol as Python, without ROS

Copy `speed_protocol.py` to `my_protocol.py` in your own package. It needs two things: a function that makes bytes from numbers, and a class that finds complete messages in a stream of bytes.

Why a stream? A serial port does not know messages. One read can return half a message, or two and a half. Collect, cut out complete ones, keep the rest:

```python
class Parser:
    def __init__(self):
        self.buf = b''

    def feed(self, data):
        self.buf += data
        *lines, self.buf = self.buf.split(b'\n')          # the last, incomplete part stays for the next time
        self.buf = self.buf[-200:]                        # noise without end must not fill the memory
        return [x for x in map(self.one, lines) if x]
```

For messages without a line end, look at `ReplyParser` in `stm_protocol.py`: it searches the start byte, checks length, end and values, and if something is wrong moves on by only **one** byte. So it always finds the next good message.

Python tools for binary messages: `struct.pack('>hh', 300, -150)` makes two numbers with 2 bytes each. `>` = high byte first, `<` = low byte first, `h` = with sign, `H` = without, `B` = one byte, `f` = floating-point number.

### Step 3: Tests with the examples of the manual

```python
def test_example_of_the_manual():
    assert command(0.3, -0.15).hex(' ') == '...'          # exactly the bytes from the manual

def test_damaged_message_is_ignored():
    p = Parser()
    assert p.feed(b'garbage\n') == []
```

Also test: message in two halves, two messages at once, wrong checksum, highest and lowest value.

### Step 4: Bench test

Without ROS, with `board_test.py` from chapter 8, changed for your messages. Wheels in the air. Only go on when wheel directions, speed and watchdog are right.

### Step 5: The node

Copy `speed_bridge.py`. What you normally change:

| Function | Change |
|---|---|
| `tick()` | The line that makes the message |
| `read()` | Your parser |
| `integrate()` | Only if your board sends wheel data. Otherwise delete it and `/wheel/odom` |
| `report()` | The values of your board. `connected` must stay |
| `shutdown()` | Your stop command |

What must stay: the node name `stm_bridge`, the five rules of chapter 14, and the opening of the port in a loop, so that the cable can be plugged in again while the program runs.

### Step 6: The simulated board

Before the real robot, your bridge should drive in the simulator. In `sim_node.py` the function `speed_firmware()` imitates the example board. Add one for yours, and a new value for the parameter `protocol`. Write it from the **manual** and not by copying your bridge: otherwise both contain the same misunderstanding and the test says "good".

### Step 7: The complete test

```bash
M=$(ros2 pkg prefix --share patrol_robot_navigation)/maps/sim_map.yaml
ros2 launch patrol_robot_bringup robot.launch.py sim:=true mode:=navigation start_at_origin:=true map:=$M \
  bridge:=my_robot/my_bridge "sim_params:={protocol: mine}"
ros2 run patrol_robot_simulation evaluate goals --n 10
ros2 run patrol_robot_simulation evaluate faults
```

**Pass:** all goals reached, 0 contacts, every fault stops the robot. Then chapter 17.

### CAN bus, Modbus, Ethernet

Only steps 2 and 4 change:

| Connection | Python | Remark |
|---|---|---|
| CAN | module `socket` with `AF_CAN` (built in) | Switch the interface on: `ip link set can0 up type can bitrate 500000` |
| Modbus RTU | serial port as here, CRC-16 as checksum | Watch the pause between messages |
| Ethernet (UDP) | module `socket` | Send at a fixed rate; packets can be lost |
| Existing ROS driver | no own bridge: let it listen to `/cmd_vel_safe` (remapping) | Write a small node that publishes `/stm/status` and check rules 2 and 3 |

### Boards with an existing ROS 2 driver

Many ready-made bases bring a driver that listens to `/cmd_vel`. Start it with the remapping `/cmd_vel:=/cmd_vel_safe`, and check three things:

1. Its message type: `Twist` or `TwistStamped`? This project sends `TwistStamped`. If it needs `Twist`, a node of ten lines converts it.
2. Does it stop when no command comes?
3. It publishes `/odom` and TF itself? Then it must not do this at the same time as `laser_odometry`. Switch it off in one of the two.
