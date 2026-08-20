# Husarion ROSbot XL

Mecanum-capable successor to the 2R, same ros2_control stack.

## Provenance

- Upstream: https://github.com/husarion/rosbot_ros
- Commit:   `7c7bfa449011905be63442b6c0ca98b35131cabc`
- Path:     `rosbot/rosbot_description/urdf/rosbot_xl.urdf.xacro`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
