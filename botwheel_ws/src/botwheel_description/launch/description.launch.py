"""Publish /robot_description and the robot's TF tree."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, EqualsSubstitution, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    share = FindPackageShare("botwheel_description")
    urdf = Command(
        [
            "xacro ",
            PathJoinSubstitution([share, "urdf", "botwheel.urdf.xacro"]),
            " config:=",
            LaunchConfiguration("config"),
            " ros2_control:=",
            LaunchConfiguration("ros2_control"),
        ]
    )
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "config",
                default_value=PathJoinSubstitution([share, "config", "robot.yaml"]),
                description="Absolute path of the YAML file listing the attached sensors",
            ),
            DeclareLaunchArgument("ros2_control", default_value="none", choices=["none", "mock", "real"]),
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                output="both",
                parameters=[{"robot_description": ParameterValue(urdf, value_type=str)}],
            ),
            # Without ros2_control nothing else publishes the wheel joints.
            Node(
                package="joint_state_publisher",
                executable="joint_state_publisher",
                condition=IfCondition(EqualsSubstitution(LaunchConfiguration("ros2_control"), "none")),
            ),
        ]
    )
