# FRC swerve (Varveropoulos)

Swerve variant of the same robot — useful as a second opinion on how to lay out a swerve module.

## Provenance

- Upstream: https://github.com/LeonidasVarveropoulos/robot-frc
- Commit:   `b6fb64ef2c6e6a05f97b2f2ac73fa93bd74833c3`
- Path:     `frc_varveropoulos/robot_urdf/urdf/swerve_robot.urdf.xacro`
- Licence:  none stated upstream — ask before redistributing

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
