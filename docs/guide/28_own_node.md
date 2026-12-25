# Tutorial: your own program

You write a program that watches the battery voltage and stops the robot when it stays too low. On the way you learn the pattern for every own node. The finished result is `patrol_example_robot/battery_watch.py`; type it yourself first.

## 1. Create a package

A package is a folder with a fixed structure. ROS makes it for you:

```bash
patrol
cd ~/patrol_ws/src
ros2 pkg create my_robot --build-type ament_python --dependencies rclpy std_srvs diagnostic_msgs nav2_msgs
```

| File | Purpose |
|---|---|
| `my_robot/package.xml` | Name, version, and which other packages it needs |
| `my_robot/setup.py` | Which programs are installed under which name |
| `my_robot/my_robot/` | Your Python files |

## 2. The smallest node

Create `~/patrol_ws/src/my_robot/my_robot/battery.py`:

```python
import rclpy
from rclpy.node import Node


class Battery(Node):
    def __init__(self):
        super().__init__('battery')                       # the name in "ros2 node list"
        self.create_timer(1.0, self.tick)                 # calls tick() once per second

    def tick(self):
        self.get_logger().info('I am alive')


def main():
    rclpy.init()                                          # start ROS
    rclpy.spin(Battery())                                 # wait for events until Ctrl+C
```

Give it a name in `setup.py`:

```python
    entry_points={
        'console_scripts': [
            'battery = my_robot.battery:main',
        ],
    },
```

Build and start:

```bash
cd ~/patrol_ws && colcon build --symlink-install --packages-select my_robot && source install/setup.bash
ros2 run my_robot battery
```

**Pass:** "I am alive" every second. End with Ctrl+C.

The important idea: a node does not run from top to bottom. It says at the beginning *what it is interested in*, and then ROS calls its functions. **Such a function must return quickly.** While it runs, no other function of this node runs. Never use `time.sleep(5)` in it.

## 3. Listen to a topic

Which topic and which type?

```bash
ros2 topic list -t | grep stm
ros2 interface show diagnostic_msgs/msg/DiagnosticStatus
```

Add to the program:

```python
from diagnostic_msgs.msg import DiagnosticStatus
...
        self.create_subscription(DiagnosticStatus, '/stm/status', self.on_status, 10)   # in __init__

    def on_status(self, m):
        values = {k.key: k.value for k in m.values}       # list of key/value -> dictionary
        self.get_logger().info(f'battery {values.get("battery")}', throttle_duration_sec=1.0)
```

Start the simulator in another terminal and this node beside it. With the STM32 the value is 87 (unit unknown), with the example board 24.1 V.

## 4. Parameters

Limits do not belong into the code:

```python
        self.minimum = self.declare_parameter('minimum', 21.0).value
        self.seconds = self.declare_parameter('seconds', 5.0).value
```

Start with another value: `ros2 run my_robot battery --ros-args -p minimum:=22.5`. Write 22.0 and not 22: the type must fit.

## 5. Call a service

```python
from std_srvs.srv import Trigger
...
        self.stop = self.create_client(Trigger, '/patrol/stop')          # in __init__
...
        self.stop.call_async(Trigger.Request())                          # where it is needed
```

`call_async` sends the request and returns at once. Waiting for the answer inside a callback would block the node for ever, because the answer itself needs the node. This is the most frequent beginner's mistake.

## 6. The decision

The voltage falls for a moment whenever the motors start. So one low value must not stop the robot; it must stay low for some seconds:

```python
    def on_status(self, m):
        value = {k.key: k.value for k in m.values}.get('battery')
        if value is None:
            return
        if float(value) >= self.minimum:
            self.low_since = None                         # good again: start counting anew
            return
        now = time.monotonic()
        self.low_since = self.low_since or now
        if now - self.low_since > self.seconds and self.stop.service_is_ready():
            self.get_logger().error(f'battery {value} is below {self.minimum}: stopping')
            self.stop.call_async(Trigger.Request())
            self.low_since = None
```

With `import time` at the top and `self.low_since = None` in `__init__`.

Use `time.monotonic()` for durations, never `time.time()`: the clock of the computer can be corrected while your program runs.

## 7. Test it

Simulator with the example board (chapter 15), AUTO on, then:

```bash
ros2 run my_robot battery --ros-args -p minimum:=25.0 -p seconds:=2.0
ros2 topic echo --once /patrol/status
```

The simulated battery has 24.1 V. **Pass:** after two seconds the mode is INHIBITED, "operator stop".

## 8. Start it with the robot

In `robot.launch.py`, in the list `out`, beside the supervisor:

```python
        node('my_robot', 'battery', 'battery', respawn=True),
```

And its values in `robot.yaml`:

```yaml
/battery:
  ros__parameters:
    minimum: 23.2
    seconds: 5.0
```

The name after `/` must be the third word in `node(...)`.

!!! warning "Numbers of your battery"
    Do not copy the limits. For 8 LiFePO4 cells about 25.6 V is the normal value and 20 V the absolute minimum; look into the data sheet of your battery. The voltage of LiFePO4 hardly changes between 80 % and 20 % charge, so it is a warning against damage, not a fuel gauge. For a real display use a battery protection circuit with a data port, or a current counter.

## 9. Publish something yourself

```python
from std_msgs.msg import Float32
...
        self.pub = self.create_publisher(Float32, '/battery/volts', 10)       # in __init__
...
        self.pub.publish(Float32(data=float(value)))
```

Everybody can now read it: `ros2 topic echo /battery/volts`, and `rqt_plot /battery/volts/data` draws a curve. If you use a new message type, add its package to `package.xml` as `<exec_depend>`.

## A clean end

With Ctrl+C the short program above prints a long error text. This form avoids it:

```python
from rclpy.executors import ExternalShutdownException

def main():
    rclpy.init()
    try:
        rclpy.spin(Battery())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
```

## Checklist for every own node

- [ ] No callback waits or sleeps
- [ ] What happens if the input stops? (Compare its age, like the supervisor)
- [ ] What happens if the program crashes? (`respawn=True`; is a restart safe?)
- [ ] Limits are parameters
- [ ] It moves nothing by itself: commands go through Nav2 or `/cmd_vel`, never to `/cmd_vel_safe`
- [ ] Tested in the simulator, also with faults
