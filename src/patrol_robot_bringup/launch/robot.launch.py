"""One launch file for the real robot and the simulator.

  ros2 launch patrol_robot_bringup robot.launch.py mode:=mapping
  ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=/path/map.yaml
  add sim:=true to use the simulator instead of hardware
  mode:=sensors starts only drivers and odometry (first bench test)
"""
import fcntl
import os
import tempfile

import xacro
import yaml
from ament_index_python.packages import get_package_share_directory as share
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch_ros.actions import ComposableNodeContainer, Node
from launch_ros.descriptions import ComposableNode, ParameterFile


LOCK = []        # keeps the lock file open for as long as this launch runs


def single_instance():
    """Two copies would fight over the motors, TF and serial ports: refuse the second one."""
    f = open(f"/tmp/patrol_robot_{os.environ.get('ROS_DOMAIN_ID', '0')}.lock", 'w')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('the patrol software is already running (check: systemctl status patrol)')
    LOCK.append(f)


def setup(ctx):
    arg = ctx.launch_configurations
    single_instance()
    sim, mode = arg['sim'] == 'true', arg['mode']
    if mode not in ('sensors', 'mapping', 'navigation'):
        raise RuntimeError('mode must be sensors, mapping or navigation')
    if mode == 'navigation' and not os.path.isfile(arg['map']):
        raise RuntimeError(f"map file not found: {arg['map']!r}")
    dims_file = share('patrol_robot_description') + '/config/robot_dimensions.yaml'
    with open(dims_file) as f:
        d = yaml.safe_load(f)
    cfg = share('patrol_robot_bringup') + '/config/'
    conf = [arg['robot_config'] or cfg + 'robot.yaml']
    ports = f"/tmp/patrol_sim_{os.environ.get('ROS_DOMAIN_ID', '0')}"      # virtual serial ports
    urdf = xacro.process_file(share('patrol_robot_description') + '/urdf/patrol_robot.urdf.xacro',
                              mappings={'dimensions': dims_file}).toxml()

    def node(pkg, exe, name=None, params=None, **kw):
        return Node(package=pkg, executable=exe, name=name, output='screen',
                    parameters=conf if params is None else params, **kw)

    bridge = node('patrol_stm_bridge', 'bridge_node', 'stm_bridge',
                  conf + ([{'port': ports + '/stm32'}] if sim else []), respawn=True)
    out = [
        node('robot_state_publisher', 'robot_state_publisher', params=[{'robot_description': urdf}]),
        bridge,
        node('patrol_imu_cmp10a', 'imu_node', 'imu_cmp10a',
             conf + ([{'port': ports + '/imu'}] if sim else []), respawn=True),
        node('patrol_laser_odometry', 'laser_odometry_node', 'laser_odometry',
             conf + [{k: float(d[k]) for k in ('lidar_x', 'lidar_y', 'lidar_yaw')}], respawn=True),
        node('patrol_safety', 'supervisor_node', 'patrol_supervisor', respawn=True),  # back INHIBITED
    ]
    if arg['stm'] == 'false':                  # wiring or byte format not confirmed: send nothing
        out = [n for n in out if n is not bridge]
    if sim:
        out.append(node('patrol_robot_simulation', 'sim_node', 'patrol_sim', [
            {'length': d['length'], 'width': d['width'], 'lidar_x': d['lidar_x'],
             'port_dir': ports},
            yaml.safe_load(arg['sim_params'])]))
    else:
        out.append(node('sllidar_ros2', 'sllidar_node', 'sllidar_node', respawn=True,
                        respawn_delay=2.0, remappings=[('scan', '/scan_raw')]))
    nav = share('patrol_robot_navigation') + '/config/'
    if mode == 'mapping':
        out.append(node('slam_toolbox', 'async_slam_toolbox_node', 'slam_toolbox',
                        [nav + 'slam.yaml', {'use_lifecycle_manager': True}]))
        out.append(node('nav2_lifecycle_manager', 'lifecycle_manager', 'lifecycle_manager_slam',
                        [{'autostart': True, 'node_names': ['slam_toolbox']}]))
    elif mode == 'navigation':
        x, y = d['length'] / 2 + 0.01, d['width'] / 2 + 0.01
        with open(nav + 'nav2.yaml') as f:
            text = f.read().replace('$FOOTPRINT', f'[[{x},{y}],[{x},{-y}],[{-x},{-y}],[{-x},{y}]]')
        # Rewritten without YAML anchors: the ROS parameter parser does not support them.
        class Plain(yaml.SafeDumper):
            def ignore_aliases(self, data):
                return True
        fd, path = tempfile.mkstemp(prefix='patrol_nav2_', suffix='.yaml')
        with os.fdopen(fd, 'w') as f:
            yaml.dump(yaml.safe_load(text), f, Dumper=Plain)
        params = [ParameterFile(path, allow_substs=False)]
        raw = [('cmd_vel', 'cmd_vel_nav')]
        parts = [
            ('nav2_map_server', 'nav2_map_server::MapServer', 'map_server', []),
            ('nav2_amcl', 'nav2_amcl::AmclNode', 'amcl', []),
            ('nav2_controller', 'nav2_controller::ControllerServer', 'controller_server', raw),
            ('nav2_smoother', 'nav2_smoother::SmootherServer', 'smoother_server', []),
            ('nav2_planner', 'nav2_planner::PlannerServer', 'planner_server', []),
            ('nav2_behaviors', 'behavior_server::BehaviorServer', 'behavior_server', raw),
            ('nav2_bt_navigator', 'nav2_bt_navigator::BtNavigator', 'bt_navigator', []),
            ('nav2_waypoint_follower', 'nav2_waypoint_follower::WaypointFollower',
             'waypoint_follower', []),
            ('nav2_velocity_smoother', 'nav2_velocity_smoother::VelocitySmoother',
             'velocity_smoother', raw),
            ('nav2_collision_monitor', 'nav2_collision_monitor::CollisionMonitor',
             'collision_monitor', []),
        ]
        comps = [ComposableNode(package=p, plugin=c, name=n, remappings=r, parameters=params + (
            [{'yaml_filename': arg['map']}] if n == 'map_server' else []) + (
            [{'set_initial_pose': True}] if n == 'amcl' and arg['start_at_origin'] == 'true' else []))
            for p, c, n, r in parts]
        comps.append(ComposableNode(
            package='nav2_lifecycle_manager', plugin='nav2_lifecycle_manager::LifecycleManager',
            name='lifecycle_manager', parameters=[{
                'autostart': True, 'bond_timeout': 8.0, 'node_names': [n for _, _, n, _ in parts]}]))
        out.append(ComposableNodeContainer(
            name='nav2_container', namespace='', package='rclcpp_components',
            executable='component_container_isolated', output='screen', parameters=params,
            composable_node_descriptions=comps))
    return out


def generate_launch_description():
    a = DeclareLaunchArgument
    return LaunchDescription([
        a('sim', default_value='false', choices=['true', 'false']),
        a('stm', default_value='true', choices=['true', 'false'],
          description='false: do not open the STM32 port at all'),
        a('mode', default_value='sensors'),
        a('map', default_value=''),
        a('robot_config', default_value='', description='alternative robot.yaml'),
        a('start_at_origin', default_value='false',
          description='robot stands where mapping started: skip the initial pose click'),
        a('sim_params', default_value='{}', description="simulator overrides, e.g. '{gain_w: 0.6}'"),
        OpaqueFunction(function=setup)])
