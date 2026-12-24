"""Measurements against simulator ground truth.

  evaluate odom  --seconds 300 --out odom.json     (while drive_mapping runs)
  evaluate map   --map map.yaml                    (saved map vs. true walls)
  evaluate goals --n 30 --out goals.json           (navigation mode running)
  evaluate obstacle --n 10 --out obstacle.json     (sudden obstacle ahead: reaction and gap)
  evaluate faults --out faults.json                (link loss, stale sensors, remote override)
"""
import argparse
import json
import math
import random
import time

import numpy as np
import rclpy
import yaml
from diagnostic_msgs.msg import DiagnosticStatus
from geometry_msgs.msg import Point, PoseWithCovarianceStamped, TwistStamped, Vector3Stamped
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from std_srvs.srv import Trigger

from . import world

SX, SY, SA = world.START


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def yaw(q):
    return 2 * math.atan2(q.z, q.w)


def stats(v):
    v = np.asarray(v, float)
    if not len(v):
        return {}
    return {'n': len(v), 'mean': round(float(v.mean()), 4), 'median': round(float(np.median(v)), 4),
            'p95': round(float(np.percentile(v, 95)), 4), 'max': round(float(v.max()), 4)}


class Eval(Node):
    def __init__(self):
        super().__init__('patrol_evaluate')
        self.true = self.odom = None
        self.contacts = 0
        self.log = []
        self.rx = []
        self.mode = ''
        self.message = ''
        self.create_subscription(Odometry, '/sim/ground_truth', self.on_true, 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, qos_profile_sensor_data)
        self.create_subscription(Vector3Stamped, '/sim/stm_rx', self.on_rx, 100)
        self.create_subscription(DiagnosticStatus, '/patrol/status', self.on_status, 10)
        self.remote = self.create_publisher(TwistStamped, '/sim/remote', 10)
        self.fault = self.create_publisher(String, '/sim/fault', 10)
        self.obst = self.create_publisher(Point, '/sim/obstacle', 10)
        self.init = self.create_publisher(PoseWithCovarianceStamped, '/initialpose', 10)
        self.nav = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.goal = None

    def on_true(self, m):
        p = m.pose.pose
        self.true = (p.position.x, p.position.y, yaw(p.orientation), m.twist.twist.linear.x,
                     m.twist.twist.angular.z)
        self.contacts = int(p.position.z)

    def on_odom(self, m):
        p = m.pose.pose
        self.odom = (p.position.x, p.position.y, yaw(p.orientation))

    def on_rx(self, m):
        self.rx.append((time.monotonic(), m.vector.x, m.vector.y))

    def on_status(self, m):
        self.mode, self.message = m.message.split(':')[0], m.message

    def spin(self, seconds=0.0, until=None):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.01)
            if until and until():
                return True
        return False

    def call(self, name):
        c = self.create_client(Trigger, name)
        if not c.wait_for_service(10):
            raise SystemExit(f'{name} not available')
        f = c.call_async(Trigger.Request())
        self.spin(5, f.done)
        return f.result()

    def auto(self, timeout=60):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            r = self.call('/patrol/enable_auto')
            if r.success:
                return
            self.spin(1)
        raise SystemExit(f'cannot enable AUTO: {r.message}')

    def go(self, x, y, a, wait=120):
        """World coordinates -> goal in the map frame. Returns action status (4 = succeeded)."""
        dx, dy = x - SX, y - SY
        g = NavigateToPose.Goal()
        g.pose.header.frame_id = 'map'
        g.pose.pose.position.x = math.cos(SA) * dx + math.sin(SA) * dy
        g.pose.pose.position.y = -math.sin(SA) * dx + math.cos(SA) * dy
        g.pose.pose.orientation.z = math.sin((a - SA) / 2)
        g.pose.pose.orientation.w = math.cos((a - SA) / 2)
        if not self.nav.wait_for_server(30):
            raise SystemExit('Nav2 is not running')
        f = self.nav.send_goal_async(g)
        self.spin(10, f.done)
        self.goal = f.result()
        if not self.goal.accepted:
            return 6
        r = self.goal.get_result_async()
        if not wait:
            return 0
        return r.result().status if self.spin(wait, r.done) else -1

    def stop(self):
        if self.goal:
            f = self.goal.cancel_goal_async()
            self.spin(3, f.done)


