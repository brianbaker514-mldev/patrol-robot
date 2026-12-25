"""EXAMPLE of a bridge for a motor board that accepts speeds. Use it as the start for your own robot.

  ros2 launch patrol_robot_bringup robot.launch.py bridge:=patrol_example_robot/speed_bridge mode:=sensors
  the same in the simulator: add   sim:=true sim_params:='{protocol: speed}'

It replaces patrol_stm_bridge/bridge_node and keeps its five rules:
  1. listens to /cmd_vel_safe only (this has passed the supervisor)      2. drives only in the mode AUTO
  3. no command for command_timeout = stop                               4. "connected" = 1 only while the board answers
  5. sends "stop" at the start and at the end
The node name stays stm_bridge, so port and baud still come from [stm32] in ~/patrol_config.ini.
"""
import math
import time

import rclpy
import serial
from diagnostic_msgs.msg import DiagnosticStatus, KeyValue
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import String

from .speed_protocol import ESTOP, FAULT, REMOTE, StateParser, pack, wheel_speeds


class SpeedBridge(Node):
    def __init__(self):
        super().__init__('stm_bridge')
        p = self.declare_parameter
        self.port = p('port', '/dev/ttyUSB0').value
        self.baud = p('baud', 115200).value
        self.timeout = p('command_timeout', 0.25).value
        self.separation = p('wheel_separation', 0.25).value      # m between the middles of the two driven wheels
        self.ser, self.next_open = None, 0.0
        self.parser, self.state, self.state_t = StateParser(), None, -1e9
        self.mode, self.cmd, self.cmd_t = 'INHIBITED', (0.0, 0.0), -1e9
        self.base = None                                         # state and time of the last wheel odometry step
        self.pose = [0.0, 0.0, 0.0]                              # wheel odometry, only for /wheel/odom (odometry:=wheels)
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(TwistStamped, '/cmd_vel_safe', self.on_cmd, 1)
        self.create_subscription(String, '/patrol/mode', self.on_mode, latched)
        self.pub_status = self.create_publisher(DiagnosticStatus, '/stm/status', 10)
        self.pub_odom = self.create_publisher(Odometry, '/wheel/odom', 10)
        self.create_timer(0.05, self.tick)                       # 20 messages per second
        self.create_timer(0.02, self.read)
        self.create_timer(0.1, self.report)

    def on_mode(self, m):
        self.mode = m.data

    def on_cmd(self, m):
        was_moving = self.cmd != (0.0, 0.0)
        self.cmd, self.cmd_t = (m.twist.linear.x, m.twist.angular.z), time.monotonic()
        if was_moving and self.cmd == (0.0, 0.0):
            self.tick()                                          # a stop does not wait for the timer

    def tick(self):
        fresh = time.monotonic() - self.cmd_t < self.timeout
        v, w = self.cmd if self.mode == 'AUTO' and fresh else (0.0, 0.0)
        if not (math.isfinite(v) and math.isfinite(w)):
            v = w = 0.0
        left, right = wheel_speeds(v, w, self.separation)
        self.send(pack('V', round(left * 1000), round(right * 1000)))

    def open(self):
        if self.ser is None and time.monotonic() >= self.next_open:
            self.next_open = time.monotonic() + 1.0
            try:
                self.ser = serial.Serial(self.port, self.baud, timeout=0, write_timeout=0.05)
                self.get_logger().info(f'motor board port open: {self.port}')
            except (serial.SerialException, OSError) as e:
                self.get_logger().warning(f'motor board not available: {e}', throttle_duration_sec=5.0)
        return self.ser is not None

    def fail(self, e):
        self.get_logger().error(f'motor board link error: {e}')
        try:
            self.ser.close()
        except Exception:
            pass
        self.ser = None

    def send(self, data):
        if self.open():
            try:
                self.ser.write(data)
            except (serial.SerialException, OSError) as e:
                self.fail(e)

    def read(self):
        if not self.open():
            return
        try:
            data = self.ser.read(256)
        except (serial.SerialException, OSError) as e:
            return self.fail(e)
        for s in self.parser.feed(data) if data else ():
            now = time.monotonic()
            self.state, self.state_t = s, now
            if self.base is None:
                self.base = (s, now)
            elif now - self.base[1] > 0.03:                      # over too short a time, 1 mm looks like a high speed
                self.integrate(s.left - self.base[0].left, s.right - self.base[0].right, now - self.base[1])
                self.base = (s, now)

    def integrate(self, left, right, dt):
        """Wheel distances -> position. Used only with odometry:=wheels."""
        if abs(left) > 1 or abs(right) > 1:           # the board was restarted: its counters began at 0 again
            return
        d, turn = (left + right) / 2, (right - left) / self.separation
        x, y, a = self.pose
        self.pose = [x + d * math.cos(a + turn / 2), y + d * math.sin(a + turn / 2), a + turn]
        m = Odometry()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id, m.child_frame_id = 'odom', 'base_link'
        m.pose.pose.position.x, m.pose.pose.position.y = self.pose[:2]
        m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(self.pose[2] / 2), math.cos(self.pose[2] / 2)
        m.twist.twist.linear.x, m.twist.twist.angular.z = d / dt, turn / dt
        m.twist.covariance[0] = m.twist.covariance[7] = 0.001    # (m/s)2; wheels measure forward speed well ...
        m.twist.covariance[35] = 0.01                            # (rad/s)2; ... and turning badly, so the gyro counts more
        self.pub_odom.publish(m)

    def report(self):
        s, age = self.state, time.monotonic() - self.state_t
        estop, fault = (bool(s and s.flags & f) for f in (ESTOP, FAULT))
        d = DiagnosticStatus(name='stm_bridge', hardware_id=self.port)
        # A pressed E-stop or a motor fault also counts as "not connected": the supervisor then refuses AUTO.
        ok = self.ser is not None and age < 0.5 and not estop and not fault
        d.level = DiagnosticStatus.OK if ok else DiagnosticStatus.ERROR
        kv = {'connected': int(ok), 'bad_replies': self.parser.bad}
        if s:
            kv.update(reply_age=round(age, 3), battery=s.volts, estop=int(estop), fault=int(fault), remote=int(bool(s.flags & REMOTE)))
        d.values = [KeyValue(key=k, value=str(v)) for k, v in kv.items()]
        self.pub_status.publish(d)

    def shutdown(self):
        for _ in range(3):
            self.send(pack('V', 0, 0))
            time.sleep(0.02)


def main():
    rclpy.init()
    n = SpeedBridge()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        n.shutdown()
        n.destroy_node()
        rclpy.try_shutdown()
