# botwheel_description

URDF of the BotWheel Explorer. The sensors on the robot, and where they sit, come from a YAML file that xacro reads at launch, so there is no code to generate after editing it.

![Default robot](docs/default.png)

## Choosing sensors

Edit [`config/robot.yaml`](config/robot.yaml), or pass your own file with `config:=`:

```yaml
sensors:
  - name: lidar            # links are lidar_housing and lidar_link
    type: sick_tim781      # or realsense_d435
    mount: canopy_top      # or canopy_front, base_link
  - name: rear_camera
    type: realsense_d435
    mount: base_link
    xyz: [-0.16, 0.0, 0.072]   # optional offset from the mount, metres
    rpy_deg: [0, 15, 180]      # optional rotation, degrees
```

An unknown type, mount or key stops the launch with an error.

| Camera entry removed | LiDAR moved to the deck, rear camera added |
| --- | --- |
| ![LiDAR only](docs/lidar_only.png) | ![Moved sensors](docs/moved_sensors.png) |

## Launching

```bash
# Model and TF only
ros2 launch botwheel_description description.launch.py config:=/path/to/robot.yaml

# Drive with simulated wheels, or with the ODrives on can0
ros2 launch botwheel_description bringup.launch.py use_mock_hardware:=true
ros2 launch botwheel_description bringup.launch.py
```

`bringup.launch.py` uses the controllers from `odrive_botwheel_explorer`, but takes the wheel separation from the CAD (0.479 m, not 0.419 m). It also drops that config's zero jerk limits, which Lyrical's `diff_drive_controller` applies even with `has_jerk_limits: false`, so the robot would not move.

## Frames

![Frames](docs/frames.png)

X is red (forward), Y green (left), Z blue (up).

- `base_link`: top of the deck, above the wheel axle
- `base_footprint`: the same point on the ground
- `<name>_link`: the scan plane of a LiDAR, or the left imager of a D435. Use it as the driver's `frame_id`; the D435 optical frames come from the RealSense driver.

## Dimensions from the CAD

`config/cad.yaml` and `meshes/` are generated from `hardware/`. After changing `hardware/params.py`, run:

```bash
python3 hardware/export_description.py
```

The masses in `params.py` and the LiDAR scan plane (63 mm above the housing bottom) are estimates. Measure them before relying on them.

## Adding a sensor type

1. Add `urdf/sensors/<type>.xacro` defining the macro `sensor_<type>` with params `name parent xyz rpy`.
2. Include it in `urdf/sensors.xacro`.
3. Use `type: <type>` in the YAML.
