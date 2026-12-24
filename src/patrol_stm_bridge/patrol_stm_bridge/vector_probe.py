"""Bench tool: send ONE raw X/Y vector for a short time, then stop. Wheels OFF the ground first.

  ros2 run patrol_stm_bridge vector_probe --port /dev/patrol_stm32 --x 100 --y 0 --seconds 1
Every byte sent and received is written to a CSV log to send back to the developer.
"""
import argparse
import csv
import time

import serial

from .stm_protocol import make_codec


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    a.add_argument('--port', required=True)
    # REPLACE-WITH-REAL protocol: baud, codec and template defaults are assumptions, same as robot.yaml
    a.add_argument('--baud', type=int, default=115200)
    a.add_argument('--codec', choices=['binary', 'ascii'], default='binary')
    a.add_argument('--template', default='{x},{y}\\r\\n')
    a.add_argument('--x', type=int, required=True)
    a.add_argument('--y', type=int, required=True)
    a.add_argument('--seconds', type=float, default=1.0)
    a.add_argument('--rate', type=float, default=20.0)
    a.add_argument('--no-stop', action='store_true',
                   help='go silent instead of sending zero: tests the STM32 watchdog')
    a.add_argument('--listen', type=float, default=2.0, help='seconds to record after the motion')
    a.add_argument('--log', default=f'probe_{int(time.time())}.csv')
    o = a.parse_args()
    if not 0 < o.seconds <= 5:
        a.error('--seconds must be between 0 and 5')
    codec = make_codec(o.codec, template=o.template.encode().decode('unicode_escape'))
    ser = serial.Serial(o.port, o.baud, timeout=0.005)
    t0 = time.monotonic()
    with open(o.log, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['t_s', 'dir', 'hex', 'decoded'])

        def put(x, y):
            b = codec.encode(x, y)
            ser.write(b)
            w.writerow([f'{time.monotonic() - t0:.4f}', 'TX', b.hex(' '), f'{x},{y}'])

        def listen(until):
            while time.monotonic() < until:
                d = ser.read(256)
                if d:
                    w.writerow([f'{time.monotonic() - t0:.4f}', 'RX', d.hex(' '),
                                '; '.join(map(str, codec.feed(d)))])
        try:
            end = t0 + o.seconds
            while time.monotonic() < end:
                put(o.x, o.y)
                listen(time.monotonic() + 1 / o.rate)
        finally:
            if not o.no_stop:
                for _ in range(5):
                    put(0, 0)
                    time.sleep(0.02)
            listen(time.monotonic() + o.listen)
    print(f'done, log: {o.log}')
