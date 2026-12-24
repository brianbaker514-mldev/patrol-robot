"""The only node allowed to pass motion to the STM32 bridge.

Modes: INHIBITED (start-up / after stop), MANUAL (Pi silent, remote drives),
AUTO (Nav2 drives), FAULT (needs an operator to clear with /patrol/stop).
Services (std_srvs/Trigger): /patrol/enable_auto /patrol/enable_manual /patrol/stop
This is supplementary software, NOT a certified safety function.
"""
import time
from dataclasses import fields

import rclpy
from action_msgs.srv import CancelGoal
from diagnostic_msgs.msg import DiagnosticStatus, KeyValue
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from std_srvs.srv import Trigger
from tf2_msgs.msg import TFMessage

from .rules import Inputs, Limits, MotionCheck, health


class Supervisor(Node):
    def __init__(self):
        super().__init__('patrol_supervisor')
        self.lim = Limits(**{f.name: self.declare_parameter(f.name, f.default).value
                             for f in fields(Limits)})
        self.i = Inputs()
        self.check = MotionCheck(self.lim)
        self.mode, self.reason = 'INHIBITED', 'start-up'
        self.cmd, self.cmd_t, self.sent = (0.0, 0.0), -1e9, (0.0, 0.0)
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub = self.create_publisher(TwistStamped, '/cmd_vel_safe', 1)
        self.pub_mode = self.create_publisher(String, '/patrol/mode', latched)
        self.pub_diag = self.create_publisher(DiagnosticStatus, '/patrol/status', 10)
        self.create_subscription(TwistStamped, '/cmd_vel', self.on_cmd, 1)
        # raw=True: only the arrival matters, so the Pi does not decode every scan and transform
        self.create_subscription(LaserScan, '/scan', self.on_scan, qos_profile_sensor_data, raw=True)
        self.create_subscription(Odometry, '/odom', self.on_odom, qos_profile_sensor_data)
        self.create_subscription(DiagnosticStatus, '/odom/health', self.on_health, 10)
        self.create_subscription(DiagnosticStatus, '/stm/status', self.on_bridge, 10)
        self.create_subscription(TFMessage, '/tf', self.on_tf, 50, raw=True)
        self.create_service(Trigger, '/patrol/enable_auto', self.srv_auto)
        self.create_service(Trigger, '/patrol/enable_manual', self.srv_manual)
        self.create_service(Trigger, '/patrol/stop', self.srv_stop)
        self.cancel = self.create_client(CancelGoal, '/navigate_to_pose/_action/cancel_goal')
        self.create_timer(0.05, self.tick)
        self.create_timer(0.2, self.report)
        self.set_mode('INHIBITED', 'start-up')

    # inputs -------------------------------------------------------------
    def on_scan(self, _):
        self.i.scan = time.monotonic()

    def on_odom(self, m):
        self.i.odom = time.monotonic()
        self.i.v, self.i.w = m.twist.twist.linear.x, m.twist.twist.angular.z

    def on_health(self, m):
        self.i.odom_ok = m.level not in (DiagnosticStatus.ERROR, DiagnosticStatus.STALE)

    def on_tf(self, m):
        if b'map\x00' in m:                         # only map->odom carries this frame name
            self.i.localization = time.monotonic()

    def on_bridge(self, m):
        kv = {k.key: k.value for k in m.values}
        self.i.bridge = time.monotonic()
        self.i.bridge_ok = kv.get('connected') == '1'
        if kv.get('has_feedback') == '1':
            self.i.stm_mode, self.i.stm_fault = int(kv['stm_mode']), int(kv['fault'])
            if float(kv['age']) > self.lim.bridge_age:
                self.i.bridge_ok = False

    def on_cmd(self, m):
        self.cmd_t = time.monotonic()
        L = self.lim
        self.cmd = (max(-L.max_speed, min(L.max_speed, m.twist.linear.x)),
                    max(-L.max_yaw_rate, min(L.max_yaw_rate, m.twist.angular.z)))
        if self.mode == 'AUTO':
            self.output(*self.cmd)

    # modes --------------------------------------------------------------
    def set_mode(self, mode, reason):
        if mode != self.mode:
            text = f'{self.mode} -> {mode}: {reason}'
            if mode == 'FAULT':        # two call sites: rclpy forbids changing severity at one line
                self.get_logger().error(text)
            else:
                self.get_logger().info(text)
        was_auto = self.mode == 'AUTO'
        self.mode, self.reason = mode, reason
        self.check.reset()
        self.cmd_t = -1e9
        if mode != 'AUTO':
            self.output(0.0, 0.0)
        self.pub_mode.publish(String(data=mode))
        if was_auto and mode != 'AUTO' and self.cancel.service_is_ready():
            self.cancel.call_async(CancelGoal.Request())

    def srv_auto(self, _, res):
        self.i.now = time.monotonic()
        why = health(self.i, self.lim)
        if self.mode == 'FAULT':
            why = f'clear the fault first with /patrol/stop ({self.reason})'
        elif not why and self.i.stm_mode == 1:
            why = 'the remote controller is active'
        elif not why and (abs(self.i.v) > 0.05 or abs(self.i.w) > 0.15):
            why = 'the robot is moving'
        if not why:
            self.set_mode('AUTO', 'operator request')
        res.success, res.message = not why, why or 'AUTO'
        return res

    def srv_manual(self, _, res):
        self.set_mode('MANUAL', 'operator request')
        res.success, res.message = True, 'MANUAL: the Pi is silent, drive with the remote'
        return res

    def srv_stop(self, _, res):
        self.set_mode('INHIBITED', 'operator stop')
        res.success, res.message = True, 'INHIBITED'
        return res

    # loop ---------------------------------------------------------------
    def tick(self):
        now = self.i.now = time.monotonic()
        if self.mode != 'AUTO':
            if self.mode != 'MANUAL':
                self.output(0.0, 0.0)
            return
        why = health(self.i, self.lim)
        if why:
            return self.set_mode('FAULT', why)
        if self.i.stm_mode == 1:               # REPLACE-WITH-REAL protocol: 1 = remote active
            return self.set_mode('MANUAL', 'STM32 reports the remote took over')
        verdict = self.check.update(now, *self.sent, self.i.v, self.i.w)
        if verdict == 'override':
            return self.set_mode('MANUAL', 'motion that was not commanded: remote took over')
        if verdict == 'stall':
            return self.set_mode('FAULT', 'commanded but not moving (blocked, motor off or remote '
                                          'holding the STM32)')
        if verdict == 'wrong_way':
            return self.set_mode('FAULT', 'moving opposite to the command: check X/Y mapping')
        if now - self.cmd_t > self.lim.cmd_age:
            self.output(0.0, 0.0)

    def output(self, v, w):
        self.sent = (v, w)
        m = TwistStamped()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id = 'base_link'
        m.twist.linear.x, m.twist.angular.z = float(v), float(w)
        self.pub.publish(m)

    def report(self):
        self.pub_mode.publish(String(data=self.mode))
        d = DiagnosticStatus(name='patrol_supervisor', message=f'{self.mode}: {self.reason}')
        d.level = DiagnosticStatus.ERROR if self.mode == 'FAULT' else DiagnosticStatus.OK
        self.i.now = time.monotonic()
        d.values = [KeyValue(key='mode', value=self.mode),
                    KeyValue(key='not_ready', value=health(self.i, self.lim))]
        self.pub_diag.publish(d)


def main():
    rclpy.init()
    n = Supervisor()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        n.destroy_node()
        rclpy.try_shutdown()
