# TurtleBot4 Lite

iRobot Create 3 base with an OAK-D-Lite. The Create 3 geometry is pulled in from irobot_create_description and baked in here.

## Provenance

- Upstream: https://github.com/turtlebot/turtlebot4
- Commit:   `7fd29fb420e906f3aca4a904adb54b69b11c7c00`
- Path:     `turtlebot4/turtlebot4_description/urdf/lite/turtlebot4.urdf.xacro`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