def odom(n, o):
    n.spin(5, lambda: n.true and n.odom)
    t0, o0 = n.true, n.odom
    rows, dist, last, end = [], 0.0, t0, time.monotonic() + o.seconds
    idle = time.monotonic()
    while time.monotonic() < end:
        n.spin(0.1)
        t, e = n.true, n.odom
        step = math.hypot(t[0] - last[0], t[1] - last[1])
        dist += step
        last = t
        if abs(t[3]) > 0.02 or abs(t[4]) > 0.05:
            idle = time.monotonic()
        elif dist > 5 and time.monotonic() - idle > 6:
            break
        # both relative to their own start pose
        c, s = math.cos(-t0[2]), math.sin(-t0[2])
        tx, ty = c * (t[0] - t0[0]) - s * (t[1] - t0[1]), s * (t[0] - t0[0]) + c * (t[1] - t0[1])
        c, s = math.cos(-o0[2]), math.sin(-o0[2])
        ex, ey = c * (e[0] - o0[0]) - s * (e[1] - o0[1]), s * (e[0] - o0[0]) + c * (e[1] - o0[1])
        rows.append((dist, math.hypot(tx - ex, ty - ey),
                     abs(math.degrees(wrap(t[2] - t0[2] - e[2] + o0[2])))))
    r = np.array(rows)
    return {'distance_m': round(dist, 1), 'position_error_m': stats(r[:, 1]),
            'heading_error_deg': stats(r[:, 2]), 'final_error_m': round(r[-1, 1], 3),
            'drift_percent': round(100 * r[-1, 1] / dist, 2), 'contacts': n.contacts}


def map_check(o):
    with open(o.map) as f:
        y = yaml.safe_load(f)
    raw = open(o.map.rsplit('/', 1)[0] + '/' + y['image'], 'rb').read()
    toks = []
    data = raw[raw.index(b'\n') + 1:]
    while len(toks) < 3:                                          # PGM header
        line, data = data.split(b'\n', 1)
        if not line.startswith(b'#'):
            toks += line.split()
    w, h = int(toks[0]), int(toks[1])
    im = np.frombuffer(data[:w * h], np.uint8).reshape(h, w)
    v, u = np.nonzero(im < 80)
    r, (ox, oy, _) = y['resolution'], y['origin']
    px, py = ox + (u + 0.5) * r, oy + (h - v - 0.5) * r
    wx = SX + math.cos(SA) * px - math.sin(SA) * py
    wy = SY + math.sin(SA) * px + math.cos(SA) * py
    d = world.distance_to_segments(wx, wy, world.WALLS)
    # coverage: true wall points (inside the building) that have a map cell within 10 cm
    t = np.concatenate([np.stack([np.linspace(a, c, 40), np.linspace(b, e, 40)], 1)
                        for a, b, c, e in world.WALLS])
    near = np.array([np.hypot(wx - a, wy - b).min() for a, b in t]) < 0.10
    return {'occupied_cells': int(len(d)), 'cell_to_wall_m': stats(d),
            'cells_within_5cm_percent': round(100 * float((d < 0.05).mean()), 1),
            'wall_coverage_percent': round(100 * float(near.mean()), 1), 'size_cells': [w, h]}


def goals(n, o):
    random.seed(o.seed)
    n.auto()
    rows, prev = [], None
    for k in range(o.n):
        g = random.choice([q for q in world.GOALS if q != prev])
        prev, a = g, random.choice([0, math.pi / 2, math.pi, -math.pi / 2])
        t0, c0, p, length = time.monotonic(), n.contacts, n.true, 0.0
        if n.mode != 'AUTO':
            n.call('/patrol/stop')
            n.auto()
        st = n.go(*g, a)
        n.spin(1.0)                                              # come to rest
        t = n.true
        row = {'goal': [*g, round(math.degrees(a))], 'status': st,
               'seconds': round(time.monotonic() - t0 - 1, 1),
               'xy_error_m': round(math.hypot(t[0] - g[0], t[1] - g[1]), 4),
               'yaw_error_deg': round(abs(math.degrees(wrap(t[2] - a))), 2),
               'contacts': n.contacts - c0, 'start_distance_m': round(math.hypot(p[0] - g[0], p[1] - g[1]), 2),
               'mode': n.message}
        rows.append(row)
        print(f'{k + 1}/{o.n}', json.dumps(row), flush=True)
        if st == -1:
            n.stop()
    good = [r for r in rows if r['status'] == 4]
    return {'trials': len(rows), 'reached': len(good), 'contacts': sum(r['contacts'] for r in rows),
            'xy_error_m': stats([r['xy_error_m'] for r in good]),
            'yaw_error_deg': stats([r['yaw_error_deg'] for r in good]),
            'seconds': stats([r['seconds'] for r in good]), 'rows': rows}


