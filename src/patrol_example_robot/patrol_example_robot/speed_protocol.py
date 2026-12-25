"""Serial messages of the EXAMPLE base board, a board that accepts wheel speeds. No ROS here, so it can be unit tested.

One message = one line of text, so it can be read and typed in any serial terminal:

  computer -> board   $V,<left>,<right>*<sum>              wanted wheel speeds, mm/s
  board -> computer   $S,<left>,<right>,<mV>,<flags>*<sum>  distance each wheel has rolled (mm), battery, flags

sum = all characters between $ and * combined with XOR, two hex digits.
flags: 1 = remote is driving, 2 = E-stop pressed, 4 = encoder or motor fault (motors stay off until the board is restarted).
The board stops by itself if no valid $V arrives for 0.3 s. Its program: firmware/speed_board/speed_board.ino
"""
from dataclasses import dataclass

REMOTE, ESTOP, FAULT = 1, 2, 4


def checksum(text):
    x = 0
    for c in text.encode('ascii'):
        x ^= c
    return f'{x:02X}'


def pack(kind, *numbers):
    text = ','.join([kind] + [str(int(n)) for n in numbers])
    return f'${text}*{checksum(text)}\n'.encode('ascii')


def wheel_speeds(v, w, separation):
    """v m/s forward, w rad/s to the left, distance between the wheels in m -> left, right in m/s."""
    return v - w * separation / 2, v + w * separation / 2


@dataclass
class State:
    left: float                  # m since the board was switched on
    right: float
    volts: float
    flags: int


class StateParser:
    def __init__(self):
        self.buf = b''
        self.bad = 0

    def feed(self, data):
        """Bytes in any portions -> list of State. Damaged lines are counted and skipped."""
        *lines, self.buf = (self.buf + data).split(b'\n')
        self.buf = self.buf[-200:]                      # noise without line ends must not fill the memory
        out = []
        for line in lines:
            try:
                text, total = line.decode('ascii').strip().rsplit('$', 1)[1].split('*')
                if checksum(text) != total.upper():
                    raise ValueError
                kind, *n = text.split(',')
                if kind != 'S' or len(n) != 4:
                    raise ValueError
                n = [int(k) for k in n]
                out.append(State(n[0] / 1000, n[1] / 1000, n[2] / 1000, n[3]))
            except (ValueError, IndexError):            # UnicodeDecodeError is a ValueError
                self.bad += 1
        return out
