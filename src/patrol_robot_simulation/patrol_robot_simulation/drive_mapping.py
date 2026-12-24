"""Simulated operator: drives the survey route with the (Zigbee) remote, not through the Pi."""
import math
import time

import rclpy
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node

from .world import SURVEY


def main():
    rclpy.init()
    n = Node('sim_operator')
    pub = n.create_publisher(TwistStamped, '/sim/remote', 10)
    pose = {}

    def on(m):
        q = m.pose.pose
        pose.update(x=q.position.x, y=q.position.y, c=q.position.z,
                    a=2 * math.atan2(q.orientation.z, q.orientation.w))
    n.create_subscription(Odometry, '/sim/ground_truth', on, 10)
    t0 = time.monotonic()
    for i, (gx, gy) in enumerate(SURVEY):
        while rclpy.ok():
            end = time.monotonic() + 0.1
            while time.monotonic() < end:
                rclpy.spin_once(n, timeout_sec=0.02)
            if not pose:
                continue
            dx, dy = gx - pose['x'], gy - pose['y']
            if math.hypot(dx, dy) < 0.2:
                break
            e = math.atan2(dy, dx) - pose['a']
            e = math.atan2(math.sin(e), math.cos(e))
            m = TwistStamped()
            m.twist.linear.x = 0.35 * max(0.0, 1 - abs(e) / 0.7)
            m.twist.angular.z = max(-0.9, min(0.9, 1.6 * e))
            pub.publish(m)
            if time.monotonic() - t0 > 500:
                raise SystemExit('survey timed out')
        n.get_logger().info(f'survey point {i + 1}/{len(SURVEY)}')
    n.get_logger().info(f'survey done in {time.monotonic() - t0:.0f} s, contacts {pose["c"]:.0f}')
    rclpy.try_shutdown()