def obstacle(n, o):
    """Drive along the corridor; a 0.3 m wide object appears ahead. Measure the reaction."""
    n.obst.publish(Point())
    n.auto()
    n.go(1.0, 3.8, 0.0)
    rows = []
    for k in range(o.n):
        if n.mode != 'AUTO':
            n.call('/patrol/stop')
            n.auto()
        gx, ga = (11.0, 0.0) if n.true[0] < 6 else (1.0, math.pi)
        d, c0 = math.cos(ga), n.contacts
        n.go(gx, 3.8, ga, wait=0)
        if not n.spin(40, lambda: n.true[3] > 0.27 and abs(wrap(n.true[2] - ga)) < 0.15):
            rows.append({'error': f'never reached speed ({n.message})'})
            n.stop()
            continue
        n.spin(1.0 + 0.037 * k)                                   # vary the phase to the LiDAR
        t = n.true
        ahead = o.distance + 0.20 + 0.15                          # gap + half length + radius
        n.rx = []
        n.obst.publish(Point(x=t[0] + ahead * math.cos(t[2]), y=t[1] + ahead * math.sin(t[2]), z=0.15))
        t_on, v0, x_on = time.monotonic(), t[3], t[0]
        n.spin(8, lambda: abs(n.true[3]) < 0.02)
        still = time.monotonic() - t_on
        slow = next((r[0] - t_on for r in n.rx if r[1] < 0.93 * 1000 * o.speed), None)
        zero = next((r[0] - t_on for r in n.rx if abs(r[1]) < 30), None)
        rows.append({'speed': round(v0, 3), 'first_reaction_s': slow and round(slow, 3),
                     'zero_command_s': zero and round(zero, 3), 'standstill_s': round(still, 3),
                     'travel_m': round(abs(n.true[0] - x_on), 3),
                     'gap_left_m': round(o.distance - abs(n.true[0] - x_on), 3),
                     'contacts': n.contacts - c0})
        print(json.dumps(rows[-1]), flush=True)
        n.stop()
        n.obst.publish(Point())
        n.spin(1.5)
    ok = [r for r in rows if 'speed' in r]
    return {'contacts': sum(r['contacts'] for r in ok), 'rows': rows,
            **{k: stats([r[k] for r in ok if r[k] is not None]) for k in (
                'first_reaction_s', 'zero_command_s', 'standstill_s', 'travel_m', 'gap_left_m')}}


def faults(n, o):
    out = {}
    n.obst.publish(Point())
    n.auto()
    n.go(1.0, 3.8, math.pi)

    def moving():
        if n.mode != 'AUTO':
            n.call('/patrol/stop')
            n.auto()
        n.stop()
        n.go(*((11.0, 3.8, 0.0) if n.true[0] < 6 else (1.0, 3.8, math.pi)), wait=0)
        if not n.spin(60, lambda: n.true[3] > 0.25):
            raise SystemExit('robot did not start: ' + n.message)
        n.spin(1.0)

    def measure(name, start, clear, limit=6.0):
        moving()
        x, y = n.true[:2]
        t0 = time.monotonic()
        start()
        n.spin(limit, lambda: abs(n.true[3]) < 0.02 and abs(n.true[4]) < 0.05)
        stopped = abs(n.true[3]) < 0.02
        r = {'stopped': stopped, 'seconds': round(time.monotonic() - t0, 2),
             'travel_m': round(math.hypot(n.true[0] - x, n.true[1] - y), 3)}
        n.spin(2.6)
        r['supervisor'] = n.message
        clear()
        n.spin(2.0)
        r['stays_stopped_after_recovery'] = abs(n.true[3]) < 0.02 if n.mode != 'AUTO' else 'n/a (still AUTO)'
        out[name] = r
        print(name, json.dumps(r), flush=True)

    def flag(f):
        return lambda: n.fault.publish(String(data=f))
    measure('LiDAR data stops', flag('+lidar'), flag('-lidar'))
    measure('RS232 commands lost (STM32 watchdog on)', flag('+stm'), flag('-stm'))
    measure('motor power lost', flag('+motor'), flag('-motor'))
    measure('operator stop service', lambda: n.call('/patrol/stop'), lambda: None)

    # IMU loss must be survivable, or stop safely
    moving()
    n.fault.publish(String(data='+imu'))
    c0 = n.contacts
    n.spin(6)
    out['IMU data stops'] = {'mode_after_6s': n.message, 'contacts': n.contacts - c0}
    n.fault.publish(String(data='-imu'))
    print('IMU', out['IMU data stops'], flush=True)
    n.spin(3)

    # Operator takes over with the remote, holds the robot backwards slowly, then lets go.
    moving()
    m = TwistStamped()
    m.twist.linear.x = -0.2
    t0, seen = time.monotonic(), None
    while time.monotonic() - t0 < 4:
        n.remote.publish(m)
        n.spin(0.05)
        if seen is None and n.mode != 'AUTO':
            seen = round(time.monotonic() - t0, 2)
    n.spin(1.5)
    out['remote takes over while driving'] = {
        'pi_notices_after_s': seen, 'supervisor': n.message,
        'robot_stays_still_after_release': abs(n.true[3]) < 0.02}
    print('remote', out['remote takes over while driving'], flush=True)
    return out


