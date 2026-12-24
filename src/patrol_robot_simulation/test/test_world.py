import math

import numpy as np
from patrol_robot_simulation import world
from patrol_robot_simulation.sim_node import crc8


def test_raycast_distance():
    wall = np.array([[2.0, -1.0, 2.0, 1.0]])
    r = world.raycast(np.zeros(3), np.zeros(3), np.array([0, math.pi / 4 + 0.01, math.pi]), wall)
    assert r[0] == 2.0 and np.isinf(r[1]) and np.isinf(r[2])


def test_distance_to_segments():
    wall = np.array([[0.0, 0.0, 1.0, 0.0]])
    assert np.allclose(world.distance_to_segments([0.5, 2.0], [0.3, 0.0], wall), [0.3, 1.0])


def test_goals_and_route_are_clear_of_walls():
    p = np.array(world.GOALS + world.SURVEY)
    assert world.distance_to_segments(p[:, 0], p[:, 1], world.WALLS).min() > 0.3


def test_emulator_crc_is_standard():
    assert crc8(b'123456789') == 0xF4
