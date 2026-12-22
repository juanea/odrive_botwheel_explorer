"""Drive the robot: description, ros2_control and the diff drive controller."""

import tempfile

import yaml
from ament_index_python.packages import get_package_share_path
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    OpaqueFunction,
    RegisterEventHandler,
)
from launch.conditions import IfCondition, UnlessCondition
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

SHARE = get_package_share_path("botwheel_description")


def controller_config() -> str:
    """Write the odrive_botwheel_explorer controller config adapted to the CAD and to Lyrical."""
    upstream = get_package_share_path("odrive_botwheel_explorer") / "config" / "diffbot_controllers.yaml"
    config = yaml.safe_load(upstream.read_text())
    cad = yaml.safe_load((SHARE / "config" / "cad.yaml").read_text())
    params = config["botwheel_explorer"]["ros__parameters"]
    params["wheel_separation"] = cad["wheel"]["separation"]
    # Lyrical's diff_drive_controller ignores has_jerk_limits, so the 0.0 jerk limits set next to
    # "has_jerk_limits: false" would keep the robot from moving. Unset means unlimited.
    for axis in ("linear.x", "angular.z"):
        if not params.get(f"{axis}.has_jerk_limits", True):
            params.pop(f"{axis}.max_jerk", None)
            params.pop(f"{axis}.min_jerk", None)
    with tempfile.NamedTemporaryFile("w", prefix="botwheel_controllers_", suffix=".yaml", delete=False) as file:
        yaml.safe_dump(config, file)
    return file.name


def control_nodes(context):
    controllers = controller_config()
    joint_states = Node(
        package="controller_manager",
        executable="spawner",
        arguments=["joint_state_broadcaster", "--controller-manager", "/controller_manager"],
    )
    diff_drive = Node(
        package="controller_manager",
        executable="spawner",
        arguments=[
            "botwheel_explorer",
            "--param-file",
            controllers,
            "--controller-manager",
            "/controller_manager",
        ],
    )
    return [
        Node(
            package="controller_manager",
            executable="ros2_control_node",
            parameters=[controllers],
            output="both",
        ),
        joint_states,
        RegisterEventHandler(OnProcessExit(target_action=joint_states, on_exit=[diff_drive])),
    ]


def generate_launch_description():
    def description(ros2_control, condition):
        return IncludeLaunchDescription(
            PythonLaunchDescriptionSource(str(SHARE / "launch" / "description.launch.py")),
            launch_arguments={"config": LaunchConfiguration("config"), "ros2_control": ros2_control}.items(),
            condition=condition,
        )

    use_mock = LaunchConfiguration("use_mock_hardware")
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "config",
                default_value=str(SHARE / "config" / "robot.yaml"),
                description="Absolute path of the YAML file listing the attached sensors",
            ),
            DeclareLaunchArgument(
                "use_mock_hardware",
                default_value="false",
                description="Simulate the wheels instead of talking to the ODrives on can0",
            ),
            description("mock", IfCondition(use_mock)),
            description("real", UnlessCondition(use_mock)),
            OpaqueFunction(function=control_nodes),
        ]
    )
