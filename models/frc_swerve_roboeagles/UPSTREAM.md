# FRC 4828 swerve

Four swerve modules, each an axle joint plus a wheel joint, with ros2_control interfaces. The only ROS 2 FRC swerve URDF I found.

## Provenance

- Upstream: https://github.com/RoboEagles4828/ros2-swerve-controller
- Commit:   `d2d99da7c9921533a793e40645c4667e0c0262f2`
- Path:     `frc_swerve_roboeagles/swerve_description/urdf/robots/swerve.urdf.xacro`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
