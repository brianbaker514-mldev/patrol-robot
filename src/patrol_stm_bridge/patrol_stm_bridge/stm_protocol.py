"""STM32 link: velocity -> X/Y vector mapping, and byte codecs. No ROS here.

REPLACE-WITH-REAL protocol: NOTHING in this file is confirmed by the STM32 team yet. The byte layout, the
checksum, the units and the meaning of X/Y are our own proposal (1_STM32_INTERFACE_REQUEST.md).
Assumed: the vector is in the robot frame, its length is the speed and its angle is the direction.
+X is forward, +Y is left.
When the real protocol is known: change it here, in robot.yaml, in the simulator (sim_node.py,
decode/firmware) and in test/test_stm_protocol.py.
"""
import math
import struct
from dataclasses import dataclass

# REPLACE-WITH-REAL protocol: mode numbers the real firmware reports (rules.py/supervisor_node.py use 1 = remote)
REMOTE, AUTO, FAULT = 1, 2, 3   # status.mode; 0 = idle


# REPLACE-WITH-REAL values: these defaults are guesses. Set the real ones in robot.yaml, not here.
@dataclass
class VectorConfig:
    mode: str = 'mix'            # 'mix' or 'heading'
    turn_gain_m: float = 0.30    # mix: Y [m/s] that produces 1 rad/s of turning
    heading_gain: float = 1.5    # heading: rad/s the STM32 produces per rad of vector angle
    max_heading: float = 1.0     # heading: largest vector angle used while driving [rad]
    turn_speed: float = 0.03     # heading: small vector length used to turn (almost) on the spot
    max_speed: float = 0.35      # vector length limit [m/s]
    units_per_mps: float = 1000.0
    swap_xy: bool = False
    invert_x: bool = False
    invert_y: bool = False
    min_magnitude: float = 0.0   # motor dead-band compensation [m/s]


def twist_to_vector(v, w, c):
    """Forward speed v [m/s] and yaw rate w [rad/s] -> integer (X, Y) in STM32 units."""
    if not (math.isfinite(v) and math.isfinite(w)):
        return 0, 0
    # REPLACE-WITH-REAL protocol: how the STM32 turns X/Y into motion. 'mix' and 'heading' are two guesses;
    # if the firmware does something else, add a third branch with its real formula.
    if c.mode == 'mix':
        x, y = v, w * c.turn_gain_m
    elif c.mode == 'heading':
        a = max(-c.max_heading, min(c.max_heading, w / c.heading_gain))
        if abs(v) < c.turn_speed and abs(w) > 0.05:      # turning on the spot needs some length
            x, y = c.turn_speed * math.cos(a), c.turn_speed * math.sin(a)
        else:
            x, y = v, abs(v) * math.tan(a)
    else:
        raise ValueError(f'unknown vector mode {c.mode!r}')
    mag = math.hypot(x, y)
    if mag < 1e-3:
        return 0, 0
    k = 1.0
    if mag > c.max_speed:            # scale both, so the curve radius is kept
        k = c.max_speed / mag
    elif mag < c.min_magnitude:
        k = c.min_magnitude / mag
    x, y = x * k * c.units_per_mps, y * k * c.units_per_mps
    if c.invert_x:
        x = -x
    if c.invert_y:
        y = -y
    if c.swap_xy:
        x, y = y, x
    return int(round(x)), int(round(y))


# REPLACE-WITH-REAL protocol: the real checksum may be another CRC, a plain sum, or none.
def crc8(data):
    """CRC-8, polynomial 0x07, initial value 0."""
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc


@dataclass
class Status:
    seq: int
    mode: int
    fault: int
    v: float
    w: float
    battery: float


def clamp16(n):
    return max(-32768, min(32767, int(n)))


# REPLACE-WITH-REAL protocol: header AA 55, IDs 01/81, field order, sizes, byte order and units are invented.
# Put the real command bytes in encode() and the real status bytes in feed().
class BinaryCodec:
    """Proposed frame. Command: AA 55 01 seq X(i16) Y(i16) flags crc8 (10 bytes, little endian).
    Status:  AA 55 81 seq mode fault v(i16 mm/s) w(i16 mrad/s) battery(u16 mV) crc8 (13 bytes)."""
    STATUS_LEN = 13

    def __init__(self, **_):
        self.seq = 0
        self.buf = bytearray()
        self.bad = 0

    def encode(self, x, y, enable=True):
        self.seq = (self.seq + 1) & 0xFF
        body = struct.pack('<BBhhB', 0x01, self.seq, clamp16(x), clamp16(y), int(enable))
        return b'\xAA\x55' + body + bytes([crc8(body)])

    def feed(self, data):
        self.buf += data
        out = []
        while True:
            i = self.buf.find(b'\xAA\x55')
            if i < 0:
                del self.buf[:-1]
                return out
            del self.buf[:i]
            if len(self.buf) < self.STATUS_LEN:
                return out
            f = bytes(self.buf[:self.STATUS_LEN])
            if f[2] != 0x81 or crc8(f[2:-1]) != f[-1]:
                self.bad += 1
                del self.buf[:2]
                continue
            seq, mode, fault, v, w, mv = struct.unpack('<BBBhhH', f[3:-1])
            out.append(Status(seq, mode, fault, v / 1000, w / 1000, mv / 1000))
            del self.buf[:self.STATUS_LEN]


# REPLACE-WITH-REAL protocol: only for firmware that reads text. Set the real text in robot.yaml: ascii_template.
class AsciiCodec:
    """Plain text vector, e.g. template '{x},{y}\\r\\n'. No feedback is decoded."""

    def __init__(self, template='{x},{y}\r\n', **_):
        self.template = template
        self.bad = 0

    def encode(self, x, y, enable=True):
        return self.template.format(x=clamp16(x), y=clamp16(y), en=int(enable)).encode('ascii')

    def feed(self, data):
        return []


def make_codec(name, **kw):
    return {'binary': BinaryCodec, 'ascii': AsciiCodec}[name](**kw)
