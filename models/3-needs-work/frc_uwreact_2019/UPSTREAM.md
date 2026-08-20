# UW REACT 2019

Primitives only, clean parameters.xacro separation. The most professionally written FRC description here, and the smallest.

## Provenance

- Upstream: https://github.com/uwreact/uwreact_robot
- Commit:   `14faefad36cbc166761515fdcc837d0ec1a536fb`
- Path:     `frc_uwreact/uwreact_description/urdf/2019/robot.xacro`
- Licence:  BSD-3-Clause

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
- Dropped generated gearbox joints that gave a link a second parent, which DART rejects outright: lff_wheel_joint_gearbox (lff_wheel_joint already parents lff_wheel); lrr_wheel_joint_gearbox (lrr_wheel_joint already parents lrr_wheel); rff_wheel_joint_gearbox (rff_wheel_joint already parents rff_wheel); rrr_wheel_joint_gearbox (rrr_wheel_joint already parents rrr_wheel). These come from URDF <mimic> tags, which `urdf/` still carries; the coupling needed a Gazebo Classic plugin that is unavailable for Harmonic in any case.
