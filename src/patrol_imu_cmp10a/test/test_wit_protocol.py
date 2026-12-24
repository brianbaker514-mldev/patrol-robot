import math

import pytest
from patrol_imu_cmp10a.wit_protocol import ACC, ANGLE, GYRO, WitParser, frame, set_register


def sample():
    return frame(ACC, 0, 0, 2048) + frame(GYRO, 0, 0, 1638) + frame(ANGLE, 0, 0, 16384)


def test_scaling():
    (acc, gyro, ang), = WitParser().feed(sample())
    assert acc[2] == pytest.approx(9.807, abs=0.01)                 # 2048 = 1 g at 16 g range
    assert gyro[2] == pytest.approx(math.radians(100), rel=1e-3)    # 1638 = 100 deg/s
    assert ang[2] == pytest.approx(math.pi / 2)


def test_resync_after_garbage_and_bad_checksum():
    p, bad = WitParser(), bytearray(sample())
    bad[14] ^= 0xFF
    data = b'\x55\x01\x02' + bytes(bad) + sample() + sample()
    got = [m for i in range(len(data)) for m in p.feed(data[i:i + 1])]
    assert len(got) == 2 and p.bad >= 1


def test_configuration_bytes_match_vendor_document():
    assert set_register(0x03, 0x09) == bytes.fromhex('FFAA030900')  # 100 Hz
    assert set_register(0x04, 0x06) == bytes.fromhex('FFAA040600')  # 115200 baud
