"""Reads ~/patrol_config.ini (or the file in $PATROL_CONFIG). Its values replace those in the YAML files.

  ros2 run patrol_stm_bridge check_config          shows the values in use and an example of the STM32 bytes
"""
import configparser
import math
import os

from .stm_protocol import CENTRE, NEW_TARGET, compose, encode, to_units

# ADDING A SETTING: 1. a line in KEYS (section, name, check)  2. a line in ros_params() (which program gets it)
# 3. the same name in deploy/config.ini  4. the same default in robot.yaml. The tests compare 1, 3 and 4.

# model: (baud, scan mode), from the launch files of sllidar_ros2. '' = the LiDAR chooses its usual mode.
LIDARS = {'A1': (115200, 'Sensitivity'), 'A2M8': (115200, 'Sensitivity'), 'A2M7': (256000, 'Sensitivity'),
          'A2M12': (256000, 'Sensitivity'), 'A3': (256000, 'Sensitivity'), 'C1': (460800, 'Standard'),
          'S1': (256000, ''), 'S2': (1000000, 'DenseBoost'), 'S3': (1000000, 'DenseBoost'), 'OTHER': (None, '')}


def text(s):
    if not s:
        raise ValueError('is empty')
    return s


def number(lo, hi):
    def f(s):
        v = float(s)
        if not (math.isfinite(v) and lo <= v <= hi):
            raise ValueError(f'must be between {lo} and {hi}')
        return v
    return f


def baud(s):
    v = int(s)
    if not 1200 <= v <= 4000000:
        raise ValueError('is not a usable baud rate')
    return v


def auto(f):
    return lambda s: None if s.lower() == 'auto' else f(s)


def one_of(*names):
    def f(s):
        for n in names:
            if s.lower() == n.lower():
                return n
        raise ValueError('must be one of: ' + ' '.join(names))
    return f


def yes_no(s):
    return one_of('yes', 'no', 'true', 'false')(s) in ('yes', 'true')


def sign(s):
    if float(s) not in (1.0, -1.0):
        raise ValueError('must be 1 or -1')
    return float(s)


SIZE, PLACE = number(0.05, 2.0), number(-2.0, 2.0)
KEYS = {
    'lidar': {'model': one_of(*LIDARS), 'port': text, 'baud': auto(baud), 'scan_mode': auto(text),
              'beam_time_reversed': yes_no, 'view_degrees': number(90, 360)},
    'stm32': {'port': text, 'baud': baud, 'rate': number(2, 20), 'max_lead': number(0.1, 1.5),
              'max_turn': number(0.1, 1.5), 'command_timeout': number(0.1, 0.5), 'hold_in_manual': yes_no},
    'imu': {'port': text, 'baud': baud, 'upside_down': yes_no, 'gyro_z_sign': sign},
    'robot': {'length': SIZE, 'width': SIZE, 'height': SIZE, 'lidar_x': PLACE, 'lidar_y': PLACE, 'lidar_z': PLACE,
              'lidar_yaw': number(-6.3, 6.3), 'imu_x': PLACE, 'imu_y': PLACE, 'imu_z': PLACE,
              'max_speed': number(0.05, 0.35), 'max_yaw_rate': number(0.1, 2.0)},
}


def config_path():
    return os.environ.get('PATROL_CONFIG') or os.path.expanduser('~/patrol_config.ini')


def load(path=None):
    """-> {section: {key: value}}, only what the file contains. A missing file gives {}; a mistake raises ValueError."""
    given = path or os.environ.get('PATROL_CONFIG')
    path = path or config_path()
    if not os.path.exists(path):
        if given:
            raise ValueError(f'{path} does not exist')
        return {}
    ini = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=('#',))
    try:
        with open(path, encoding='utf-8-sig') as f:                # Windows Notepad may add a BOM
            ini.read_file(f)
    except (configparser.Error, UnicodeDecodeError) as e:
        raise ValueError(f'{path}: {e}') from None
    out = {}
    for sec in ini.sections():
        if sec not in KEYS:
            raise ValueError(f'{path}: unknown section [{sec}]')
        for key, raw in ini[sec].items():
            if key not in KEYS[sec]:
                raise ValueError(f'{path}: unknown name "{key}" in [{sec}]')
            try:
                out.setdefault(sec, {})[key] = KEYS[sec][key](raw)
            except ValueError as e:
                raise ValueError(f'{path}: [{sec}] {key} = {raw}: {e}') from None
    li = out.get('lidar', {})
    if li.get('model') == 'OTHER' and not li.get('baud'):
        raise ValueError(f'{path}: [lidar] model = other needs a number for baud')
    return out


def ros_params(cfg):
    """-> {node name: {ROS parameter: value}}"""
    li, st, im, ro = (cfg.get(k, {}) for k in ('lidar', 'stm32', 'imu', 'robot'))
    out = {'sllidar_node': {}, 'stm_bridge': {}, 'imu_cmp10a': {}, 'laser_odometry': {}, 'patrol_supervisor': {}}

    def put(node, param, sec, key):
        if sec.get(key) is not None:
            out[node][param] = sec[key]
    if 'model' in li:
        out['sllidar_node'] = {'serial_baudrate': LIDARS[li['model']][0], 'scan_mode': LIDARS[li['model']][1]}
    put('sllidar_node', 'serial_port', li, 'port')
    put('sllidar_node', 'serial_baudrate', li, 'baud')
    put('sllidar_node', 'scan_mode', li, 'scan_mode')
    for key in KEYS['stm32']:
        put('stm_bridge', key, st, key)
    for key in ('port', 'baud', 'upside_down'):
        put('imu_cmp10a', key, im, key)
    put('laser_odometry', 'gyro_z_sign', im, 'gyro_z_sign')
    put('laser_odometry', 'beam_time_reversed', li, 'beam_time_reversed')
    put('laser_odometry', 'view_degrees', li, 'view_degrees')
    put('patrol_supervisor', 'max_speed', ro, 'max_speed')
    put('patrol_supervisor', 'max_yaw_rate', ro, 'max_yaw_rate')
    return out


def dimensions(cfg):
    return {k: v for k, v in cfg.get('robot', {}).items() if not k.startswith('max_')}


def main():
    path = config_path()
    try:
        cfg = load()
    except ValueError as e:
        raise SystemExit(f'WRONG: {e}')
    print(f'{path}: ' + ('OK' if cfg else 'not found or empty, the YAML defaults are used'))
    for node, params in ros_params(cfg).items():
        for k, v in params.items():
            print(f'  {node}: {k} = {v!r}')
    for k, v in dimensions(cfg).items():
        print(f'  robot size: {k} = {v}')
    here = (CENTRE, CENTRE, 0.0)
    print('STM32 bytes (examples; nothing is sent):')
    for name, move in (('stop', (0, 0, 0)), ('0.5 m forward', (0.5, 0, 0)), ('turn left 0.5 rad', (0, 0, 0.5))):
        print(f'  {name:18} {encode(to_units(here), to_units(compose(here, move)), NEW_TARGET).hex(" ")}')
