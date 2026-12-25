"""/cmd_vel_safe + /odom -> "you are here, drive there" messages for the STM32 (see stm_protocol.py).

AUTO                 the target runs a short way ahead of the robot, in the direction Nav2 asks for
every other moment   target = the place where the robot is (stop), afterwards only position questions
MANUAL               the same: after every 10 cm driven with the remote the target is renewed, so that the robot
                     cannot drive back to an old target when the remote is released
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
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from std_msgs.msg import Bool, String

from .stm_protocol import (ASK, CENTRE, NEW_TARGET, SAME_TARGET, Lead, ReplyParser, compose, encode, to_units,
                           wrap)


class Bridge(Node):
    def __init__(self):
        super().__init__('stm_bridge')
        p = self.declare_parameter
        # Values come from robot.yaml and ~/patrol_config.ini; deploy/config.ini explains them and their options.
        self.port = p('port', '/dev/SGUTTL').value
        self.baud = p('baud', 19200).value
        self.timeout = p('command_timeout', 0.25).value       # s without a command from Nav2 = stop
        self.hold_in_manual = p('hold_in_manual', True).value   # renew the target while the remote drives
        # At most this far ahead (m, rad): also the way it can still drive if cable or Pi fail.
        self.lead = Lead(p('max_lead', 0.5).value, p('max_turn', 0.6).value)
        rate = p('rate', 10.0).value                 # messages per second; 38 bytes there and back take 20 ms at 19200 baud
        self.ser, self.next_open = None, 0.0
        self.parser = ReplyParser()
        self.mode, self.cmd, self.cmd_t = 'INHIBITED', (0.0, 0.0), -1e9
        self.pose, self.vel, self.pose_t = None, (0.0, 0.0), -1e9
        self.reply, self.reply_t = None, -1e9
        self.last = None                             # pose and time of the previous AUTO message
        self.target = None                           # the last target sent
        self.held, self.hold_until = None, 0.0       # where the last stop was sent, and until when to repeat it
        self.heading = 0                             # heading wanted while stopping
        self.light = 0
        self.tx = self.errors = 0
        self.tx_raw = b''
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(TwistStamped, '/cmd_vel_safe', self.on_cmd, 1)
        self.create_subscription(Odometry, '/odom', self.on_odom, qos_profile_sensor_data)
        self.create_subscription(String, '/patrol/mode', self.on_mode, latched)
        self.create_subscription(Bool, '/patrol/light', self.on_light, 1)
        self.pub_status = self.create_publisher(DiagnosticStatus, '/stm/status', 10)
        self.create_timer(1.0 / rate, self.tick)
        self.create_timer(0.02, self.read)
        self.create_timer(0.1, self.report)

    # inputs -------------------------------------------------------------
    def on_odom(self, m):
        q, t = m.pose.pose, m.twist.twist
        self.pose = (q.position.x + CENTRE, q.position.y + CENTRE, 2 * math.atan2(q.orientation.z, q.orientation.w))
        self.vel = (t.linear.x, t.angular.z)
        age = (self.get_clock().now() - rclpy.time.Time.from_msg(m.header.stamp)).nanoseconds / 1e9
        self.pose_t = time.monotonic() - min(max(age, 0.0), 0.3)

    def on_light(self, m):
        self.light = int(m.data)

    def on_mode(self, m):
        if m.data != self.mode:
            self.mode = m.data
            self.cmd_t = -1e9
            self.hold()

    def on_cmd(self, m):
        was_moving = self.cmd != (0.0, 0.0)
        self.cmd, self.cmd_t = (m.twist.linear.x, m.twist.angular.z), time.monotonic()
        if self.mode == 'AUTO' and was_moving and self.cmd == (0.0, 0.0):
            self.hold()                                          # a stop does not wait for the next tick

    # position -----------------------------------------------------------
    def here(self):
        """Position now, in the numbers of the message: from /odom, else what the STM32 itself last reported."""
        now = time.monotonic()
        if self.pose and now - self.pose_t < 0.5:
            dt = now - self.pose_t + 0.01
            d = self.vel[0] * dt, 0.0, self.vel[1] * dt
            return compose(self.pose, d)
        return None

    def units_here(self):
        p = self.here()
        try:
            if p:
                return to_units(p)
        except ValueError as e:
            self.get_logger().error(str(e), throttle_duration_sec=5.0)
        return self.reply.units if self.reply else None

    # output -------------------------------------------------------------
    def hold(self, first=True):
        """Stop: the target becomes the place where the robot is."""
        self.lead.reset()
        self.last = None
        u = self.units_here()
        if u is None:                                            # nothing known yet: the first reply tells the place
            return self.send((0, 0, 0), (0, 0, 0), ASK)
        if first or self.held is None:
            self.hold_until = time.monotonic() + 1.5
            self.heading = u[2]
        self.held = u
        # While it still rolls, the position follows the robot: a fixed one would lie behind it, and the STM32 might turn
        # round to go back. The heading stays the one of the first stop message, so that a turn ends where it should.
        self.send(u, (u[0], u[1], self.heading), NEW_TARGET)

    def tick(self):
        now = time.monotonic()
        if self.mode == 'AUTO' and now - self.cmd_t < self.timeout:
            p = self.here()
            if p:
                return self.drive(p, now)
        u = self.units_here()
        if self.held is None:                                    # start: an old target may still be active
            return self.hold()
        if self.last is not None or (now < self.hold_until and (self.mode != 'MANUAL' or self.hold_in_manual)):
            return self.hold(first=self.last is not None)
        moved = u is not None and math.hypot(u[0] - self.held[0], u[1] - self.held[1]) >= 10
        turned = u is not None and abs(wrap((u[2] - self.held[2]) / 1000)) > 0.35
        if (moved or turned) and (self.mode != 'MANUAL' or self.hold_in_manual):
            return self.hold()
        self.send(u, u, ASK)

    def drive(self, p, now):
        moved = turned = 0.0
        dt = 0.0
        if self.last:
            q, t = self.last
            dt = min(now - t, 0.3)
            moved = math.cos(q[2]) * (p[0] - q[0]) + math.sin(q[2]) * (p[1] - q[1])
            turned = wrap(p[2] - q[2])
        d = self.lead.update(*self.cmd, dt, moved, turned)
        if d is None:
            self.hold(first=self.last is not None)
            return
        self.last = (p, now)
        try:
            cur, tar = to_units(p), to_units(compose(p, d))
        except ValueError as e:
            self.get_logger().error(str(e), throttle_duration_sec=5.0)
            return self.hold()
        self.send(cur, tar, SAME_TARGET if tar == self.target else NEW_TARGET)

    def open(self):
        now = time.monotonic()
        if self.ser is None and now >= self.next_open:
            self.next_open = now + 1.0
            try:
                self.ser = serial.Serial(self.port, self.baud, timeout=0, write_timeout=0.05)
                self.held = None
                self.get_logger().info(f'STM32 port open: {self.port}')
            except (serial.SerialException, OSError) as e:
                self.get_logger().warning(f'STM32 port not available: {e}', throttle_duration_sec=5.0)
        return self.ser is not None

    def fail(self, e):
        self.errors += 1
        self.get_logger().error(f'STM32 link error: {e}')
        try:
            self.ser.close()
        except Exception:
            pass
        self.ser = None

    def send(self, cur, tar, control):
        if not self.open():
            return
        self.tx_raw = encode(cur, tar, control, self.light)
        if control != ASK:
            self.target = tar
        try:
            self.ser.write(self.tx_raw)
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
        for r in self.parser.feed(data) if data else ():
            self.reply, self.reply_t = r, time.monotonic()

    def report(self):
        d = DiagnosticStatus(name='stm_bridge', hardware_id=self.port)
        d.level = DiagnosticStatus.OK if self.ser else DiagnosticStatus.ERROR
        r, age = self.reply, time.monotonic() - self.reply_t
        # "connected" needs answers: the port of an unplugged cable still opens
        kv = {'connected': int(self.ser is not None and age < 0.5), 'port_open': int(self.ser is not None),
              'tx': self.tx, 'errors': self.errors, 'bad_replies': self.parser.bad, 'sent': self.tx_raw.hex(' ')}
        if r:
            kv.update(reply_age=round(age, 3), stopped=r.stopped, battery=r.battery,
                      stm_x=r.x, stm_y=r.y, stm_heading=r.heading, received=r.raw.hex(' '))
        d.values = [KeyValue(key=k, value=str(v)) for k, v in kv.items()]
        self.pub_status.publish(d)

    def shutdown(self):
        for _ in range(3):
            if self.mode != 'MANUAL' or self.hold_in_manual:
                self.hold()
            time.sleep(0.03)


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
