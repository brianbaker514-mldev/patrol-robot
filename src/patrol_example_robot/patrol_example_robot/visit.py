"""EXAMPLE of a mission: drives to points and does something at each one.

  ros2 run patrol_example_robot visit 2.0,0.0,0  3.8,2.0,90          x m, y m, heading degrees on the map

AUTO must be enabled. Put your own work into task(): take a photo, read a sensor, check a door.
"""
import math
import sys

import rclpy
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient

SUCCEEDED = 4                    # action_msgs/msg/GoalStatus


def goal(x, y, degrees):
    g = NavigateToPose.Goal()
    g.pose.header.frame_id = 'map'
    g.pose.pose.position.x, g.pose.pose.position.y = x, y
    a = math.radians(degrees) / 2
    g.pose.pose.orientation.z, g.pose.pose.orientation.w = math.sin(a), math.cos(a)
    return g


def task(node, number):
    """Your work at the point. The robot stands still until this returns."""
    node.get_logger().info(f'point {number}: here the task would run')


def main():
    try:
        points = [tuple(map(float, a.split(','))) for a in sys.argv[1:]]
        assert points and all(len(p) == 3 for p in points)
    except (ValueError, AssertionError):
        raise SystemExit(__doc__)
    rclpy.init()
    n = rclpy.create_node('visit')
    nav = ActionClient(n, NavigateToPose, 'navigate_to_pose')
    if not nav.wait_for_server(10):
        raise SystemExit('Navigation is not running.')
    handle = None
    try:
        for k, p in enumerate(points, 1):
            f = nav.send_goal_async(goal(*p))
            rclpy.spin_until_future_complete(n, f)
            handle = f.result()
            if not handle.accepted:
                raise SystemExit(f'point {k}: refused')
            f = handle.get_result_async()
            rclpy.spin_until_future_complete(n, f)
            handle = None
            if f.result().status != SUCCEEDED:          # blocked, FAULT, remote: do not go on without a person
                raise SystemExit(f'point {k}: not reached (status {f.result().status})')
            task(n, k)
        print('all points visited')
    except KeyboardInterrupt:
        if handle and rclpy.ok():
            rclpy.spin_until_future_complete(n, handle.cancel_goal_async(), timeout_sec=2)
    finally:
        rclpy.try_shutdown()
