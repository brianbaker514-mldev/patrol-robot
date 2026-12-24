import math
import struct

import pytest
from patrol_stm_bridge.stm_protocol import (AsciiCodec, BinaryCodec, VectorConfig, crc8,
                                            make_codec, twist_to_vector)


def test_straight_and_turn():
    c = VectorConfig(turn_gain_m=0.3)
    assert twist_to_vector(0.3, 0, c) == (300, 0)
    assert twist_to_vector(-0.1, 0, c) == (-100, 0)
    assert twist_to_vector(0, 1.0, c) == (0, 300)       # left turn -> +Y


def test_length_is_limited_but_curve_is_kept():
    c = VectorConfig(max_speed=0.35)
    x, y = twist_to_vector(0.6, 1.0, c)
    assert math.hypot(x, y) == pytest.approx(350, abs=1)
    assert y / x == pytest.approx(0.3 / 0.6, abs=0.01)


def test_axis_options():
    c = VectorConfig(swap_xy=True, invert_x=True)
    assert twist_to_vector(0.2, 0, c) == (0, -200)


def test_dead_band_and_zero():
    c = VectorConfig(min_magnitude=0.05)
    assert twist_to_vector(0.01, 0, c) == (50, 0)
    assert twist_to_vector(0, 0, c) == (0, 0)           # stop is always a true zero


def test_bad_numbers_mean_stop():
    assert twist_to_vector(float('nan'), 0, VectorConfig()) == (0, 0)
    assert twist_to_vector(0, float('inf'), VectorConfig()) == (0, 0)
    with pytest.raises(ValueError):
        twist_to_vector(0.1, 0, VectorConfig(mode='typo'))


def test_heading_mode_angle():
    c = VectorConfig(mode='heading', heading_gain=1.5)
    x, y = twist_to_vector(0.2, 0.75, c)
    assert math.atan2(y, x) == pytest.approx(0.5, abs=0.01)
    assert x == 200


def test_heading_mode_can_turn_on_the_spot_and_stop():
    c = VectorConfig(mode='heading')
    x, y = twist_to_vector(0.0, -0.75, c)
    assert (x, y) != (0, 0) and y < 0 and math.hypot(x, y) == pytest.approx(30, abs=1)
    assert twist_to_vector(0.0, 0.0, c) == (0, 0)


# REPLACE-WITH-REAL protocol: the tests below check OUR proposed frame. Replace them with real recorded bytes.
def test_crc_reference_value():
    assert crc8(b'123456789') == 0xF4                    # published check value of CRC-8


def test_binary_command_bytes():
    f = BinaryCodec().encode(300, -45, True)
    assert len(f) == 10 and f[:3] == b'\xAA\x55\x01'
    assert struct.unpack('<hh', f[4:8]) == (300, -45)
    assert crc8(f[2:-1]) == f[-1]


def status(seq=1):
    b = struct.pack('<BBBBhhH', 0x81, seq, 2, 0, 250, -500, 12100)
    return b'\xAA\x55' + b + bytes([crc8(b)])


def test_status_split_noise_and_corruption():
    c = BinaryCodec()
    good, bad = status(), bytearray(status())
    bad[7] ^= 0x10
    stream = b'\x00\xAA' + good + bytes(bad) + b'\x13' + good
    got = [s for i in range(len(stream)) for s in c.feed(stream[i:i + 1])]
    assert len(got) == 2 and c.bad >= 1
    assert (got[0].v, got[0].w, got[0].battery) == (0.25, -0.5, 12.1)


def test_ascii():
    assert AsciiCodec().encode(120, -30) == b'120,-30\r\n'
    assert make_codec('ascii', template='V{x} {y}\n').encode(1, 2) == b'V1 2\n'
