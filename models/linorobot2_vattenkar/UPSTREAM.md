# linorobot2 vattenkar

Community chassis variant. Patched during the build: upstream passes a wheel_torque argument the diff_drive_controller macro does not accept at this commit.

## Provenance

- Upstream: https://github.com/linorobot/linorobot2
- Commit:   `90cc23b37a4154c71e5b97924013d6f8c076722c`
- Path:     `linorobot2_description/urdf/robots/vattenkar.urdf.xacro`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Dropped the unsupported `wheel_torque` argument from the diff_drive_controller invocation; the macro ignores torque at this commit, so behaviour is unchanged.
- Duplicate sensor names, which sdformat rejects outright, were made unique: gpu_lidar -> gpu_lidar_1. Upstream hard-codes the name inside a macro instantiated twice.
- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
