# Articubot One

Josh Newans' build-along robot from the Articulated Robotics series. Excellent teaching structure; still targets libgazebo_ros_diff_drive, so the plugin block needs porting.

## Provenance

- Upstream: https://github.com/joshnewans/articubot_one
- Commit:   `cd1eb0f503012a65552fd088cdbd9cf8ac133cbc`
- Path:     `articubot_one/description/robot.urdf.xacro`
- Licence:  none stated upstream — ask before redistributing

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
