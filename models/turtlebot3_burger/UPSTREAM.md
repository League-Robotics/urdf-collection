# TurtleBot3 Burger

The most-copied differential-drive URDF in robotics. Two wheels, one caster, a 360 laser.

## Provenance

- Upstream: https://github.com/ROBOTIS-GIT/turtlebot3
- Commit:   `fc817ce3073af1d6032397c64504134882af5e9a`
- Path:     `turtlebot3/turtlebot3_description/urdf/turtlebot3_burger.urdf`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
