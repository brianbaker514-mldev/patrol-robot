"""Calibration on the floor: send ONE raw vector, measure the real motion with LiDAR + gyro.

Start first:   ros2 launch patrol_robot_bringup robot.launch.py mode:=sensors
               ros2 service call /patrol/enable_manual std_srvs/srv/Trigger
Then e.g.:     ros2 run patrol_stm_bridge motion_test --x 150 --y 0 --seconds 2
               ros2 run patrol_stm_bridge motion_test --x 0 --y 150 --seconds 3
Keep 1.5 m free in every direction and one person at the emergency stop.
"""
import argparse
import math
import statistics
import time

import rclpy
import serial
from nav_msgs.msg import Odometry
from rclpy.qos import qos_profile_sensor_data
from std_msgs.msg import String

from .stm_protocol import make_codec


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    a.add_argument('--port', default='/dev/patrol_stm32')
    # REPLACE-WITH-REAL protocol: baud, codec and template defaults are assumptions, same as robot.yaml
    a.add_argument('--baud', type=int, default=115200)
    a.add_argument('--codec', choices=['binary', 'ascii'], default='binary')
    a.add_argument('--template', default='{x},{y}\\r\\n')
    a.add_argument('--units-per-mps', type=float, default=1000.0)
    a.add_argument('--x', type=int, required=True)
    a.add_argument('--y', type=int, required=True)
    a.add_argument('--seconds', type=float, default=2.0)
    o = a.parse_args()
    if not 0.5 <= o.seconds <= 5:
        a.error('--seconds must be between 0.5 and 5')
    rclpy.init()
    n = rclpy.create_node('motion_test')
    rows, mode = [], ['']
    n.create_subscription(Odometry, '/odom', lambda m: rows.append((
        time.monotonic(), m.pose.pose.position.x, m.pose.pose.position.y,
        2 * math.atan2(m.pose.pose.orientation.z, m.pose.pose.orientation.w),
        m.twist.twist.linear.x, m.twist.twist.angular.z)), qos_profile_sensor_data)
    n.create_subscription(String, '/patrol/mode', lambda m: mode.__setitem__(0, m.data), 10)

    def spin(sec):
        end = time.monotonic() + sec
        while time.monotonic() < end:
            rclpy.spin_once(n, timeout_sec=0.005)
    spin(2.0)
    if mode[0] != 'MANUAL' or not rows:
        raise SystemExit(f'need mode MANUAL and /odom running (mode={mode[0]!r}, odom={bool(rows)})')
    if abs(rows[-1][4]) > 0.02 or abs(rows[-1][5]) > 0.05:
        raise SystemExit('the robot is already moving')
    codec = make_codec(o.codec, template=o.template.encode().decode('unicode_escape'))
    with serial.Serial(o.port, o.baud, timeout=0, write_timeout=0.2) as s:
        rows.clear()
        t0 = time.monotonic()
        try:
            while time.monotonic() - t0 < o.seconds:
                s.write(codec.encode(o.x, o.y))
                spin(0.05)
        finally:
            t1 = time.monotonic()
            for _ in range(5):
                s.write(codec.encode(0, 0))
                time.sleep(0.02)
        spin(2.0)
    steady = [r for r in rows if t0 + 0.6 * o.seconds < r[0] < t1]
    v, w = (statistics.median(r[k] for r in steady) for k in (4, 5))
    first = next((r[0] - t0 for r in rows if abs(r[4]) > 0.02 or abs(r[5]) > 0.06), None)
    at_stop = min(rows, key=lambda r: abs(r[0] - t1))
    end = rows[-1]
    turned = sum(math.atan2(math.sin(b[3] - c[3]), math.cos(b[3] - c[3]))
                 for c, b in zip(rows, rows[1:]))
    print(f'\nvector X={o.x} Y={o.y} for {o.seconds} s')
    print(f'  forward speed        {v:+.3f} m/s')
    print(f'  yaw rate             {w:+.3f} rad/s')
    print(f'  total turn           {math.degrees(turned):+.1f} deg')
    print(f'  first motion after   {first * 1000:.0f} ms' if first else '  NO MOTION SEEN')
    print(f'  coasting after stop  {math.hypot(end[1] - at_stop[1], end[2] - at_stop[2]):.3f} m')
    if abs(v) > 0.03 and o.y == 0:
        print(f'  -> units_per_mps: {abs(o.x / v):.0f}   (now {o.units_per_mps:.0f})')
        if v * o.x < 0:
            print('  -> X is reversed: set invert_x: true')
    if abs(w) > 0.1 and o.x == 0:
        print(f'  -> turn_gain_m: {abs(o.y / o.units_per_mps / w):.3f}')
        if w * o.y < 0:
            print('  -> Y is reversed: set invert_y: true')
    if (o.y == 0 and abs(w) > 0.15 and abs(v) < 0.03) or (o.x == 0 and abs(v) > 0.05 and abs(w) < 0.1):
        print('  -> X and Y look exchanged: set swap_xy: true')
    rclpy.try_shutdown()
