# diffbot

The canonical minimal ros2_control differential drive, from ros2_control_demos example 2.

## Provenance

- Upstream: https://github.com/ros-controls/ros2_control_demos
- Commit:   `0d9df42ab19bc3f8f53b04f8d43ae7ae9857cd64`
- Path:     `diffbot/example_2/description/urdf/diffbot.urdf.xacro`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
