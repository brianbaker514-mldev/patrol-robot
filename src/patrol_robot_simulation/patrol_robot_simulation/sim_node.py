"""Robot simulator at the wire level.

The STM32 and CMP10A are emulated on virtual serial ports, so the REAL bridge and IMU drivers run
unchanged. The remote reaches the STM32 through an emulated Zigbee link, not through the Pi.
The LiDAR publishes what sllidar_ros2 publishes for an S2 (3240 beams, 10 Hz, same time order).
"""
import collections
import math
import os
import pty
import random
import struct
import threading
import time
import tty

import numpy as np
import rclpy
from geometry_msgs.msg import Point, TwistStamped, Vector3Stamped
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

from . import world


def crc8(data):          # written separately from the bridge on purpose
    c = 0
    for b in data:
        c ^= b
        for _ in range(8):
            c = (c << 1) ^ (0x107 if c & 0x80 else 0)
    return c & 0xFF


class SerialEnd:
    """Virtual serial port with a stable name and realistic transmission time."""

    def __init__(self, link, baud):
        self.baud = baud
        self.fd, self.slave = pty.openpty()
        tty.setraw(self.fd)
        tty.setraw(self.slave)
        os.set_blocking(self.fd, False)
        os.makedirs(os.path.dirname(link), exist_ok=True)
        if os.path.islink(link):
            os.unlink(link)
        os.symlink(os.ttyname(self.slave), link)

    def read(self):
        try:
            return os.read(self.fd, 512)
        except BlockingIOError:
            return b''

    def write(self, data):
        try:
            os.write(self.fd, data)
        except BlockingIOError:
            pass


