"""Load a URDF into RViz with joint sliders. No Gazebo, no physics.

This is the fast loop for looking at a model: wrong axes, wrong origins, and
missing meshes all show up here in about two seconds.

    ros2 launch romi_description display.launch.py
    ros2 launch romi_description display.launch.py model:=/abs/path/to/other.urdf
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_share = get_package_share_directory('romi_description')
    default_model = os.path.join(pkg_share, 'urdf', 'romi.urdf')
    default_rviz = os.path.join(pkg_share, 'rviz', 'romi.rviz')

    model = LaunchConfiguration('model')
    robot_description = ParameterValue(Command(['xacro ', model]), value_type=str)

    return LaunchDescription([
        DeclareLaunchArgument('model', default_value=default_model),
        DeclareLaunchArgument('rvizconfig', default_value=default_rviz),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='joint_state_publisher_gui',
            executable='joint_state_publisher_gui',
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            output='screen',
            arguments=['-d', LaunchConfiguration('rvizconfig')],
        ),
    ])
