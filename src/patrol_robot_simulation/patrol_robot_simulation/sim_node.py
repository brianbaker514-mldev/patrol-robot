"""Robot simulator at the wire level.

The STM32 and CMP10A are emulated on virtual serial ports, so the REAL bridge and IMU drivers run
unchanged. The remote reaches the STM32 through an emulated Zigbee link, not through the Pi.
The LiDAR publishes what sllidar_ros2 publishes for an S2 (3240 beams, 10 Hz, same time order).

Change the simulated robot without touching this file, for example a fast and inexact STM32:
  ros2 launch patrol_robot_bringup robot.launch.py sim:=true ... sim_params:='{stm_speed: 0.8, stm_tolerance: 0.08}'
The building is in world.py (walls as lines). Disturbances while it runs:
  ros2 topic pub --once /sim/fault std_msgs/msg/String "{data: '+stm'}"       cable pulled; '-stm' = plugged in again
                                                                               also: lidar, imu, motor
  ros2 topic pub --once /sim/obstacle geometry_msgs/msg/Point "{x: 5.0, y: 3.8, z: 0.15}"     round object, z = radius; 0 = away
ANOTHER MOTOR CONTROLLER: write a function like speed_firmware() and choose it with the parameter "protocol".
  protocol: stm32 = the existing robot (default)     speed = the example board of patrol_example_robot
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
        self.stm = SerialEnd(d + '/stm32', p('stm_baud', 19200).value)
        self.imu = SerialEnd(d + '/imu', p('imu_baud', 115200).value)
        # REPLACE-WITH-REAL values: how fast and how exactly the real STM32 drives to a target is unknown, so
        # simulator results are only as good as these numbers.
        self.speed = p('stm_speed', 0.40).value                  # m/s
        self.turn_speed = p('stm_turn_speed', 0.9).value         # rad/s
        self.tol = p('stm_tolerance', 0.02).value                # m, "arrived"
        self.turn_first = p('stm_turn_first', 0.4).value         # rad: turns on the spot above this error
        self.obeys_heading = p('stm_obeys_heading', True).value  # turns to the target heading after arriving
        self.enc_v = p('encoder_scale', 1.03).value              # wheel slip: the STM32 believes it drove this much
        self.enc_w = p('encoder_turn_scale', 1.08).value
        self.imu_rate = p('imu_rate', 100).value                 # 10 = IMU as delivered
        self.tau = p('motor_tau', 0.15).value                    # s, how slowly the motors follow
        self.dead = p('stm_delay', 0.03).value                   # s, reaction time of the STM32
        start = p('start', list(world.START)).value
        self.protocol = p('protocol', 'stm32').value
        if self.protocol not in ('stm32', 'speed'):
            raise ValueError('protocol must be stm32 or speed')
        self.separation = p('wheel_separation', 0.25).value      # m, only for protocol: speed
        self.wheels, self.board_cmd, self.board_t = [0.0, 0.0], (0.0, 0.0), -1e9
        self.half = (p('length', 0.40).value / 2, p('width', 0.30).value / 2)
        self.lidar_x = p('lidar_x', 0.0).value
        self.lidar_yaw = p('lidar_yaw', 0.0).value
        self.rng = np.random.default_rng(p('seed', 1).value)
        random.seed(1)
        self.x, self.y, self.a = start
        self.v = self.w = 0.0
        self.contacts, self.touching = 0, False
        self.est, self.target, self.arrived = (0.0, 0.0, 0.0), None, True      # the STM32's own position; its target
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
    # Imitates the real STM32 as far as main_.py shows it. Written separately from the bridge on purpose.
    def messages(self):
        """16 bytes: 55, six numbers (cm, cm, mrad; high byte first), control, light, AA."""
        self.buf += self.stm.read()
        while len(self.buf) >= 16:
            f = self.buf[:16]
            if f[0] != 0x55 or f[15] != 0xAA:
                self.buf = self.buf[1:]
                continue
            self.buf = self.buf[16:]
            n = [f[i] * 256 + f[i + 1] for i in range(1, 13, 2)]
            yield (n[0] / 100, n[1] / 100, n[2] / 1000), (n[3] / 100, n[4] / 100, n[5] / 1000), f[13]

    def answer(self):
        x, y, a = self.est
        n = [int(max(0, x) * 100), int(max(0, y) * 100), int(a % (2 * math.pi) * 1000)]
        b = bytearray(22)
        b[0], b[21] = 0x55, 0xAA
        b[2], b[3], b[5], b[6], b[7], b[8] = [v for k in n for v in divmod(k, 256)]
        b[9], b[10] = int(self.arrived), 87
        self.stm.write(bytes(b))

    def firmware(self, now):
        for cur, tar, control in self.messages():
            if 'stm' in self.flags:                              # cable unplugged: nothing arrives, nothing returns
                continue
            if control in (1, 2):
                self.est, self.target, self.arrived = cur, tar, False
            self.answer()
            m = Vector3Stamped()
            m.header.stamp = self.get_clock().now().to_msg()
            m.vector.x = math.hypot(tar[0] - cur[0], tar[1] - cur[1])
            m.vector.y = math.remainder(tar[2] - cur[2], 2 * math.pi)
            m.vector.z = float(control)
            self.pub_rx.publish(m)
        if self.remote_drives(now):
            return self.remote
        if self.target is None:
            return 0.0, 0.0
        dx, dy = self.target[0] - self.est[0], self.target[1] - self.est[1]
        d = math.hypot(dx, dy)
        if self.arrived and d < 0.1:
            return 0.0, 0.0
        self.arrived = False                                     # worst case: pushed away, it drives back to the target
        if d > self.tol:                                         # no time limit: it drives on without messages
            e = math.remainder(math.atan2(dy, dx) - self.est[2], 2 * math.pi)
            if abs(e) > self.turn_first and d > 0.05:
                return 0.0, math.copysign(self.turn_speed, e)
            return min(self.speed, max(0.08, 2 * d)), max(-1.0, min(1.0, 2 * e)) if d > 0.05 else 0.0
        e = math.remainder(self.target[2] - self.est[2], 2 * math.pi)
        if self.obeys_heading and abs(e) > 0.02:
            return 0.0, math.copysign(min(self.turn_speed, max(0.15, 2 * abs(e))), e)
        self.arrived = True
        return 0.0, 0.0

    def remote_drives(self, now):
        while self.air and self.air[0][0] <= now:
            self.remote, self.remote_t = self.air.pop(0)[1], now
        return now - self.remote_t < 0.5                         # the remote always wins

    def speed_firmware(self, now):
        """The example board (patrol_example_robot): "$V,left,right*sum" in mm/s, stops after 0.3 s without a message."""
        b, dt = self.separation, 0.005                           # called once per physics step
        self.wheels[0] += (self.v * self.enc_v - self.w * self.enc_w * b / 2) * dt
        self.wheels[1] += (self.v * self.enc_v + self.w * self.enc_w * b / 2) * dt
        self.buf += self.stm.read()
        remote = self.remote_drives(now)
        while b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n', 1)
            if 'stm' in self.flags:                              # cable unplugged
                continue
            body, _, total = line.strip().lstrip(b'$').partition(b'*')
            x = 0
            for c in body:
                x ^= c
            part = body.split(b',')
            if b'%02X' % x != total or part[0] != b'V' or len(part) != 3:
                continue
            left, right = int(part[1]) / 1000, int(part[2]) / 1000
            self.board_cmd, self.board_t = ((left + right) / 2, (right - left) / b), now
            text = 'S,%d,%d,24100,%d' % (self.wheels[0] * 1000, self.wheels[1] * 1000, remote)
            x = 0
            for c in text.encode():
                x ^= c
            self.stm.write(f'${text}*{x:02X}\n'.encode())
            m = Vector3Stamped()
            m.header.stamp = self.get_clock().now().to_msg()
            m.vector.x, m.vector.y = self.board_cmd
            self.pub_rx.publish(m)
        if remote:
            return self.remote
        return self.board_cmd if now - self.board_t < 0.3 else (0.0, 0.0)

    def physics(self):
        board = self.speed_firmware if self.protocol == 'speed' else self.firmware
        dt, nxt, n, last = 0.005, time.monotonic(), 0, 0
        while rclpy.ok():
            nxt += dt
            time.sleep(max(0.0, nxt - time.monotonic()))
            now, n = time.monotonic(), n + 1
            target = board(now)
            self.queue.append((now + self.dead, target))
            while self.queue and self.queue[0][0] <= now:
                last = self.queue.popleft()[1]
            tv, tw = last or (0.0, 0.0)
            if 'motor' in self.flags:
                tv = tw = 0.0
            k = dt / (self.tau + dt)
            self.v += k * (tv - self.v)
            self.w += k * (tw - self.w)
            ex, ey, ea = self.est
            ea += self.w * self.enc_w * dt
            self.est = (ex + self.v * self.enc_v * math.cos(ea) * dt, ey + self.v * self.enc_v * math.sin(ea) * dt, ea)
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
            r = world.raycast(ox, oy, a + self.lidar_yaw + ang, np.vstack([world.WALLS, self.extra]))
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
            nxt += 1 / self.imu_rate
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
