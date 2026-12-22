import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import xacro
from ament_index_python.packages import get_package_share_directory

SHARE = Path(get_package_share_directory("botwheel_description"))


def load(sensors=None, tmp_path=None, **mappings):
    if sensors is not None:
        config = tmp_path / "robot.yaml"
        config.write_text(sensors)
        mappings["config"] = str(config)
    doc = xacro.process_file(str(SHARE / "urdf" / "botwheel.urdf.xacro"), mappings=mappings)
    return ET.fromstring(doc.toxml())


def links(robot):
    return {link.get("name") for link in robot.findall("link")}


def position(robot, link, point=(0.0, 0.0, 0.0)):
    """Position in base_link of a point given in the frame of `link`."""
    joints = {j.find("child").get("link"): j for j in robot.findall("joint")}
    while link != "base_link":
        origin = joints[link].find("origin")
        r, p, y = map(float, origin.get("rpy").split())
        t = list(map(float, origin.get("xyz").split()))
        a, b, c = point
        b, c = b * math.cos(r) - c * math.sin(r), b * math.sin(r) + c * math.cos(r)
        a, c = a * math.cos(p) + c * math.sin(p), -a * math.sin(p) + c * math.cos(p)
        a, b = a * math.cos(y) - b * math.sin(y), a * math.sin(y) + b * math.cos(y)
        point = (a + t[0], b + t[1], c + t[2])
        link = joints[link].find("parent").get("link")
    return pytest.approx(point, abs=1e-5)


def test_default_config_matches_cad():
    robot = load()
    assert (0, 0, 0.096 + 0.063) == position(robot, "lidar_link")
    assert (0.032, 0, 0.072) == position(robot, "camera_housing")
    # The camera looks 15 degrees down.
    tilt = math.radians(15)
    assert (0.032 + math.cos(tilt), 0, 0.072 - math.sin(tilt)) == position(robot, "camera_housing", (1, 0, 0))
    assert (0, 0.2395, -0.079) == position(robot, "left_wheel")
    assert (0, -0.2395, -0.079) == position(robot, "right_wheel")


def test_tree_is_connected_and_meshes_exist():
    robot = load()
    children = [j.find("child").get("link") for j in robot.findall("joint")]
    assert len(children) == len(set(children))
    assert links(robot) - set(children) == {"base_link"}
    for mesh in robot.iter("mesh"):
        assert (SHARE / mesh.get("filename").removeprefix("package://botwheel_description/")).is_file()


def test_detached_sensor_leaves_no_links(tmp_path):
    robot = load("sensors:\n  - {name: lidar, type: sick_tim781, mount: canopy_top}\n", tmp_path)
    assert "lidar_link" in links(robot)
    assert not any(name.startswith("camera") for name in links(robot))


def test_no_sensors(tmp_path):
    assert not any(name.endswith("_housing") for name in links(load("sensors: []\n", tmp_path)))


def test_offsets_apply_in_the_mount_frame(tmp_path):
    robot = load(
        "sensors:\n"
        "  - {name: tilted, type: realsense_d435, mount: canopy_front, xyz: [0.1, 0, 0], rpy_deg: [0, -15, 0]}\n"
        "  - {name: raw, type: sick_tim781, mount: base_link, xyz: [-0.2, 0.1, 0.05], rpy_deg: [0, 0, 90]}\n",
        tmp_path,
    )
    tilt = math.radians(15)
    x, z = 0.032 + 0.1 * math.cos(tilt), 0.072 - 0.1 * math.sin(tilt)
    assert (x, 0, z) == position(robot, "tilted_housing")
    # -15 degrees cancels the tilt of the mount.
    assert (x + 1, 0, z) == position(robot, "tilted_housing", (1, 0, 0))
    assert (-0.2, 1.1, 0.05) == position(robot, "raw_housing", (1, 0, 0))


@pytest.mark.parametrize(
    "sensor",
    [
        "{name: a, type: no_such_type, mount: canopy_top}",
        "{name: a, type: sick_tim781, mount: no_such_mount}",
        "{name: a, type: sick_tim781, mount: canopy_top, rpy: [0, 0, 90]}",
    ],
)
def test_invalid_sensor_fails(sensor, tmp_path):
    with pytest.raises(xacro.XacroException):
        load(f"sensors:\n  - {sensor}\n", tmp_path)


@pytest.mark.parametrize("mode", ["mock", "real"])
def test_ros2_control_uses_the_wheel_joints(mode):
    robot = load(ros2_control=mode)
    joints = {j.get("name") for j in robot.find("ros2_control").findall("joint")}
    assert joints == {"left_wheel_joint", "right_wheel_joint"}
