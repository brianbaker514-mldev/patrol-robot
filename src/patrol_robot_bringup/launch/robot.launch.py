"""The one launch file of the robot. It starts all programs, for the real robot and for the simulator.

  ros2 launch patrol_robot_bringup robot.launch.py mode:=navigation map:=/home/me/maps/site.yaml

Arguments (name:=value)
  mode              sensors     drivers and odometry only (default; first tests, nothing plans a movement)
                    mapping     sensors + SLAM Toolbox: makes a map while somebody drives with the remote
                    navigation  sensors + Nav2: localisation on a finished map, path planning, obstacle avoidance
  map               the .yaml file of a map; needed for mode:=navigation
  sim               true = simulated LiDAR, IMU, STM32 and building; no robot needed
  stm               false = the STM32 port is not even opened. For first tests, and for mapping by remote
  start_at_origin   true = the robot stands where mapping began (0, 0), so no "2D Pose Estimate" is necessary
  rviz              true = open RViz too (laptop only; the Pi has no RViz)
  drive             true = simulator only: a simulated operator drives through the whole building (for making a map)
  bridge            package/program that talks to the motor controller. Default: patrol_stm_bridge/bridge_node (the STM32).
                    patrol_example_robot/speed_bridge = example for a board that accepts speeds
  odometry          laser  = position between two map corrections from LiDAR + gyro (default)
                    wheels = from wheel encoders + gyro; needs a bridge that publishes /wheel/odom (the example does)
  robot_config      another file instead of config/robot.yaml, for example for a second robot
  sim_params        values of the simulator, e.g. sim_params:='{stm_speed: 0.8, stm_tolerance: 0.05}'; all names: sim_node.py

Where settings come from, the last one wins:
  1. the default in each program   2. config/robot.yaml, config/nav2.yaml ...   3. ~/patrol_config.ini   4. simulator values

Using it for ANOTHER ROBOT: README.md, section "Another robot".
"""
import fcntl
import os
import tempfile

import xacro
import yaml
from ament_index_python.packages import get_package_share_directory as share
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import ComposableNodeContainer, Node
from launch_ros.descriptions import ComposableNode, ParameterFile
from patrol_stm_bridge import site_config


LOCK = []        # keeps the lock file open for as long as this launch runs


