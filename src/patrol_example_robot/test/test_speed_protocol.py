import pytest
from patrol_example_robot.speed_protocol import StateParser, checksum, pack, wheel_speeds


def test_message_as_written_in_the_guide():
    assert pack('V', 300, -150) == b'$V,300,-150*7C\n'
    assert checksum('V,0,0') == '56'


def test_wheels():
    assert wheel_speeds(0.3, 0, 0.25) == (0.3, 0.3)
    left, right = wheel_speeds(0, 1.0, 0.25)             # turning left: right wheel forward
    assert left == pytest.approx(-0.125) and right == pytest.approx(0.125)


def test_parser_portions_noise_and_damage():
    p = StateParser()
    good = pack('S', 1500, -20, 24100, 2)
    stream = b'$S,15' + good                               # cut off by the start of the next message: that one is used
    stream += b'\xff' + good + good.replace(b'1500', b'1501') + b'$V,1\n' + good
    got = [s for i in range(len(stream)) for s in p.feed(stream[i:i + 1])]
    assert [(s.left, s.right, s.volts, s.flags) for s in got] == [(1.5, -0.02, 24.1, 2)] * 2
    assert p.bad == 3
