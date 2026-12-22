"""Start bringup.launch.py with mock hardware, wait for the controllers and drive."""

import time
import unittest

import launch_testing.actions
import pytest
import rclpy
from ament_index_python.packages import get_package_share_path
from controller_manager_msgs.srv import ListControllers
from geometry_msgs.msg import TwistStamped
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from nav_msgs.msg import Odometry
from sensor_msgs.msg import JointState

LAUNCH_FILE = get_package_share_path("botwheel_description") / "launch" / "bringup.launch.py"


@pytest.mark.launch_test
def generate_test_description():
    return LaunchDescription(
        [
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(str(LAUNCH_FILE)),
                launch_arguments={"use_mock_hardware": "true"}.items(),
            ),
            launch_testing.actions.ReadyToTest(),
        ]
    )


class TestBringup(unittest.TestCase):
    def test_controllers_become_active_and_drive(self):
        rclpy.init()
        node = rclpy.create_node("test_bringup")
        try:
            client = node.create_client(ListControllers, "/controller_manager/list_controllers")
            self.assertTrue(client.wait_for_service(timeout_sec=30))
            expected = {"joint_state_broadcaster": "active", "botwheel_explorer": "active"}
            states = {}
            deadline = time.monotonic() + 60
            while states != expected and time.monotonic() < deadline:
                future = client.call_async(ListControllers.Request())
                rclpy.spin_until_future_complete(node, future, timeout_sec=5)
                if future.result():
                    states = {c.name: c.state for c in future.result().controller}
                time.sleep(0.5)
            self.assertEqual(states, expected)
            # The left wheel turns about -Y, so driving straight spins the joints in opposite directions.
            self.check_drive(node, linear=0.2, angular=0.0, left=-2.34, right=2.34)
            self.check_drive(node, linear=0.0, angular=0.5, left=1.40, right=1.40)
        finally:
            node.destroy_node()
            rclpy.shutdown()

    def check_drive(self, node, linear, angular, left, right):
        latest = {}
        publisher = node.create_publisher(TwistStamped, "/botwheel_explorer/cmd_vel", 1)
        node.create_subscription(Odometry, "/botwheel_explorer/odom", lambda m: latest.update(odom=m), 1)
        node.create_subscription(JointState, "/joint_states", lambda m: latest.update(joints=m), 1)
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            command = TwistStamped()
            command.header.stamp = node.get_clock().now().to_msg()
            command.twist.linear.x = linear
            command.twist.angular.z = angular
            publisher.publish(command)
            rclpy.spin_once(node, timeout_sec=0.05)
        twist = latest["odom"].twist.twist
        joints = dict(zip(latest["joints"].name, latest["joints"].velocity, strict=True))
        self.assertAlmostEqual(twist.linear.x, linear, delta=0.02)
        self.assertAlmostEqual(twist.angular.z, angular, delta=0.02)
        self.assertAlmostEqual(joints["left_wheel_joint"], left, delta=0.05)
        self.assertAlmostEqual(joints["right_wheel_joint"], right, delta=0.05)