def single_instance():
    """Two copies would fight over the motors, TF and serial ports: refuse the second one."""
    f = open(f"/tmp/patrol_robot_{os.environ.get('ROS_DOMAIN_ID', '0')}.lock", 'w')
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise RuntimeError('the patrol software is already running: stop it in its terminal with Ctrl+C, or "sudo systemctl stop patrol"')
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
    site = site_config.load()                  # ~/patrol_config.ini wins over the YAML files; a mistake stops here
    d.update(site_config.dimensions(site))
    if sim:                                    # the simulator has its own LiDAR, IMU and STM32
        site = {k: v for k, v in site.items() if k == 'robot'}
    over = site_config.ros_params(site)
    cfg = share('patrol_robot_bringup') + '/config/'
    conf = [arg['robot_config'] or cfg + 'robot.yaml']

    def conf_of(name):
        return conf + ([over[name]] if over.get(name) else [])
    ports = f"/tmp/patrol_sim_{os.environ.get('ROS_DOMAIN_ID', '0')}"      # virtual serial ports
    fd, used_dims = tempfile.mkstemp(prefix='patrol_dimensions_', suffix='.yaml')
    with os.fdopen(fd, 'w') as f:
        yaml.safe_dump(d, f)
    urdf = xacro.process_file(share('patrol_robot_description') + '/urdf/patrol_robot.urdf.xacro',
                              mappings={'dimensions': used_dims}).toxml()

    # respawn=True: a program that crashes is started again. That is safe here, because the supervisor always comes back
    # INHIBITED (no movement) and the bridge sends "stop" first. Do not use it for programs that move something on their own.
    def node(pkg, exe, name=None, params=None, **kw):
        return Node(package=pkg, executable=exe, name=name, output='screen',
                    parameters=conf_of(name) if params is None else params, **kw)

    pkg, _, exe = arg['bridge'].partition('/')
    bridge = node(pkg, exe, 'stm_bridge',
                  conf_of('stm_bridge') + ([{'port': ports + '/stm32'}] if sim else []), respawn=True)
    out = [
        node('robot_state_publisher', 'robot_state_publisher', params=[{'robot_description': urdf}]),
        bridge,
        node('patrol_imu_cmp10a', 'imu_node', 'imu_cmp10a',
             conf_of('imu_cmp10a') + ([{'port': ports + '/imu', 'baud': 115200}] if sim else []), respawn=True),
        node('patrol_safety', 'supervisor_node', 'patrol_supervisor', respawn=True),  # back INHIBITED
    ]
    if arg['odometry'] == 'laser':
        scan_topic = '/scan_raw'               # laser_odometry corrects it for the robot's motion and publishes /scan
        out.append(node('patrol_laser_odometry', 'laser_odometry_node', 'laser_odometry',
                        conf_of('laser_odometry') + [{k: float(d[k]) for k in ('lidar_x', 'lidar_y', 'lidar_yaw')}],
                        respawn=True))
    else:
        scan_topic = '/scan'                   # straight from the LiDAR; there is no /odom/health, the supervisor accepts that
        out.append(node('robot_localization', 'ekf_node', 'ekf_odometry',
                        [share('patrol_example_robot') + '/config/wheel_odometry.yaml'], respawn=True,
                        remappings=[('odometry/filtered', '/odom')]))
    if arg['stm'] == 'false':                  # wiring or byte format not confirmed: send nothing
        out = [n for n in out if n is not bridge]
    if sim:
        out.append(node('patrol_robot_simulation', 'sim_node', 'patrol_sim', [
            {'length': d['length'], 'width': d['width'], 'lidar_x': d['lidar_x'],
             'lidar_yaw': float(d['lidar_yaw']),
             'port_dir': ports},
            yaml.safe_load(arg['sim_params'])], remappings=[('/scan_raw', scan_topic)]))
        if arg['drive'] == 'true':             # the simulated operator; waits until the map software is ready
            out.append(TimerAction(period=8.0, actions=[node('patrol_robot_simulation', 'drive_mapping', params=[])]))
    else:
        out.append(node('sllidar_ros2', 'sllidar_node', 'sllidar_node', respawn=True,
                        respawn_delay=2.0, remappings=[('scan', scan_topic)]))
    if arg['rviz'] == 'true':
        out.append(IncludeLaunchDescription(PythonLaunchDescriptionSource(
            share('patrol_robot_bringup') + '/launch/view.launch.py')))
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
        # The footprint is the robot's outline plus 1 cm. Obstacles inside it stop the robot, so measure length and width.
        # Rewritten without YAML anchors: the ROS parameter parser does not support them.
        class Plain(yaml.SafeDumper):
            def ignore_aliases(self, data):
                return True
        fd, path = tempfile.mkstemp(prefix='patrol_nav2_', suffix='.yaml')
        with os.fdopen(fd, 'w') as f:
            yaml.dump(yaml.safe_load(text), f, Dumper=Plain)
        params = [ParameterFile(path, allow_substs=False)]
        # Way of a speed command:  controller/behaviors --cmd_vel_nav--> velocity_smoother --cmd_vel_smoothed-->
        #   collision_monitor --cmd_vel--> patrol_supervisor --cmd_vel_safe--> stm_bridge.   Nothing may skip a station.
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
            name='lifecycle_manager_navigation', parameters=[{         # the RViz panel looks for this name
                'autostart': True, 'bond_timeout': 8.0, 'node_names': [n for _, _, n, _ in parts]}]))
        # All Nav2 parts run in one process: scans and maps are then not copied between programs, which saves the Pi's CPU.
        # "isolated" = each part has its own thread, so a slow planner does not delay the controller.
        # Low on memory or debugging one part? They can also run as separate programs, as in nav2_bringup/navigation_launch.py.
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
        a('bridge', default_value='patrol_stm_bridge/bridge_node', description='package/program for the motor controller'),
        a('odometry', default_value='laser', choices=['laser', 'wheels']),
        a('mode', default_value='sensors'),
        a('map', default_value=''),
        a('robot_config', default_value='', description='alternative robot.yaml'),
        a('start_at_origin', default_value='false',
          description='robot stands where mapping started: skip the initial pose click'),
        a('rviz', default_value='false', choices=['true', 'false'], description='also open RViz (laptop only)'),
        a('drive', default_value='false', choices=['true', 'false'],
          description='simulator only: a simulated operator drives through the whole building'),
        a('sim_params', default_value='{}', description="simulator overrides, e.g. '{stm_speed: 0.8}'"),
        OpaqueFunction(function=setup)])
