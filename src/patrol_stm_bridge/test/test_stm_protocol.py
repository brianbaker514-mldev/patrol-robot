import math

import pytest
from patrol_stm_bridge.stm_protocol import (NEW_TARGET, Lead, ReplyParser, compose, encode, to_units)


def old_program(cur_pos, tar_pos, control_flag, light_flag):
    """send_to_core() of main_.py, pages 24-25, copied line by line."""
    cur_pos, tar_pos = list(cur_pos), list(tar_pos)
    while cur_pos[2] < 0:
        cur_pos[2] += 2 * math.pi
    while cur_pos[2] > 2 * math.pi:
        cur_pos[2] -= 2 * math.pi
    for p in (cur_pos, tar_pos):
        p[0] *= 100
        p[1] *= 100
        p[2] *= 1000
    b = bytearray(16)
    b[0] = 0x55
    for i, v in enumerate(cur_pos + tar_pos):
        b[1 + 2 * i] = (int(v) >> 8) & 0xFF
        b[2 + 2 * i] = int(v) & 0xFF
    b[13], b[14], b[15] = control_flag, light_flag, 0xAA
    return bytes(b)


def test_same_bytes_as_the_old_program():
    cur, tar = (27.30, 74.60, math.radians(-120)), (15.60, 54.45, math.radians(240))
    new, old = encode(to_units(cur), to_units(tar), 1, 1), old_program(cur, tar, 1, 1)
    assert len(new) == 16
    for i in range(1, 13, 2):                                     # we round, the old program cut off: 1 unit
        assert abs(int.from_bytes(new[i:i + 2], 'big') - int.from_bytes(old[i:i + 2], 'big')) <= 1
    assert (new[0], new[13:]) == (old[0], old[13:])
    assert encode((2730, 7460, 4188), (1560, 5445, 4189), 2).hex() == '550aaa1d24105c061815451 05d0200aa'.replace(' ', '')


def test_impossible_positions_are_refused():
    for bad in ((-0.1, 5, 0), (5, 400, 0), (float('nan'), 1, 0)):
        with pytest.raises(ValueError):
            to_units(bad)
    assert to_units((1, 1, -1e-9))[2] == 0 and to_units((1, 1, 2 * math.pi))[2] == 0


def answer(x=1560, y=5445, h=4188, end=0xAA):
    b = bytearray(22)
    b[0], b[9], b[10], b[21] = 0x55, 1, 87, end
    b[2:4], b[5:7], b[7:9] = x.to_bytes(2, 'big'), y.to_bytes(2, 'big'), h.to_bytes(2, 'big')
    return bytes(b)


def test_reply_split_noise_and_damage():
    p = ReplyParser()
    stream = b'\x00\x55\x01' + answer() + answer(end=0) + answer(h=9000) + answer(x=0x5555)
    got = [r for i in range(len(stream)) for r in p.feed(stream[i:i + 1])]
    assert [(r.x, r.y, r.heading, r.stopped, r.battery) for r in got] == [
        (15.60, 54.45, 4.188, 1, 87), (218.45, 54.45, 4.188, 1, 87)]
    assert p.bad >= 2


def drive(v, w, seconds, speed, dt=0.1):
    """A robot that jumps to the target with at most `speed` m/s. -> way driven, largest lead."""
    lead, done, moved, top = Lead(0.5, 0.6), 0.0, 0.0, 0.0
    for _ in range(int(seconds / dt)):
        d = lead.update(v, w, dt, moved, 0.0)
        top = max(top, math.hypot(*d[:2]))
        moved = min(d[0], speed * dt)
        done += moved
    return done, top


def test_average_speed_is_the_commanded_one_even_if_the_stm32_is_faster():
    assert drive(0.2, 0, 10, 1.0)[0] == pytest.approx(2.0, abs=0.05)
    done, top = drive(0.3, 0, 10, 0.0)                            # blocked: the target waits
    assert done == 0 and top == 0.5


def test_curve_turn_stop_and_no_reverse():
    lead = Lead(0.5, 0.6)
    for _ in range(50):
        d = lead.update(0.2, 0.2, 0.1, 0, 0)
    assert d[2] == pytest.approx(0.5) and d[1] > 0 and math.hypot(*d[:2]) < 0.5
    for _ in range(50):
        d = lead.update(0.1, 1.0, 0.1, 0, 0)
    assert d[2] == pytest.approx(0.6)                             # tight curve: shorter, not steeper
    for _ in range(50):
        d = lead.update(0, -0.7, 0.1, 0, 0)
    assert d == (0, 0, -0.6)
    assert lead.update(0, 0, 0.1, 0, 0) is None and lead.dist == lead.turn == 0
    assert lead.update(-0.1, 0, 0.1, 0, 0) is None
    assert lead.update(float('nan'), 0, 0.1, 0, 0) is None


def test_stop_is_a_target_at_the_same_place():
    u = to_units((150, 150, 1.0))
    b = encode(u, u, NEW_TARGET)
    assert b[1:7] == b[7:13]
    assert compose((1, 2, math.pi / 2), (1, 0, 0)) == pytest.approx((1, 3, math.pi / 2))