class Sim(Node):
    def __init__(self):
        super().__init__('patrol_sim')
        p = self.declare_parameter
        d = p('port_dir', '/tmp/patrol_sim').value
        self.stm = SerialEnd(d + '/stm32', p('stm_baud', 115200).value)
        self.imu = SerialEnd(d + '/imu', p('imu_baud', 115200).value)
        # REPLACE-WITH-REAL values: firmware behaviour, speed gains, motor lag and delay are guesses, so simulator
        # results are only as good as these numbers. Fill them in from motion_test on the real robot.
        self.codec = p('stm_codec', 'binary').value
        self.vector_mode = p('vector_mode', 'mix').value
        self.feedback = p('stm_feedback', False).value          # unknown on the real robot
        self.watchdog = p('stm_watchdog', 0.3).value             # 0 = firmware without watchdog
        self.turn_gain = p('turn_gain_m', 0.30).value
        self.gain_v = p('gain_v', 0.93).value                    # real speed / commanded speed
        self.gain_w = p('gain_w', 0.80).value                    # wheel slip while turning
        self.tau = p('motor_tau', 0.15).value
        self.dead = p('stm_delay', 0.03).value
        start = p('start', list(world.START)).value
        self.half = (p('length', 0.40).value / 2, p('width', 0.30).value / 2)
        self.lidar_x = p('lidar_x', 0.08).value
        self.rng = np.random.default_rng(p('seed', 1).value)
        random.seed(1)
        self.x, self.y, self.a = start
        self.v = self.w = 0.0
        self.contacts, self.touching = 0, False
        self.vec, self.vec_t = (0, 0), -1e9
        self.remote, self.remote_t = (0.0, 0.0), -1e9
        self.air = []                                            # Zigbee frames in flight
        self.queue = collections.deque()                         # STM32 control delay
        self.extra = np.zeros((0, 4))
        self.hist = collections.deque(maxlen=400)
        self.flags = set()
        self.buf = b''
        self.lock = threading.Lock()
        self.pub_scan = self.create_publisher(LaserScan, '/scan_raw', qos_profile_sensor_data)
        self.pub_truth = self.create_publisher(Odometry, '/sim/ground_truth', 10)
        self.pub_rx = self.create_publisher(Vector3Stamped, '/sim/stm_rx', 50)
        self.create_subscription(TwistStamped, '/sim/remote', self.on_remote, 10)
        self.create_subscription(Point, '/sim/obstacle', self.on_obstacle, 10)
        self.create_subscription(String, '/sim/fault', self.on_fault, 10)
        for f in (self.physics, self.lidar, self.imu_loop):
            threading.Thread(target=f, daemon=True).start()

    # commands from tests ------------------------------------------------
    def on_remote(self, m):
        if random.random() > 0.02:                               # 2 % radio loss
            self.air.append((time.monotonic() + random.uniform(0.02, 0.045),
                             (m.twist.linear.x, m.twist.angular.z)))

    def on_obstacle(self, m):
        self.extra = world.disc(m.x, m.y, m.z) if m.z > 0 else np.zeros((0, 4))

    def on_fault(self, m):
        """'+lidar' stops the LiDAR, '-lidar' restores it. Also: imu, stm (deaf), motor."""
        (self.flags.add if m.data[0] == '+' else self.flags.discard)(m.data[1:])

    # firmware -----------------------------------------------------------
    # REPLACE-WITH-REAL protocol: decode() and firmware() imitate an STM32 that uses OUR proposed protocol.
    # Change them together with patrol_stm_bridge/stm_protocol.py.
    def decode(self):
        self.buf += self.stm.read()
        got = None
        if self.codec == 'ascii':
            *lines, self.buf = self.buf.split(b'\n')
            for line in lines:
                try:
                    got = tuple(int(v) for v in line.split(b','))[:2]
                except ValueError:
                    pass
        else:
            while len(self.buf) >= 10:
                if self.buf[:2] != b'\xAA\x55':
                    self.buf = self.buf[1:]
                    continue
                body, crc = self.buf[2:9], self.buf[9]
                if body[0] != 1 or crc8(body) != crc:
                    self.buf = self.buf[2:]
                    continue
                got = struct.unpack('<hh', body[2:6])
                self.buf = self.buf[10:]
        return got

    def firmware(self, now):
        got = self.decode()
        if got is not None and 'stm' not in self.flags:
            self.vec, self.vec_t = got, now
            m = Vector3Stamped()
            m.header.stamp = self.get_clock().now().to_msg()
            m.vector.x, m.vector.y = float(got[0]), float(got[1])
            self.pub_rx.publish(m)
        while self.air and self.air[0][0] <= now:
            self.remote, self.remote_t = self.air.pop(0)[1], now
        if now - self.remote_t < 0.5:                            # the remote always wins
            return 1, self.remote
        if self.watchdog and now - self.vec_t > self.watchdog:
            return 0, (0.0, 0.0)
        x, y = self.vec[0] / 1000, self.vec[1] / 1000
        if self.vector_mode == 'mix':
            return 2, (x, y / self.turn_gain)
        mag, ang = math.hypot(x, y), math.atan2(y, x)            # 'heading' firmware
        return 2, (mag * math.cos(ang), 1.5 * ang if mag > 0.01 else 0.0)

    def physics(self):
        dt, nxt, n, last = 0.005, time.monotonic(), 0, 0
        while rclpy.ok():
            nxt += dt
            time.sleep(max(0.0, nxt - time.monotonic()))
            now, n = time.monotonic(), n + 1
            mode, target = self.firmware(now)
            self.queue.append((now + self.dead, target))
            while self.queue and self.queue[0][0] <= now:
                last = self.queue.popleft()[1]
            tv, tw = last or (0.0, 0.0)
            if 'motor' in self.flags:
                tv = tw = 0.0
            tv = 0.0 if abs(tv) < 0.015 else tv * self.gain_v
            tw = 0.0 if abs(tw) < 0.04 else tw * self.gain_w
            k = dt / (self.tau + dt)
            self.v += k * (tv - self.v)
            self.w += k * (tw - self.w)
            slip = 1 + 0.03 * math.sin(now * 1.7)
            a = self.a + self.w * slip * dt
            x = self.x + self.v * slip * math.cos(a) * dt
            y = self.y + self.v * slip * math.sin(a) * dt
            if n % 4 == 0 or self.touching:
                hit = self.collides(x, y, a)
                if hit and not self.touching:
                    self.contacts += 1
                    self.get_logger().error(f'CONTACT #{self.contacts} at {x:.2f},{y:.2f}')
                self.touching = hit
            if self.touching and not self.collides(self.x, self.y, self.a):
                self.v = self.w = 0.0
            else:
                self.x, self.y, self.a = x, y, a
            with self.lock:
                self.hist.append((now, self.x, self.y, self.a))
            if n % 4 == 0:
                self.truth()
            if self.feedback and n % 10 == 0 and 'stm' not in self.flags:
                b = struct.pack('<BBBBhhH', 0x81, n & 255, mode, 0, int(self.v * 1000),
                                int(self.w * 1000), 12100)
                self.stm.write(b'\xAA\x55' + b + bytes([crc8(b)]))

    def collides(self, x, y, a):
        hl, hw = self.half
        s = np.linspace(-1, 1, 7)
        lx = np.concatenate([s * hl, s * hl, np.full(7, hl), np.full(7, -hl)])
        ly = np.concatenate([np.full(7, hw), np.full(7, -hw), s * hw, s * hw])
        c, q = math.cos(a), math.sin(a)
        segs = np.vstack([world.WALLS, self.extra])
        return world.distance_to_segments(x + c * lx - q * ly, y + q * lx + c * ly, segs).min() < 0.01

    def truth(self):
        m = Odometry()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id, m.child_frame_id = 'world', 'true_base'
        m.pose.pose.position.x, m.pose.pose.position.y = self.x, self.y
        m.pose.pose.position.z = float(self.contacts)            # contact counter
        m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(self.a / 2), math.cos(self.a / 2)
        m.twist.twist.linear.x, m.twist.twist.angular.z = self.v, self.w
        self.pub_truth.publish(m)

    # sensors ------------------------------------------------------------
    # REPLACE-WITH-REAL check: imitates an RPLIDAR S2 (3240 beams, 10 Hz, its noise)
    def lidar(self):
        n, period, nxt = 3240, 0.1, time.monotonic()
        ang = np.linspace(-np.pi, np.pi, n)
        while rclpy.ok():
            t0, stamp = time.monotonic(), self.get_clock().now()
            nxt += period
            time.sleep(max(0.0, nxt - time.monotonic()))
            if 'lidar' in self.flags:
                continue
            with self.lock:
                h = np.array(self.hist)
            if len(h) < 30:
                continue
            t = t0 + (n - 1 - np.arange(n)) * (time.monotonic() - t0) / n   # driver order
            x, y, a = (np.interp(t, h[:, 0], h[:, k]) for k in (1, 2, 3))
            ox, oy = x + self.lidar_x * np.cos(a), y + self.lidar_x * np.sin(a)
            r = world.raycast(ox, oy, a + ang, np.vstack([world.WALLS, self.extra]))
            r = r + self.rng.normal(0, 0.012, n) + 0.010 * np.sin(5 * r)    # S2: +-30 mm
            r = np.round(r / 0.013) * 0.013
            r[(self.rng.random(n) < 0.01) | (r > 30)] = np.inf
            m = LaserScan()
            m.header.stamp, m.header.frame_id = stamp.to_msg(), 'laser'
            m.angle_min, m.angle_max = -math.pi, math.pi
            m.angle_increment = 2 * math.pi / (n - 1)
            m.scan_time, m.time_increment = period, period / (n - 1)
            m.range_min, m.range_max = 0.05, 30.0
            m.ranges = r.astype(np.float32).tolist()
            self.pub_scan.publish(m)

    def imu_loop(self):
        nxt = time.monotonic()
        tx = 33 * 10 / self.imu.baud
        while rclpy.ok():
            nxt += 0.01
            time.sleep(max(0.0, nxt - time.monotonic()))
            if 'imu' in self.flags:
                continue
            g = self.w * 1.005 + math.radians(0.3) + self.rng.normal(0, math.radians(0.07))
            a = math.atan2(math.sin(self.a + 0.6), math.cos(self.a + 0.6))  # bad magnetic heading
            out = b''
            for kind, vals in ((0x51, (0, 0, 2048)),
                               (0x52, (0, 0, round(math.degrees(g) / 2000 * 32768))),
                               (0x53, (0, 0, max(-32768, min(32767, round(a / math.pi * 32768)))))):
                b = struct.pack('<BBhhhh', 0x55, kind, *vals, 0)
                out += b + bytes([sum(b) & 255])
            time.sleep(tx)
            self.imu.write(out)


def main():
    rclpy.init()
    n = Sim()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
