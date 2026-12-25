"""STM32 link of the existing robot, taken from its working program main_.py (pages 24-29). No ROS here.

The Pi never sends a speed. It sends "you are HERE, drive THERE" and the STM32 drives to that point by itself.
19200 baud, 8N1, no checksum, one reply for every message. All numbers: 2 bytes, high byte first, never negative.

Pi -> STM32, 16 bytes:   55  X Y heading (now)  X Y heading (target)  control  light  AA
STM32 -> Pi, 22 bytes:   55  ?  X X  ?  Y Y  heading heading  stopped  battery  ? x 10  AA
X and Y in cm, heading in 0.001 rad from 0 to 2 pi, counter-clockwise.

NOT in the old program, worked out here (guide step 4 checks each of them on the robot):
  - meaning of control: 0 = only ask, 1 = new target, 2 = same target, corrected position (from the way it is used)
  - stop: there is no stop command, so "stop" is a new target at the place where the robot is
  - the reply bytes marked ? are not used; they are shown in /stm/status
"""
import math
import struct
from dataclasses import dataclass

ASK, NEW_TARGET, SAME_TARGET = 0, 1, 2
CENTRE = 150.0                   # m. Our (0, 0) is sent as (150, 150), because the numbers cannot be negative
LIMIT = 327.0                    # m. Stays below 32768 cm


def wrap(a):
    return math.atan2(math.sin(a), math.cos(a))


def compose(p, d):
    """Pose p moved by d, where d is given in the direction of p."""
    c, s = math.cos(p[2]), math.sin(p[2])
    return p[0] + c * d[0] - s * d[1], p[1] + s * d[0] + c * d[1], p[2] + d[2]


def to_units(pose):
    """(x m, y m, heading rad) -> the three numbers in a message."""
    x, y, a = pose
    if not all(map(math.isfinite, pose)) or not (0 <= x <= LIMIT and 0 <= y <= LIMIT):
        raise ValueError(f'position cannot be sent: {pose}')
    return round(x * 100), round(y * 100), round((a % (2 * math.pi)) * 1000) % 6283


def encode(cur, tar, control, light=0):
    """cur, tar: numbers from to_units()."""
    return struct.pack('>B6HBBB', 0x55, *cur, *tar, control, light, 0xAA)


@dataclass
class Reply:
    x: float
    y: float
    heading: float
    stopped: int                 # 0 = driving, 1 = stopped / arrived
    battery: int                 # unit unknown
    units: tuple                 # x, y, heading exactly as received
    raw: bytes


class ReplyParser:
    SIZE = 22

    def __init__(self):
        self.buf = bytearray()
        self.bad = 0

    def feed(self, data):
        self.buf += data
        out = []
        while True:
            i = self.buf.find(0x55)
            if i < 0:
                self.buf.clear()
                return out
            del self.buf[:i]
            if len(self.buf) < self.SIZE:
                return out
            f = bytes(self.buf[:self.SIZE])
            u = struct.unpack('>HxHH', f[2:9])
            # There is no checksum: the end byte and a possible heading are the only checks.
            if f[21] != 0xAA or u[2] > 6300:
                self.bad += 1
                del self.buf[:1]
                continue
            out.append(Reply(u[0] / 100, u[1] / 100, u[2] / 1000, f[9], f[10], u, f))
            del self.buf[:self.SIZE]


class Lead:
    """Speed command -> a target a short way ahead of the robot.

    The STM32 chooses its own speed, so the target runs ahead at the commanded speed instead. The robot can then not be
    faster than that on average, and if the Pi or the cable fails it stops after at most max_lead metres.
    """

    def __init__(self, max_lead=0.5, max_turn=0.6):
        self.max_lead, self.max_turn = max_lead, max_turn
        self.reset()

    def reset(self):
        self.dist = self.turn = 0.0

    def update(self, v, w, dt, moved, turned):
        """v m/s, w rad/s; moved/turned: what the robot did in dt. -> target relative to the robot, or None = stop.

        Backwards is refused: a target behind the robot could make the STM32 turn round first.
        """
        if not (math.isfinite(v) and math.isfinite(w)) or v < -0.01 or (abs(v) <= 0.01 and abs(w) <= 0.02):
            self.reset()
            return None
        if v <= 0.01:                                             # turn on the spot
            self.dist = 0.0
            s = math.copysign(1.0, w)
            if self.turn * s < 0:
                self.turn = 0.0
            self.turn = s * min(self.max_turn, max(0.0, abs(self.turn) + abs(w) * dt - s * turned))
            return 0.0, 0.0, self.turn
        self.turn = 0.0
        self.dist = min(self.max_lead, max(0.0, self.dist + v * dt - moved))
        k, d = w / v, self.dist
        a = d * k
        if abs(a) > self.max_turn:
            a = math.copysign(self.max_turn, a)
            d = a / k
        if abs(a) < 1e-3:
            return d, 0.0, a
        return math.sin(a) / k, (1 - math.cos(a)) / k, a
