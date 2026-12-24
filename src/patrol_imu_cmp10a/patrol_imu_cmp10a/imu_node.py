"""CMP10A -> /imu/data. Yaw is NOT offered as absolute: the magnetometer is unreliable indoors."""
import math
import threading
import time

import rclpy
import serial
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu

from .wit_protocol import WitParser


class ImuNode(Node):
    def __init__(self):
        super().__init__('imu_cmp10a')
        p = self.declare_parameter
        self.port = p('port', '/dev/patrol_imu').value
        self.baud = p('baud', 115200).value
        self.frame = p('frame_id', 'imu_link').value
        self.sign = -1.0 if p('upside_down', False).value else 1.0
        self.pub = self.create_publisher(Imu, '/imu/data', 10)
        self.delay = Duration(seconds=33 * 10 / self.baud)
        self.run = True
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def loop(self):
        while self.run and rclpy.ok():
            try:
                with serial.Serial(self.port, self.baud, timeout=0.1) as s:
                    self.get_logger().info(f'IMU port open: {self.port}')
                    parser, last = WitParser(), time.monotonic()
                    while self.run and rclpy.ok():
                        for m in parser.feed(s.read(max(11, s.in_waiting))):
                            last = time.monotonic()
                            self.publish(*m)
                        if time.monotonic() - last > 2.0:
                            raise serial.SerialException('no valid frames for 2 s (wrong baud?)')
            except (serial.SerialException, OSError, TypeError) as e:
                if self.run and rclpy.ok():
                    self.get_logger().error(f'IMU: {e}', throttle_duration_sec=5.0)
                    time.sleep(0.5)

    def publish(self, acc, gyro, angle):
        m = Imu()
        m.header.stamp = (self.get_clock().now() - self.delay).to_msg()
        m.header.frame_id = self.frame
        s = self.sign
        m.linear_acceleration.x, m.linear_acceleration.y, m.linear_acceleration.z = \
            acc[0], s * acc[1], s * acc[2]
        m.angular_velocity.x, m.angular_velocity.y, m.angular_velocity.z = \
            gyro[0], s * gyro[1], s * gyro[2]
        r, p, y = angle[0] / 2, s * angle[1] / 2, s * angle[2] / 2
        cr, sr, cp, sp, cy, sy = (math.cos(r), math.sin(r), math.cos(p), math.sin(p),
                                  math.cos(y), math.sin(y))
        q = m.orientation
        q.w = cr * cp * cy + sr * sp * sy
        q.x = sr * cp * cy - cr * sp * sy
        q.y = cr * sp * cy + sr * cp * sy
        q.z = cr * cp * sy - sr * sp * cy
        # REPLACE-WITH-REAL values: estimated noise; measure it with the robot standing still
        m.orientation_covariance = [3e-4, 0., 0., 0., 3e-4, 0., 0., 0., 1e3]
        m.angular_velocity_covariance = [1e-5, 0., 0., 0., 1e-5, 0., 0., 0., 1e-5]
        m.linear_acceleration_covariance = [1e-2, 0., 0., 0., 1e-2, 0., 0., 0., 1e-2]
        self.pub.publish(m)


def main():
    rclpy.init()
    n = ImuNode()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        n.run = False
        n.thread.join(1.0)
        n.destroy_node()
        rclpy.try_shutdown()
