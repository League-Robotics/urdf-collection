"""Spawn a URDF into Gazebo Sim and bridge the usual topics.

Deliberately generic: point it at any URDF or xacro in this collection, not
just the Romi. That is the whole point of having a pile of models to try.

    ros2 launch romi_description gz.launch.py
    ros2 launch romi_description gz.launch.py model:=/abs/path/to/other.urdf
    ros2 launch romi_description gz.launch.py world:=empty.sdf rviz:=true

Tested against Gazebo Harmonic + ROS 2 Jazzy conventions. On Humble/Fortress
the bridge type strings are `ignition.msgs.*` instead of `gz.msgs.*`.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    pkg_share = get_package_share_directory('romi_description')
    default_model = os.path.join(pkg_share, 'urdf', 'romi.urdf')
    default_rviz = os.path.join(pkg_share, 'rviz', 'romi.rviz')

    model_arg = DeclareLaunchArgument(
        'model', default_value=default_model,
        description='Absolute path to a .urdf or .urdf.xacro file')
    world_arg = DeclareLaunchArgument(
        'world', default_value='empty.sdf',
        description='Gazebo world file')
    rviz_arg = DeclareLaunchArgument(
        'rviz', default_value='false',
        description='Also start RViz')
    name_arg = DeclareLaunchArgument(
        'name', default_value='robot',
        description='Entity name in Gazebo')

    model = LaunchConfiguration('model')

    # Command() runs xacro, which passes plain .urdf files through unchanged.
    robot_description = ParameterValue(
        Command(['xacro ', model]), value_type=str)

    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([
                FindPackageShare('ros_gz_sim'), 'launch', 'gz_sim.launch.py'])),
        launch_arguments={
            'gz_args': ['-r -v 3 ', LaunchConfiguration('world')],
        }.items(),
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': True,
        }],
    )

    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        output='screen',
        arguments=[
            '-topic', 'robot_description',
            '-name', LaunchConfiguration('name'),
            '-z', '0.05',
        ],
    )

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        output='screen',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/cmd_vel@geometry_msgs/msg/Twist@gz.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
            '/imu@sensor_msgs/msg/Imu[gz.msgs.IMU',
            '/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
        ],
        parameters=[{'use_sim_time': True}],
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        arguments=['-d', default_rviz],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(LaunchConfiguration('rviz')),
    )

    return LaunchDescription([
        model_arg, world_arg, rviz_arg, name_arg,
        gz_sim, robot_state_publisher, spawn, bridge, rviz,
    ])
