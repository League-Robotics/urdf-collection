# Romi (ROS 1 Noetic)

The Romi description behind the ROS Noetic Romi stack, including a scanned chassis mesh. Fetch this for the real chassis geometry; the plugins are Gazebo Classic.

## Provenance

- Upstream: https://github.com/charlie51135/robot-sim
- Commit:   `b52f5fe7f193f85444d62263cbbebc7924251e4f`
- Path:     `romi_ros1/my_robot/description/urdf/romi.urdf.xacro`
- Licence:  none stated upstream — ask before redistributing

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Collision geometry for left_wheel2.stl, right_wheel2.stl, romi_chassis_low.stl was replaced by its convex hull, which is a faster and adequate proxy for a closed robot-body shell.
- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
