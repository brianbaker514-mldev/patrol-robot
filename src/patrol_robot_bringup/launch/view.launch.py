"""Only RViz, for watching and commanding the robot from the laptop:  ros2 launch patrol_robot_bringup view.launch.py

Shows map, scan, costmaps, path and robot. "2D Pose Estimate" = where the robot is, "Nav2 Goal" = where it shall go.
The view itself is saved in rviz/patrol.rviz (RViz menu File > Save Config As... to make another one).
"""
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, EmitEvent
from launch.events import Shutdown
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    default = get_package_share_directory('patrol_robot_bringup') + '/rviz/patrol.rviz'
    return LaunchDescription([
        DeclareLaunchArgument('rviz_config', default_value=default, description='another .rviz file'),
        # Closing the window also ends this launch, and with it the simulator (run.sh). The real robot runs on the Pi and is
        # not affected.
        Node(package='rviz2', executable='rviz2', output='screen', arguments=['-d', LaunchConfiguration('rviz_config')],
             on_exit=[EmitEvent(event=Shutdown(reason='RViz was closed'))])])
