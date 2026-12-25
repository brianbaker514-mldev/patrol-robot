"""Bench test of the STM32 link. Stop the robot software first; only one program can use the port.

  ros2 run patrol_stm_bridge stm_test ask                     nothing moves: shows position, stop flag, battery
  ros2 run patrol_stm_bridge stm_test forward --metres 0.5    wheels OFF the ground first
  ros2 run patrol_stm_bridge stm_test left --degrees 30
  ros2 run patrol_stm_bridge stm_test stop                    drives towards 1 m, sends "stop" after 1 second

Prints what the STM32 itself reports. Every byte goes to a CSV log to send back to the developer.
"""
import argparse
import csv
import math
import time

import serial

from . import site_config
from .stm_protocol import ASK, CENTRE, NEW_TARGET, ReplyParser, compose, encode, to_units, wrap


class Link:
    def __init__(self, port, baud, log):
        self.ser = serial.Serial(port, baud, timeout=0.005)
        self.parser, self.t0 = ReplyParser(), time.monotonic()
        self.file = open(log, 'w', newline='')
        self.csv = csv.writer(self.file)
        self.csv.writerow(['t_s', 'dir', 'hex', 'x', 'y', 'heading', 'stopped', 'battery'])
        self.tx = self.rx = 0

    def talk(self, cur, tar, control, wait=0.1):
        """Send one message, return the last reply that came within `wait` seconds."""
        b = encode(cur, tar, control)
        self.ser.write(b)
        self.tx += 1
        self.csv.writerow([f'{time.monotonic() - self.t0:.4f}', 'TX', b.hex(' ')])
        got, end = None, time.monotonic() + wait
        while time.monotonic() < end:
            d = self.ser.read(64)
            for r in self.parser.feed(d) if d else ():
                got = r
                self.rx += 1
                self.csv.writerow([f'{time.monotonic() - self.t0:.4f}', 'RX', r.raw.hex(' '), r.x, r.y, r.heading,
                                   r.stopped, r.battery])
        return got


def show(t, r):
    print(f'  {t:5.1f} s   x {r.x:7.2f}  y {r.y:7.2f}  heading {math.degrees(r.heading):6.1f} deg   '
          f'stopped {r.stopped}  battery {r.battery}   {r.raw.hex(" ")}')


def main():
    try:
        s = site_config.load().get('stm32', {})      # same settings as the robot software
    except ValueError as e:
        raise SystemExit(f'WRONG: {e}')
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    a.add_argument('what', choices=['ask', 'forward', 'left', 'right', 'stop'])
    a.add_argument('--metres', type=float, default=0.5)
    a.add_argument('--degrees', type=float, default=30)
    a.add_argument('--seconds', type=float, default=8, help='longest time to watch')
    a.add_argument('--port', default=s.get('port', '/dev/SGUTTL'))
    a.add_argument('--baud', type=int, default=s.get('baud', 19200))
    a.add_argument('--log', default=f'stm_test_{int(time.time())}.csv')
    o = a.parse_args()
    if not 0.05 <= o.metres <= 2 or not 5 <= o.degrees <= 90 or not 1 <= o.seconds <= 30:
        a.error('limits: --metres 0.05-2, --degrees 5-90, --seconds 1-30')
    n = Link(o.port, o.baud, o.log)
    first = None
    for _ in range(10):
        first = first or n.talk((0, 0, 0), (0, 0, 0), ASK)
    if not first:
        raise SystemExit(f'NO ANSWER from {o.port} at {o.baud} baud. Check power, cable, port, and that main_.py is '
                         'not running.')
    print(f'answers: {n.rx} of {n.tx}')
    show(0, first)
    if o.what == 'ask':
        for k in range(20):
            r = n.talk(first.units, first.units, ASK)
            if r and k % 5 == 4:
                show((k + 1) / 10, r)
        print(f'answers: {n.rx} of {n.tx}, damaged: {n.parser.bad}. Log: {o.log}')
        return
    start = (CENTRE, CENTRE, math.pi)                # far from 0, where the numbers would become negative
    here = to_units(start)
    n.talk(here, here, NEW_TARGET)
    r = n.talk(here, here, ASK)
    if not r or math.hypot(r.x - CENTRE, r.y - CENTRE) > 0.1:
        raise SystemExit('The STM32 did not take over the position we sent. Not moving. Send the log: ' + o.log)
    print('the STM32 took over our position: yes')
    move = {'forward': (o.metres, 0, 0), 'stop': (1.0, 0, 0), 'left': (0, 0, math.radians(o.degrees)),
            'right': (0, 0, -math.radians(o.degrees))}[o.what]
    target = to_units(compose(start, move))
    t0, stop_at, last, arrived, top = time.monotonic(), None, r, None, 0.0
    try:
        n.talk(here, target, NEW_TARGET)
        while time.monotonic() - t0 < o.seconds:
            t = time.monotonic() - t0
            r = n.talk(last.units, target, ASK)
            if not r:
                continue
            top = max(top, math.hypot(r.x - last.x, r.y - last.y) / 0.1)
            last = r
            show(t, r)
            if o.what == 'stop' and stop_at is None and t > 1:
                n.talk(r.units, r.units, NEW_TARGET)
                target, stop_at = r.units, (t, r)
                print('  ----- stop sent')
            if r.stopped and t > 0.5 and (o.what != 'stop' or stop_at):
                arrived = arrived or t
                if t - arrived > 1:
                    break
    finally:
        for _ in range(3):
            n.talk(last.units, last.units, NEW_TARGET, 0.05)
    d, turn = math.hypot(last.x - CENTRE, last.y - CENTRE), math.degrees(wrap(last.heading - math.pi))
    print(f'\nmoved {d:.2f} m, turned {turn:+.0f} deg, highest speed about {top:.2f} m/s, '
          + (f'stop flag after {arrived:.1f} s' if arrived else 'stop flag never came'))
    if stop_at:
        far = math.hypot(last.x - stop_at[1].x, last.y - stop_at[1].y)
        print(f'after "stop" the wheels ran {far:.2f} m further: ' + ('PASS' if far < 0.25 and d > 0.03 else 'FAIL'))
    else:
        want = o.metres if o.what == 'forward' else o.degrees
        have = d if o.what == 'forward' else turn * (1 if o.what == 'left' else -1)
        print('PASS' if 0.6 * want < have < 1.4 * want else 'FAIL: not the requested movement')
    print(f'answers: {n.rx} of {n.tx}, damaged: {n.parser.bad}. Log: {o.log}')


if __name__ == '__main__':
    main()