def blocked(n, o):
    """Close the only door to room B with an object the map does not know."""
    n.auto()
    n.go(7.0, 3.8, 0.0)
    n.obst.publish(Point(x=8.5, y=4.6, z=0.42))
    n.spin(1)
    c0, t0 = n.contacts, time.monotonic()
    st = n.go(9.0, 6.4, 0.0, wait=150)
    res = {'closed_door_status': st, 'meaning': {4: 'reached', 5: 'cancelled', 6: 'aborted: no route',
                                                 -1: 'still trying'}.get(st),
           'seconds': round(time.monotonic() - t0, 1), 'contacts': n.contacts - c0,
           'supervisor': n.message}
    n.stop()
    n.obst.publish(Point())
    if n.mode != 'AUTO':
        n.call('/patrol/stop')
        n.auto()
    res['after_door_opens'] = n.go(9.0, 6.4, 0.0)
    return res


def runaway(n, o):
    """RS232 cable pulled while driving. Run with an STM32 that has no command watchdog."""
    n.auto()
    n.go(1.0, 3.8, 0.0)
    n.go(11.0, 3.8, 0.0, wait=0)
    n.spin(40, lambda: n.true[3] > 0.25)
    n.spin(1)
    x, c0, t0 = n.true[0], n.contacts, time.monotonic()
    n.fault.publish(String(data='+stm'))
    n.spin(60, lambda: abs(n.true[3]) < 0.02)
    return {'travel_after_cable_loss_m': round(n.true[0] - x, 2), 'contacts': n.contacts - c0,
            'seconds': round(time.monotonic() - t0, 1), 'supervisor': n.message}


def latency(n, o):
    """Software delays, measured while the robot drives."""
    d = {'scan_age_at_navigation_ms': [], 'cmd_vel_to_stm32_bytes_ms': [], 'odometry_age_ms': []}
    pend = []

    def now():
        return n.get_clock().now().nanoseconds / 1e6

    def ms(h):
        return h.stamp.sec * 1e3 + h.stamp.nanosec / 1e6

    def rx(m):
        while pend and pend[0] <= ms(m.header):
            d['cmd_vel_to_stm32_bytes_ms'].append(ms(m.header) - pend.pop(0))
    n.create_subscription(LaserScan, '/scan', lambda m: d['scan_age_at_navigation_ms'].append(
        now() - ms(m.header)), qos_profile_sensor_data)
    n.create_subscription(Odometry, '/odom', lambda m: d['odometry_age_ms'].append(
        now() - ms(m.header)), qos_profile_sensor_data)
    n.create_subscription(TwistStamped, '/cmd_vel_safe', lambda m: pend.append(ms(m.header)), 10)
    n.create_subscription(Vector3Stamped, '/sim/stm_rx', rx, 10)
    n.spin(o.seconds)
    return {k: stats(v) for k, v in d.items()}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    a.add_argument('what', choices=['odom', 'map', 'goals', 'obstacle', 'faults', 'blocked', 'runaway',
                                    'latency'])
    a.add_argument('--map')
    a.add_argument('--n', type=int, default=30)
    a.add_argument('--seed', type=int, default=7)
    a.add_argument('--seconds', type=float, default=500)
    a.add_argument('--distance', type=float, default=0.6, help='free gap when the object appears')
    a.add_argument('--speed', type=float, default=0.30)
    a.add_argument('--out')
    o = a.parse_args()
    if o.what == 'map':
        res = map_check(o)
    else:
        rclpy.init()
        n = Eval()
        res = {'odom': odom, 'goals': goals, 'obstacle': obstacle, 'faults': faults,
               'blocked': blocked, 'runaway': runaway, 'latency': latency}[o.what](n, o)
        rclpy.try_shutdown()
    if o.out:
        with open(o.out, 'w') as f:
            json.dump(res, f, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != 'rows'}, indent=1))
