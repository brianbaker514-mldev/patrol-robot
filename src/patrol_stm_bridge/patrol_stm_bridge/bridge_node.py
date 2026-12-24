"""/cmd_vel_safe -> X/Y vector on RS232. Silent in MANUAL mode so the remote is never fought."""
import time
from dataclasses import fields

import rclpy
import serial
from diagnostic_msgs.msg import DiagnosticStatus, KeyValue
from geometry_msgs.msg import TwistStamped
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import String

from .stm_protocol import VectorConfig, make_codec, twist_to_vector


class Bridge(Node):
    def __init__(self):
        super().__init__('stm_bridge')
        p = self.declare_parameter
        # REPLACE-WITH-REAL protocol: baud rate, codec, 20 Hz repeat rate and 0.25 s timeout are assumptions.
        # The serial port is opened as 8N1 without flow control (see open()).
        self.port = p('port', '/dev/patrol_stm32').value
        self.baud = p('baud', 115200).value
        self.codec = make_codec(p('codec', 'binary').value,
                                template=p('ascii_template', '{x},{y}\\r\\n').value
                                .encode().decode('unicode_escape'))
        self.timeout = p('command_timeout', 0.25).value
        rate = p('keepalive_rate', 20.0).value
        self.vec = VectorConfig(**{f.name: p('vector.' + f.name, f.default).value
                                   for f in fields(VectorConfig)})
        twist_to_vector(0.1, 0.0, self.vec)      # reject a bad config at start-up
        self.ser = None
        self.next_open = 0.0
        self.mode = 'INHIBITED'
        self.cmd = (0.0, 0.0)
        self.cmd_time = 0.0
        self.last_status = None
        self.status_time = 0.0
        self.tx = self.errors = 0
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(TwistStamped, '/cmd_vel_safe', self.on_cmd, 1)
        self.create_subscription(String, '/patrol/mode', self.on_mode, latched)
        self.pub_status = self.create_publisher(DiagnosticStatus, '/stm/status', 10)
        self.pub_wheel = self.create_publisher(TwistStamped, '/stm/measured_twist', 10)
        self.create_timer(1.0 / rate, self.keepalive)
        self.create_timer(0.02, self.read)
        self.create_timer(0.1, self.report)

    def on_mode(self, m):
        if m.data != self.mode:
            self.mode = m.data
            self.cmd = (0.0, 0.0)
            if self.mode != 'MANUAL':
                self.send(0, 0)

    def on_cmd(self, m):
        self.cmd = (m.twist.linear.x, m.twist.angular.z)
        self.cmd_time = time.monotonic()
        if self.mode == 'AUTO':                   # send at once: no wait for the next tick
            self.send(*twist_to_vector(*self.cmd, self.vec))

    # REPLACE-WITH-REAL protocol: assumes the vector (0, 0) means STOP, and that a command must be repeated.
    # If the firmware has a separate stop command, send that one instead of send(0, 0).
    def keepalive(self):
        if self.mode == 'MANUAL':
            return
        age = time.monotonic() - self.cmd_time
        if self.mode != 'AUTO' or age > self.timeout:
            self.send(0, 0)
        elif age > 0.04:
            self.send(*twist_to_vector(*self.cmd, self.vec))

    def open(self):
        now = time.monotonic()
        if self.ser is None and now >= self.next_open:
            self.next_open = now + 1.0
            try:
                # REPLACE-WITH-REAL protocol: add parity=, stopbits=, rtscts= here if the STM32 is not 8N1
                self.ser = serial.Serial(self.port, self.baud, timeout=0, write_timeout=0.05)
                self.get_logger().info(f'STM32 port open: {self.port}')
            except (serial.SerialException, OSError) as e:
                self.get_logger().warning(f'STM32 port not available: {e}',
                                          throttle_duration_sec=5.0)
        return self.ser is not None

    def fail(self, e):
        self.errors += 1
        self.get_logger().error(f'STM32 link error: {e}')
        try:
            self.ser.close()
        except Exception:
            pass
        self.ser = None

    def send(self, x, y):
        if not self.open():
            return
        try:
            self.ser.write(self.codec.encode(x, y, self.mode == 'AUTO'))
            self.tx += 1
        except (serial.SerialException, OSError) as e:
            self.fail(e)

    def read(self):
        if not self.open():
            return
        try:
            data = self.ser.read(256)
        except (serial.SerialException, OSError) as e:
            return self.fail(e)
        for s in self.codec.feed(data) if data else ():
            self.last_status = s
            self.status_time = time.monotonic()
            t = TwistStamped()
            t.header.stamp = self.get_clock().now().to_msg()
            t.header.frame_id = 'base_link'
            t.twist.linear.x, t.twist.angular.z = s.v, s.w
            self.pub_wheel.publish(t)

    def report(self):
        d = DiagnosticStatus(name='stm_bridge', hardware_id=self.port)
        d.level = DiagnosticStatus.OK if self.ser else DiagnosticStatus.ERROR
        s = self.last_status
        kv = {'connected': int(self.ser is not None), 'tx': self.tx, 'errors': self.errors,
              'bad_frames': self.codec.bad, 'has_feedback': int(s is not None)}
        if s:
            kv.update(age=round(time.monotonic() - self.status_time, 3), stm_mode=s.mode,
                      fault=s.fault, battery=s.battery)
        d.values = [KeyValue(key=k, value=str(v)) for k, v in kv.items()]
        self.pub_status.publish(d)

    def shutdown(self):
        if self.mode != 'MANUAL':
            for _ in range(3):
                self.send(0, 0)


def main():
    rclpy.init()
    n = Bridge()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        n.shutdown()
        n.destroy_node()
        rclpy.try_shutdown()
