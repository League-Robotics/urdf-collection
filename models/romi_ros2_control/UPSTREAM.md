# Pololu Romi 32U4 (ros2_control)

Geometrically identical to `romi`, but actuated through gz_ros2_control and diff_drive_controller instead.

## Provenance

- Authored in this repository.
- Licence:  BSD-3-Clause

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
