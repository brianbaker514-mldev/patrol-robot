"""EXAMPLE of an own node: calls /patrol/stop when the battery stays too low.

  ros2 run patrol_example_robot battery_watch --ros-args -p minimum:=21.0
"""
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticStatus
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_srvs.srv import Trigger


class BatteryWatch(Node):
    def __init__(self):
        super().__init__('battery_watch')
        self.minimum = self.declare_parameter('minimum', 21.0).value     # same unit as "battery" in /stm/status
        self.seconds = self.declare_parameter('seconds', 5.0).value      # motors pull the voltage down for a moment
        self.low_since = None
        self.stop = self.create_client(Trigger, '/patrol/stop')
        self.create_subscription(DiagnosticStatus, '/stm/status', self.on_status, 10)

    def on_status(self, m):
        value = {k.key: k.value for k in m.values}.get('battery')
        if value is None:
            return
        if float(value) >= self.minimum:
            self.low_since = None
            return
        now = time.monotonic()
        self.low_since = self.low_since or now
        if now - self.low_since > self.seconds and self.stop.service_is_ready():
            self.get_logger().error(f'battery {value} is below {self.minimum}: stopping')
            self.stop.call_async(Trigger.Request())
            self.low_since = None                                        # again after another `seconds`, if still low


def main():
    rclpy.init()
    try:
        rclpy.spin(BatteryWatch())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        rclpy.try_shutdown()
