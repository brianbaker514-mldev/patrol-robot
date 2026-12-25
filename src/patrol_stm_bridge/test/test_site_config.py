import os

import pytest
from patrol_stm_bridge import site_config as sc

SHIPPED = os.path.join(os.path.dirname(__file__), '../../../deploy/config.ini')


def write(tmp_path, text):
    p = tmp_path / 'c.ini'
    p.write_text(text)
    return str(p)


def test_shipped_file_changes_nothing():
    """The delivered config.ini has the same values as the YAML files it replaces."""
    yaml = pytest.importorskip('yaml')
    src = os.path.join(os.path.dirname(__file__), '../..')
    base = yaml.safe_load(open(src + '/patrol_robot_bringup/config/robot.yaml'))
    cfg = sc.load(SHIPPED)
    for node, params in sc.ros_params(cfg).items():
        for name, value in params.items():
            d = base['/' + node]['ros__parameters']
            for part in name.split('.'):
                d = d.get(part) if d else None
            assert d == value, (node, name)
            assert type(d) is type(value), (node, name)           # ROS refuses 1 where it expects 1.0
    assert sc.dimensions(cfg) == yaml.safe_load(open(src + '/patrol_robot_description/config/robot_dimensions.yaml'))


def test_every_name_is_in_the_shipped_file():
    cfg = sc.load(SHIPPED)
    assert {s: set(k) for s, k in cfg.items()} == {s: set(k) for s, k in sc.KEYS.items()}


def test_lidar_model_and_override(tmp_path):
    p = sc.ros_params(sc.load(write(tmp_path, '[lidar]\nmodel = c1\nport = /dev/ttyUSB0\n')))['sllidar_node']
    assert p == {'serial_baudrate': 460800, 'scan_mode': 'Standard', 'serial_port': '/dev/ttyUSB0'}
    p = sc.ros_params(sc.load(write(tmp_path, '[lidar]\nmodel = S2\nbaud = 256000\n')))['sllidar_node']
    assert p['serial_baudrate'] == 256000


@pytest.mark.parametrize('text', [
    '[lidar]\nmodel = Z9', '[lidar]\nmodel = other', '[lidar]\nbuad = 115200', '[lidr]\nmodel = S2',
    '[robot]\nmax_speed = 3.5', '[robot]\nmax_speed = nan', '[stm32]\nhold_in_manual = maybe',
    '[stm32]\nbaud = fast', '[stm32]\nmax_lead = 5', 'model = S2', '[imu]\ngyro_z_sign = 0'])
def test_mistakes_are_refused(tmp_path, text):
    with pytest.raises(ValueError):
        sc.load(write(tmp_path, text))


def test_no_file_means_defaults(monkeypatch, tmp_path):
    monkeypatch.delenv('PATROL_CONFIG', raising=False)
    monkeypatch.setenv('HOME', str(tmp_path))
    assert sc.load() == {}
    with pytest.raises(ValueError):
        sc.load(str(tmp_path / 'typo.ini'))
