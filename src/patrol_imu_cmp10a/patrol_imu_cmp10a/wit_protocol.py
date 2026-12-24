"""WIT serial protocol used by the CMP10A: 11-byte frames 55 TYPE d0..d7 SUM. No ROS here.

REPLACE-WITH-REAL check: written from the WIT manual, never tried on the real CMP10A. Compare the frame
types, the scales (16 g, 2000 deg/s, 180 deg) and the register values below with the manual of YOUR unit.
"""
import math
import struct

ACC, GYRO, ANGLE = 0x51, 0x52, 0x53
G = 9.80665


class WitParser:
    def __init__(self):
        self.buf = bytearray()
        self.bad = 0
        self.acc = self.gyro = None

    def feed(self, data):
        """Returns [(acc m/s2, gyro rad/s, angle rad)], one per complete ANGLE frame."""
        self.buf += data
        out = []
        while len(self.buf) >= 11:
            if self.buf[0] != 0x55 or not 0x50 <= self.buf[1] <= 0x5F:
                del self.buf[0]
                continue
            f = bytes(self.buf[:11])
            if sum(f[:10]) & 0xFF != f[10]:
                self.bad += 1
                del self.buf[0]
                continue
            del self.buf[:11]
            a, b, c, _ = struct.unpack('<hhhh', f[2:10])
            if f[1] == ACC:
                self.acc = tuple(v / 32768 * 16 * G for v in (a, b, c))
            elif f[1] == GYRO:
                self.gyro = tuple(math.radians(v / 32768 * 2000) for v in (a, b, c))
            elif f[1] == ANGLE and self.acc and self.gyro:
                out.append((self.acc, self.gyro, tuple(v / 32768 * math.pi for v in (a, b, c))))
                self.acc = self.gyro = None
        return out


def frame(kind, a, b, c, d=0):
    body = struct.pack('<BBhhhh', 0x55, kind, a, b, c, d)
    return body + bytes([sum(body) & 0xFF])


UNLOCK = bytes.fromhex('FFAA6988B5')
SAVE = bytes.fromhex('FFAA000000')
RATES = {10: 0x06, 20: 0x07, 50: 0x08, 100: 0x09, 200: 0x0B}
BAUDS = {9600: 0x02, 19200: 0x03, 38400: 0x04, 57600: 0x05, 115200: 0x06, 230400: 0x07}


def set_register(reg, value):
    return bytes([0xFF, 0xAA, reg, value & 0xFF, value >> 8])
