"""One-time set-up: CMP10A leaves the factory at 9600 baud / 10 Hz. Sets 115200 / 100 Hz.

  ros2 run patrol_imu_cmp10a imu_configure --port /dev/patrol_imu
"""
import argparse
import time

import serial

from .wit_protocol import BAUDS, RATES, SAVE, UNLOCK, WitParser, set_register


def rate_at(port, baud, seconds=1.5):
    with serial.Serial(port, baud, timeout=0.05) as s:
        p, n, end = WitParser(), 0, time.monotonic() + seconds
        while time.monotonic() < end:
            n += len(p.feed(s.read(512)))
    return n / seconds


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    a.add_argument('--port', required=True)
    a.add_argument('--baud', type=int, default=115200, choices=sorted(BAUDS))
    a.add_argument('--rate', type=int, default=100, choices=sorted(RATES))
    a.add_argument('--check', action='store_true', help='only report, change nothing')
    o = a.parse_args()
    found = next((b for b in (115200, 9600, 921600, 230400, 57600, 38400, 19200)
                  if rate_at(o.port, b) > 0), None)
    if not found:
        raise SystemExit('No CMP10A frames at any known baud rate. Check port and cable.')
    print(f'found IMU at {found} baud, {rate_at(o.port, found, 3):.0f} Hz')
    if o.check:
        return
    with serial.Serial(o.port, found, timeout=0.1) as s:
        for cmd in (UNLOCK, set_register(0x02, 0x0E), set_register(0x03, RATES[o.rate]),
                    set_register(0x04, BAUDS[o.baud])):
            s.write(cmd)
            s.flush()
            time.sleep(0.15)
    with serial.Serial(o.port, o.baud, timeout=0.1) as s:
        s.write(UNLOCK)
        time.sleep(0.15)
        s.write(SAVE)
        time.sleep(0.3)
    print(f'now {rate_at(o.port, o.baud, 3):.0f} Hz at {o.baud} baud (wanted {o.rate})')
