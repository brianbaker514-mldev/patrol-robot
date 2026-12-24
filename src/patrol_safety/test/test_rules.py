from dataclasses import replace

import pytest
from patrol_safety.rules import Inputs, Limits, MotionCheck, health

L = Limits()
OK = Inputs(now=100, scan=99.95, odom=99.98, localization=99.9, bridge=99.9, bridge_ok=True)


def test_healthy():
    assert health(OK, L) == ''


@pytest.mark.parametrize('change,word', [
    ({'scan': 99.0}, 'LiDAR'), ({'odom': 99.0}, 'odometry'), ({'odom_ok': False}, 'matching'),
    ({'localization': 90.0}, 'localization'), ({'bridge': 99.0}, 'link'),
    ({'bridge_ok': False}, 'link'), ({'stm_fault': 3}, 'fault 3')])
def test_every_failure_blocks_motion(change, word):
    assert word in health(replace(OK, **change), L)


def test_nothing_received_yet_blocks_motion():
    assert health(Inputs(now=0.0), L)


def run(seconds, cv, cw, v, w, check=None, t0=0.0):
    c = check or MotionCheck(L)
    for k in range(int(seconds / 0.05)):
        r = c.update(t0 + k * 0.05, cv, cw, v, w)
        if r:
            return r, k * 0.05
    return '', seconds


def test_normal_motion_is_accepted():
    assert run(5, 0.3, 0.0, 0.28, 0.02)[0] == ''
    assert run(5, 0.0, 0.7, 0.0, 0.5)[0] == ''


def test_coasting_after_stop_is_not_an_override():
    c = MotionCheck(L)
    run(2, 0.3, 0, 0.3, 0, c)
    assert run(0.7, 0, 0, 0.2, 0, c, 2.0)[0] == ''


def test_override_stall_and_wrong_way():
    name, t = run(5, 0, 0, 0.2, 0)
    assert name == 'override' and t < 1.0
    name, t = run(5, 0.3, 0, 0.0, 0.0)
    assert name == 'stall' and t < 1.5
    assert run(5, 0.3, 0, -0.2, 0)[0] == 'wrong_way'
    assert run(5, 0, 0.7, 0, -0.5)[0] == 'wrong_way'
