# TurtleBot4 Standard

Create 3 base plus the sensor tower, OAK-D-Pro and RPLIDAR. The most detailed description in the collection.

## Provenance

- Upstream: https://github.com/turtlebot/turtlebot4
- Commit:   `7fd29fb420e906f3aca4a904adb54b69b11c7c00`
- Path:     `turtlebot4/turtlebot4_description/urdf/standard/turtlebot4.urdf.xacro`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Collision geometry for shell_collision.dae was replaced by its convex hull, which is a faster and adequate proxy for a closed robot-body shell.
- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
